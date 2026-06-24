import tkinter as tk
from tkinter import ttk, messagebox
import os
import datetime
import csv
from tkinter import filedialog
import glob
import threading
try:
    import serial  # type: ignore
    import serial.tools.list_ports  # type: ignore
    SERIAL_AVAILABLE = True
except ImportError:
    serial = None
    SERIAL_AVAILABLE = False
import time
from config_manager import config_manager


def _get_esp32_sensor_count():
    try:
        n = int(os.environ.get("ESP32_SENSOR_COUNT", "6"))
        return n if n > 0 else 6
    except Exception:
        return 6

try:
    from openpyxl import Workbook, load_workbook
    EXCEL_AVAILABLE = True
except ImportError:
    EXCEL_AVAILABLE = False
    # No mostrar advertencia - solo configurar silenciosamente

class SerialHandler:
    """Clase para manejar la conexión serial en un hilo separado"""
    def __init__(self, callback=None, log_callback=None):
        self.serial_port = None
        self.baudrate = 115200
        self.running = False
        self.thread = None
        self.callback = callback  # Para actualización de UI (Monitor)
        self.log_callback = log_callback  # Para guardado de datos
        self.port_name = ""
        self.is_simulated = False
        self.sample_interval_s = 1.0
        self.value_count = 6
        self.last_callback_time = 0  # Optimización para reducir callbacks

    def set_sample_interval(self, seconds):
        try:
            seconds = float(seconds)
            if seconds <= 0:
                return
            self.sample_interval_s = seconds
        except Exception:
            return

    def set_value_count(self, n):
        try:
            n = int(n)
            if n <= 0:
                return
            self.value_count = n
        except Exception:
            return

    def list_ports(self):
        port_list = []
        if SERIAL_AVAILABLE:
            try:
                ports = serial.tools.list_ports.comports()
                port_list = [port.device for port in ports]
            except Exception as e:
                print(f"Error listando puertos seriales: {e}")
                port_list = []
        # Añadir un puerto simulado para pruebas sin hardware
        port_list.append("Simulador ESP32")
        return port_list

    def connect(self, port, baudrate=115200):
        self.port_name = port
        self.baudrate = baudrate
        self.running = True
        
        if port == "Simulador ESP32":
            self.is_simulated = True
            self.thread = threading.Thread(target=self._simulate_loop, daemon=True)
            self.thread.start()
            print(f"Conectado al Simulador ESP32")
            return True

        if not SERIAL_AVAILABLE:
            self.running = False
            print("ERROR: pyserial no esta instalado. Instala con: pip install pyserial")
            return False
        
        try:
            self.is_simulated = False
            self.serial_port = serial.Serial(port, baudrate, timeout=1)
            self.port_name = port
            self.baudrate = baudrate
            self.running = True
            self.thread = threading.Thread(target=self._read_loop, daemon=True)
            self.thread.start()
            print(f"Conectado a {port} a {baudrate} baud")
            return True
        except Exception as e:
            self.running = False
            print(f"Error al conectar al puerto {port}: {e}")
            return False

    def disconnect(self):
        self.running = False
        if not self.is_simulated and self.serial_port and self.serial_port.is_open:
            self.serial_port.close()
        if self.thread:
            self.thread.join(timeout=1)
        print("Desconectado del puerto serial")

    def _simulate_loop(self):
        """Loop que genera datos falsos para desarrollo sin hardware"""
        import random
        import time
        while self.running:
            values = [random.uniform(10.0, 50.0) for _ in range(self.value_count)]
            line = ",".join(f"{v:.2f}" for v in values)
            
            # Optimización: limitar callbacks
            current_time = time.time()
            if current_time - self.last_callback_time >= 0.1:  # Máximo 10 callbacks por segundo
                if self.callback:
                    self.callback(line)
                if self.log_callback:
                    self.log_callback(line)
                self.last_callback_time = current_time

            time.sleep(self.sample_interval_s)

    def _read_loop(self):
        last_emit_ts = 0.0
        while self.running:
            if self.serial_port and self.serial_port.is_open:
                try:
                    line = self.serial_port.readline().decode('utf-8', errors='ignore').rstrip('\r\n')
                    if line:
                        # Registro de datos crudos (sin throttle de tiempo)
                        if self.log_callback:
                            self.log_callback(line)

                        now_ts = time.monotonic()
                        if (now_ts - last_emit_ts) >= self.sample_interval_s:
                            last_emit_ts = now_ts

                            # Optimización: limitar actualizaciones de la UI (máx 10/s)
                            if now_ts - self.last_callback_time >= 0.1:
                                if self.callback:
                                    self.callback(line)
                                self.last_callback_time = now_ts
                except Exception as e:
                    print(f"Error leyendo serial: {e}")
                    break
            time.sleep(0.01)

class DataLogger:
    def __init__(self, parent, title="Registro de Datos", data_type=None, auto_grid=True):
        self.parent = parent
        self.data_type = data_type  # 'humidificador', 'peltier', 'esp32' o None
        self.logging_enabled = False
        self.esp32_sensor_count = _get_esp32_sensor_count() if self.data_type == 'esp32' else 0
        self.csv_sensor_count = None
        self.scheduled_start_dt = None
        self._schedule_after_id = None
        
        # Cargar configuración guardada según el tipo de datos
        self.data_folder = config_manager.get_data_folder(data_type)
        self.log_filename = ""
        
        # Variables de la interfaz
        self.folder_var = tk.StringVar(value=f"Carpeta: {self.data_folder}")
        self.unified_excel_enabled = tk.BooleanVar(value=config_manager.get_unified_excel_enabled())
        
        # Crear frame para el registro de datos
        self.data_frame = ttk.LabelFrame(parent, text=title, padding="10")
        if auto_grid:
            self.data_frame.grid(row=2, column=0, columnspan=2, sticky='we', pady=5)
        self.data_frame.columnconfigure(1, weight=1)
        
        # Botón para seleccionar carpeta
        self.select_folder_button = ttk.Button(self.data_frame, text="Seleccionar Carpeta", command=self.select_folder)
        self.select_folder_button.grid(row=0, column=0, padx=2, pady=1, sticky=tk.W)
        
        # Label para mostrar la carpeta seleccionada
        self.folder_label = ttk.Label(self.data_frame, textvariable=self.folder_var, wraplength=300, justify=tk.LEFT)
        self.folder_label.grid(row=0, column=1, sticky='we', padx=2)
        
        next_row = 1

        # --- Sección Serial (solo si es tipo esp32) ---
        if self.data_type == 'esp32':
            self.serial_handler = SerialHandler(log_callback=self._handle_serial_log)
            self.serial_handler.set_value_count(self.esp32_sensor_count)
            self._setup_serial_ui(next_row)
        
        # Verificar si la carpeta guardada existe
        self.verify_saved_folder()
    
    def _setup_serial_ui(self, start_row):
        """Configura la interfaz para la conexión serial"""
        serial_frame = ttk.LabelFrame(self.data_frame, text="Conexión Serial (ESP32)", padding="3")
        serial_frame.grid(row=start_row, column=0, columnspan=2, sticky='we', pady=2)
        serial_frame.columnconfigure(1, weight=1)

        ttk.Label(serial_frame, text="Puerto:").grid(row=0, column=0, padx=2, pady=1, sticky=tk.W)
        
        self.port_var = tk.StringVar(value=config_manager.get_last_serial_port())
        self.port_combo = ttk.Combobox(serial_frame, textvariable=self.port_var)
        self.port_combo['values'] = self.serial_handler.list_ports()
        self.port_combo.grid(row=0, column=1, padx=2, pady=1, sticky='we')
        
        self.refresh_ports_button = ttk.Button(serial_frame, text="Recargar", command=self._refresh_ports)
        self.refresh_ports_button.grid(row=0, column=2, padx=2, pady=1)

        ttk.Label(serial_frame, text="Intervalo (s):").grid(row=1, column=0, padx=2, pady=1, sticky=tk.W)
        self.sample_interval_var = tk.StringVar(value="1")
        self.sample_interval_combo = ttk.Combobox(serial_frame, textvariable=self.sample_interval_var, width=8, state="readonly")
        self.sample_interval_combo['values'] = ("0.5", "1", "2", "5", "10")
        self.sample_interval_combo.grid(row=1, column=1, padx=2, pady=1, sticky=tk.W)
        self.sample_interval_combo.bind("<<ComboboxSelected>>", self._on_sample_interval_change)
        self.serial_handler.set_sample_interval(self.sample_interval_var.get())

        ttk.Label(serial_frame, text="Sensores:").grid(row=1, column=2, padx=2, pady=1, sticky=tk.W)
        self.sensor_count_var = tk.StringVar(value=str(self.esp32_sensor_count or 0))
        self.sensor_count_label = ttk.Label(serial_frame, textvariable=self.sensor_count_var)
        self.sensor_count_label.grid(row=1, column=3, padx=2, pady=1, sticky=tk.W)

        self.connect_button = ttk.Button(serial_frame, text="Conectar", command=self._toggle_serial)
        self.connect_button.grid(row=2, column=0, columnspan=4, padx=2, pady=1, sticky='we')

        self.csv_log_button = ttk.Button(serial_frame, text="Iniciar Registro CSV", command=self._toggle_csv_logging)
        self.csv_log_button.grid(row=3, column=0, columnspan=4, padx=2, pady=1, sticky='we')

        ttk.Label(serial_frame, text="Programar (HH:MM):").grid(row=4, column=0, padx=2, pady=1, sticky=tk.W)
        self.schedule_time_var = tk.StringVar(value="")
        self.schedule_time_entry = ttk.Entry(serial_frame, textvariable=self.schedule_time_var, width=10)
        self.schedule_time_entry.grid(row=4, column=1, padx=2, pady=1, sticky=tk.W)

        self.schedule_button = ttk.Button(serial_frame, text="Prog.", command=self._schedule_csv_start)
        self.schedule_button.grid(row=4, column=2, padx=2, pady=1, sticky=tk.W)
        self.cancel_schedule_button = ttk.Button(serial_frame, text="Cancelar", command=self._cancel_scheduled_csv_start)
        self.cancel_schedule_button.grid(row=4, column=3, padx=2, pady=1, sticky=tk.W)

        self.schedule_status_var = tk.StringVar(value="")
        self.schedule_status_label = ttk.Label(serial_frame, textvariable=self.schedule_status_var, foreground="gray", font=("TkDefaultFont", 8))
        self.schedule_status_label.grid(row=5, column=0, columnspan=4, padx=2, pady=(0, 2), sticky=tk.W)

    def _update_sensor_count_label(self):
        if not hasattr(self, 'sensor_count_var'):
            return
        try:
            self.sensor_count_var.set(str(self.esp32_sensor_count or 0))
        except Exception:
            return

    def _on_sample_interval_change(self, event=None):
        if hasattr(self, 'serial_handler'):
            self.serial_handler.set_sample_interval(self.sample_interval_var.get())

    def _refresh_ports(self):
        self.port_combo['values'] = self.serial_handler.list_ports()

    def _toggle_serial(self):
        if not self.serial_handler.running:
            port = self.port_var.get()
            if not port:
                messagebox.showwarning("Atención", "Selecciona un puerto COM")
                return
            
            if self.serial_handler.connect(port, config_manager.get_serial_baudrate()):
                self.connect_button.config(text="Desconectar")
                config_manager.set_last_serial_port(port)
            else:
                messagebox.showerror("Error", f"No se pudo conectar al puerto {port}")
        else:
            self.serial_handler.disconnect()
            self.connect_button.config(text="Conectar")

    def _toggle_csv_logging(self):
        if self.data_type != 'esp32':
            return
        if not self.logging_enabled:
            # Verificar que hay una carpeta seleccionada
            if not self.data_folder or not os.path.isdir(self.data_folder):
                messagebox.showerror(
                    "Sin carpeta",
                    "No hay una carpeta válida seleccionada.\n"
                    "Por favor usa el botón 'Seleccionar Carpeta' antes de iniciar el registro."
                )
                return
            print(f"[INFO] Iniciando registro CSV en: {self.data_folder}")
            if not self.initialize_log_file():
                messagebox.showerror("Error", "No se pudo crear el archivo de registro.\nRevisa la consola para más detalles.")
                return
            self.logging_enabled = True
            if hasattr(self, 'csv_log_button'):
                self.csv_log_button.config(text="Detener Registro CSV")
            print(f"[INFO] Registro activo: {self.log_filename}")
        else:
            self.logging_enabled = False
            if hasattr(self, 'csv_log_button'):
                self.csv_log_button.config(text="Iniciar Registro CSV")
            print(f"[INFO] Registro detenido.")

    def _parse_time_of_day(self, text):
        text = (text or "").strip()
        if not text:
            return None
        parts = text.split(":")
        if len(parts) not in (2, 3):
            return None
        try:
            hh = int(parts[0])
            mm = int(parts[1])
            ss = int(parts[2]) if len(parts) == 3 else 0
        except Exception:
            return None
        if not (0 <= hh <= 23 and 0 <= mm <= 59 and 0 <= ss <= 59):
            return None
        return hh, mm, ss

    def _schedule_csv_start(self):
        if self.data_type != 'esp32':
            return
        t = self._parse_time_of_day(self.schedule_time_var.get() if hasattr(self, 'schedule_time_var') else "")
        if not t:
            messagebox.showerror("Error", "Hora inválida. Usa HH:MM o HH:MM:SS")
            return
        hh, mm, ss = t

        now = datetime.datetime.now()
        target = now.replace(hour=hh, minute=mm, second=ss, microsecond=0)
        if target <= now:
            target = target + datetime.timedelta(days=1)

        self.scheduled_start_dt = target
        if hasattr(self, 'schedule_status_var'):
            self.schedule_status_var.set(f"Programado: {target.strftime('%Y-%m-%d %H:%M:%S')}")

        self._cancel_after_timer_only()
        self._schedule_after_id = self.parent.after(500, self._check_scheduled_start)

    def _cancel_after_timer_only(self):
        try:
            if self._schedule_after_id is not None and hasattr(self.parent, 'after_cancel'):
                self.parent.after_cancel(self._schedule_after_id)
        except Exception as e:
            print(f"Error cancelando timer programado: {e}")
        self._schedule_after_id = None

    def _cancel_scheduled_csv_start(self):
        self.scheduled_start_dt = None
        self._cancel_after_timer_only()
        if hasattr(self, 'schedule_status_var'):
            self.schedule_status_var.set("")

    def _check_scheduled_start(self):
        if not self.scheduled_start_dt:
            self._schedule_after_id = None
            return

        now = datetime.datetime.now()
        if now >= self.scheduled_start_dt:
            self.scheduled_start_dt = None
            self._schedule_after_id = None
            if hasattr(self, 'schedule_status_var'):
                self.schedule_status_var.set("Iniciando registro CSV...")
            # Iniciar si aún no está activo
            if not self.logging_enabled:
                self._toggle_csv_logging()
            if hasattr(self, 'schedule_status_var'):
                self.schedule_status_var.set("")
            return

        # Seguir esperando
        try:
            remaining = self.scheduled_start_dt - now
            if hasattr(self, 'schedule_status_var'):
                total_s = int(remaining.total_seconds())
                if total_s < 0:
                    total_s = 0
                self.schedule_status_var.set(
                    f"Programado: {self.scheduled_start_dt.strftime('%Y-%m-%d %H:%M:%S')} (en {total_s}s)")
        except Exception as e:
            print(f"Error actualizando estado de programación: {e}")

        self._schedule_after_id = self.parent.after(1000, self._check_scheduled_start)

    def _handle_serial_log(self, raw_line):
        """Callback procesa línea serial y la guarda"""
        # Primero guardamos los datos crudos si el registro está activo
        if self.logging_enabled:
            self.log_data(raw_line)

        import re
        # Extraer números o palabras (separados por coma, espacio, tab o barra)
        parts = re.split(r'[,\s\t\|]+', raw_line)
        parts = [p.strip() for p in parts if p.strip()]
        
        if not parts:
            return

        detected_count = len(parts)
        if detected_count > 0 and detected_count > (self.esp32_sensor_count or 0):
            # Actualizamos la vista de sensores si llegan MÁS datos
            self.esp32_sensor_count = detected_count
            if hasattr(self, 'serial_handler'):
                self.serial_handler.set_value_count(detected_count)
            try:
                if hasattr(self.parent, 'after'):
                    self.parent.after(0, self._update_sensor_count_label)
            except Exception as e:
                print(f"Error actualizando contador de sensores: {e}")
            # NOTA: Se eliminó el reseteo del archivo (log_filename = "") para evitar que 
            # variaciones temporales en el buffer serial generen un csv nuevo cada segundo.

    def log_data(self, data_row):
        if not self.data_folder:
            print("[ERROR] log_data: data_folder no está configurado. Por favor selecciona una carpeta.")
            return False
        try:
            self.check_and_create_daily_folder()
            current_date = datetime.datetime.now().strftime('%Y-%m-%d')
            if not self.log_filename or current_date not in self.log_filename:
                print(f"[INFO] Inicializando archivo de log para {current_date}...")
                if not self.initialize_log_file():
                    print("[ERROR] No se pudo inicializar el archivo de log.")
                    return False
                config_manager.set_last_session_date(current_date)
            
            with open(self.log_filename, "a", newline='', encoding='utf-8') as f:
                if self.data_type == 'esp32':
                    # Prepend Fecha y Hora a los datos del ESP32
                    now = datetime.datetime.now()
                    fecha = now.strftime('%Y-%m-%d')
                    hora = now.strftime('%H:%M:%S')
                    f.write(f"{fecha},{hora},{data_row}\n")
                else:
                    csv.writer(f).writerow(data_row)
            return True
        except Exception as e:
            print(f"[ERROR] log_data falló: {e}")
            return False

    def verify_saved_folder(self):
        """Verifica si la carpeta guardada existe y es válida"""
        if self.data_folder and os.path.isdir(self.data_folder):
            print(f"Carpeta guardada encontrada y valida: {self.data_folder}")
            self.folder_var.set(f"Carpeta: {self.data_folder}")
        else:
            print(f"Carpeta guardada no valida: {self.data_folder}")
            # Crear carpeta por defecto si no existe
            try:
                os.makedirs(self.data_folder, exist_ok=True)
                print(f"Carpeta por defecto creada: {self.data_folder}")
            except Exception as e:
                print(f"Error al crear carpeta por defecto: {e}")
                import tempfile
                self.data_folder = tempfile.gettempdir()
                print(f"Usando carpeta temporal: {self.data_folder}")
    
    def on_excel_checkbox_change(self):
        """Maneja el cambio en el checkbox de Excel unificado"""
        config_manager.set_unified_excel_enabled(self.unified_excel_enabled.get())
    
    def reset_to_default_folder(self):
        """Resetea la carpeta a la configuración por defecto"""
        try:
            default_folder = config_manager.default_config["data_folder"]
            os.makedirs(default_folder, exist_ok=True)
            if config_manager.set_data_folder(default_folder):
                self.data_folder = default_folder
                self.folder_var.set(f"Carpeta: {self.data_folder}")
                messagebox.showinfo("Carpeta Resetada", f"Carpeta reseteada a:\n{default_folder}")
        except Exception as e:
            messagebox.showerror("Error", f"Error al resetear carpeta: {e}")
    
    def select_folder(self):
        initial_dir = self.data_folder if self.data_folder and os.path.isdir(self.data_folder) else os.path.expanduser("~")
        tipo_nombre = self.data_type.capitalize() if self.data_type else "Datos"
        selected = filedialog.askdirectory(initialdir=initial_dir, title=f"Selecciona Carpeta para {tipo_nombre}")
        if selected and os.access(selected, os.W_OK):
            self.data_folder = selected
            self.folder_var.set(f"Carpeta: {self.data_folder}")
            config_manager.set_data_folder(selected, self.data_type)
        elif selected:
            messagebox.showerror("Error", "No tienes permisos de escritura en esa carpeta.")

    def show_config_info(self):
        """Muestra información detallada de la configuración actual"""
        try:
            current_folder = config_manager.get_data_folder(self.data_type)
            info_msg = f"CONFIGURACION ({self.data_type or 'General'})\n"
            info_msg += "=" * 40 + "\n"
            info_msg += f"Carpeta: {current_folder}\n"
            info_msg += f"Excel Unificado: {'Habilitado' if config_manager.get_unified_excel_enabled() else 'Deshabilitado'}\n"
            messagebox.showinfo("Configuración", info_msg)
        except Exception as e:
            messagebox.showerror("Error", f"Error al mostrar info: {e}")

    def show_folder_structure(self):
        """Muestra la estructura de carpetas organizadas por día"""
        if not self.data_folder: return
        try:
            daily_folders = [d for d in os.listdir(self.data_folder) if os.path.isdir(os.path.join(self.data_folder, d))]
            daily_folders.sort(reverse=True)
            msg = "Estructura por días:\n\n"
            for folder in daily_folders[:5]: # Mostrar solo los últimos 5 días
                msg += f"{folder}\n"
            messagebox.showinfo("Estructura de Carpetas", msg)
        except Exception as e:
            messagebox.showerror("Error", f"Error: {e}")

    def get_csv_files_same_day(self, date_str):
        daily_folder = os.path.join(self.data_folder, date_str)
        if not os.path.exists(daily_folder): return []
        return sorted(glob.glob(os.path.join(daily_folder, "*.csv")))

    def create_unified_excel(self, date_str, csv_files):
        if not EXCEL_AVAILABLE: return None
        try:
            daily_folder = os.path.join(self.data_folder, date_str)
            excel_filename = os.path.join(daily_folder, f"datos_unificados_{date_str}.xlsx")
            wb = Workbook()
            wb.remove(wb.active)
            for csv_file in csv_files:
                sheet_name = os.path.splitext(os.path.basename(csv_file))[0][:31]
                ws = wb.create_sheet(title=sheet_name)
                with open(csv_file, 'r', newline='', encoding='utf-8') as f:
                    for r_idx, row in enumerate(csv.reader(f), 1):
                        for c_idx, val in enumerate(row, 1):
                            ws.cell(row=r_idx, column=c_idx, value=val)
            wb.save(excel_filename)
            return excel_filename
        except Exception as e:
            print(f"Error Excel: {e}")
            return None

    def check_and_create_daily_folder(self):
        if not self.data_folder: return False
        current_date = datetime.datetime.now().strftime('%Y-%m-%d')
        daily_folder = os.path.join(self.data_folder, current_date)
        if not os.path.exists(daily_folder):
            os.makedirs(daily_folder, exist_ok=True)
            return True
        return False

    def create_daily_unified_excel(self):
        if not self.data_folder or not EXCEL_AVAILABLE: return False
        try:
            date_str = datetime.datetime.now().strftime('%Y-%m-%d')
            csv_files = self.get_csv_files_same_day(date_str)
            if len(csv_files) > 1:
                excel_file = self.create_unified_excel(date_str, csv_files)
                if excel_file:
                    messagebox.showinfo("Éxito", f"Excel unificado creado:\n{os.path.basename(excel_file)}")
                    return True
            return False
        except Exception as e:
            messagebox.showerror("Error", f"Error Excel: {e}")
            return False

    def initialize_log_file(self, headers=None):
        if not self.data_folder:
            print("[ERROR] initialize_log_file: data_folder está vacío.")
            return False
        try:
            print(f"[INFO] Carpeta base: {self.data_folder}")
            os.makedirs(self.data_folder, exist_ok=True)
            date_str = datetime.datetime.now().strftime('%Y-%m-%d')
            daily_folder = os.path.join(self.data_folder, date_str)
            os.makedirs(daily_folder, exist_ok=True)
            print(f"[INFO] Carpeta diaria creada/verificada: {daily_folder}")
            
            if self.data_type == 'esp32':
                # Un único CSV por día — el nombre no lleva hora para no crear múltiples archivos
                self.log_filename = os.path.join(daily_folder, f"datos_ESP32_{date_str}.csv")
            else:
                now_str = datetime.datetime.now().strftime('%H-%M-%S')
                self.log_filename = os.path.join(daily_folder, f"datos_{now_str}.csv")
            
            print(f"[INFO] Archivo de log: {self.log_filename}")
            file_exists = os.path.exists(self.log_filename)
            
            if not file_exists:
                if self.data_type == 'esp32':
                    # Crear archivo con encabezados para Fecha, Hora y los datos crudos
                    with open(self.log_filename, 'w', encoding='utf-8') as f:
                        f.write("Fecha,Hora,Datos\n")
                    print(f"[INFO] Archivo ESP32 creado con encabezados: {self.log_filename}")
                else:
                    if not headers:
                        if self.data_type == 'humidificador':
                            headers = ['Fecha', 'Hora', 'Temperatura (°C)', 'Presión (hPa)', 'Humedad (%)', 'Concentración Agua (g/m³)', 'Flujo Encendido', 'Paso Rutina', 'Modo']
                        elif self.data_type == 'peltier':
                            headers = ['Fecha', 'Hora', 'Temp1 (°C)', 'Temp2 (°C)', 'Potencia (%)', 'Modo']
                        else:
                            headers = ['Fecha', 'Hora', 'Dato']
                    with open(self.log_filename, 'w', newline='', encoding='utf-8') as f:
                        csv.writer(f).writerow(headers)
                    print(f"[INFO] Archivo CSV creado con encabezados: {self.log_filename}")
            else:
                print(f"[INFO] Archivo ya existía, se abre en modo append: {self.log_filename}")
            return True
        except Exception as e:
            print(f"[ERROR] initialize_log_file falló: {e}")
            return False
