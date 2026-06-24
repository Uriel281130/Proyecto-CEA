import os
import time
import datetime
import tkinter as tk
from tkinter import ttk, messagebox
import threading
from data_logger import DataLogger
from hardware import get_gpio, initialize_gpio, find_ds18b20_sensors, read_ds18b20_temp
from rutinas import Rutina
from gui_components import crear_tabla_rutina, crear_selector_carpeta
from config import HISTERESIS, TEMP_OBJETIVO_DEFAULT, PIN_VENTILADOR, PIN_CALENTAR, PIN_ENFRIAR, PIN_FLOW_CONTROL, ALL_CONTROL_PINS

# Obtener instancia de GPIO (singleton compartido)
GPIO = get_gpio()

class PeltierControlApp:
    def __init__(self, root):
        self.root = root
        if hasattr(self.root, "title"):
            self.root.title("Control Peltier v1.7 - Rutina")
        self.running = False
        
        self.peltier_thread = None
        self.stop_event = threading.Event()
        self.histeresis = HISTERESIS
        self.tiempo_inicio = None
        self.tiempo_restante_var = tk.StringVar(value="Tiempo restante: --:--")
        self._timer_id = None  # ID del timer para tiempo restante

        # --- Rutina de pasos ---
        self.rutina = Rutina()

        self.sensor_folder_1, self.sensor_folder_2 = find_ds18b20_sensors()
        if not self.sensor_folder_1 or not self.sensor_folder_2:
            messagebox.showwarning(
                "Error Sensores DS18B20",
                "No se encontraron dos sensores DS18B20.\n"
                "La lectura y control de temperatura podrían fallar o ser imprecisos.\n"
                "\nSe simularán los datos de temperatura para pruebas.")
        elif not self.sensor_folder_1:
            messagebox.showwarning("Error Sensores DS18B20", "Falta el sensor DS18B20 primario.\nSe simularán los datos de temperatura para pruebas.")
        elif not self.sensor_folder_2:
            messagebox.showwarning("Error Sensores DS18B20", "Falta el sensor DS18B20 secundario.\nSe simularán los datos de temperatura para pruebas.")

        self.temp1_var = tk.StringVar(value="--.-- °C")
        self.temp2_var = tk.StringVar(value="--.-- °C")
        self.temp_avg_var = tk.StringVar(value="--.-- °C")
        self.spinbox_target_temp_var = tk.DoubleVar(value=TEMP_OBJETIVO_DEFAULT)
        self.display_target_temp_var = tk.StringVar(value=f"{TEMP_OBJETIVO_DEFAULT:.2f} °C")
        self.status_var = tk.StringVar(value="Estado: Apagado. Monitoreando DS18B20.")
        self.peltier_status_var = tk.StringVar(value="Peltier: Inactivo")

        main_frame = ttk.Frame(root, padding="10")
        main_frame.grid(row=0, column=0, sticky='nsew')
        root.grid_rowconfigure(0, weight=1)
        root.grid_columnconfigure(0, weight=1)

        # Configurar pesos para que las columnas se expandan
        main_frame.columnconfigure(0, weight=1)  # Columna izquierda
        main_frame.columnconfigure(1, weight=2)  # Columna derecha (más ancha)
        main_frame.rowconfigure(0, weight=1)     # Fila para lecturas
        main_frame.rowconfigure(1, weight=1)     # Fila para control peltier

        # --- COLUMNA IZQUIERDA: Lecturas de Sensores ---
        readings_frame = ttk.LabelFrame(main_frame, text="Lecturas Sensores DS18B20", padding="10")
        readings_frame.grid(row=0, column=0, sticky='nsew', padx=(0,5), pady=5)
        readings_frame.columnconfigure(1, weight=1)

        ttk.Label(readings_frame, text="Temp Sensor 1:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=2)
        ttk.Label(readings_frame, textvariable=self.temp1_var).grid(row=0, column=1, sticky=tk.W, padx=5, pady=2)
        ttk.Label(readings_frame, text="Temp Sensor 2:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=2)
        ttk.Label(readings_frame, textvariable=self.temp2_var).grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)
        ttk.Label(readings_frame, text="Temp Promedio:").grid(row=2, column=0, sticky=tk.W, padx=5, pady=2)
        ttk.Label(readings_frame, textvariable=self.temp_avg_var, font=('TkDefaultFont', 10, 'bold')).grid(row=2, column=1, sticky=tk.W, padx=5, pady=2)

        # Sistema Peltier (ahora en la columna izquierda, debajo de los sensores)
        peltier_frame = ttk.LabelFrame(main_frame, text="Sistema Peltier", padding="10")
        peltier_frame.grid(row=1, column=0, sticky='nsew', padx=(0,5), pady=5)
        peltier_frame.columnconfigure(0, weight=1)
        peltier_frame.columnconfigure(1, weight=1)

        objetivo_frame = ttk.Frame(peltier_frame)
        objetivo_frame.grid(row=0, column=0, columnspan=2, sticky=tk.W, padx=5, pady=5)
        ttk.Label(peltier_frame, text="Objetivo ACTIVO:").grid(row=1, column=0, sticky=tk.E, padx=5)
        ttk.Label(peltier_frame, textvariable=self.display_target_temp_var, font=('TkDefaultFont', 10, 'italic')).grid(row=1, column=1, sticky=tk.W, padx=5)
        ttk.Label(peltier_frame, text="Estado Peltier:").grid(row=2, column=0, sticky=tk.W, padx=5)
        ttk.Label(peltier_frame, textvariable=self.peltier_status_var, font=('TkDefaultFont', 10, 'italic')).grid(row=2, column=1, sticky=tk.W, padx=5)
        ttk.Label(peltier_frame, textvariable=self.tiempo_restante_var, font=('TkDefaultFont', 10, 'bold')).grid(row=3, column=0, columnspan=2, sticky=tk.W, padx=5, pady=(0,5))

        on_off_frame = ttk.Frame(peltier_frame)
        on_off_frame.grid(row=4, column=0, columnspan=2, pady=10)
        self.on_button = ttk.Button(on_off_frame, text="Encender Peltier", command=self.start_peltier, width=18)
        self.on_button.pack(side=tk.LEFT, padx=10)
        self.off_button = ttk.Button(on_off_frame, text="Apagar Peltier", command=self.stop_peltier, state=tk.DISABLED, width=18)
        self.off_button.pack(side=tk.LEFT, padx=10)

        # --- COLUMNA DERECHA: Rutina de pasos ---
        right_column_frame = ttk.Frame(main_frame)
        right_column_frame.grid(row=0, column=1, rowspan=2, sticky='nsew', padx=(5,0), pady=5)
        right_column_frame.columnconfigure(0, weight=1)
        right_column_frame.rowconfigure(1, weight=1) # Hacer que la rutina se expanda

        # Status frame (ahora arriba de la rutina)
        status_frame = ttk.Frame(right_column_frame, relief=tk.SUNKEN, borderwidth=1)
        status_frame.grid(row=0, column=0, sticky='ew', pady=(0,5))
        status_frame.columnconfigure(0, weight=1)
        ttk.Label(status_frame, textvariable=self.status_var, anchor=tk.W).pack(side=tk.LEFT, padx=5, pady=2)

        rutina_frame = ttk.LabelFrame(right_column_frame, text="Rutina de Temperaturas", padding="10")
        rutina_frame.grid(row=1, column=0, sticky='nsew')
        rutina_frame.columnconfigure(1, weight=1)
        rutina_frame.rowconfigure(0, weight=1)  # Hacer que la tabla se expanda
        
        # Crear tabla de rutina con scroll
        self.rutina_tree = crear_tabla_rutina(rutina_frame, ["temp", "min"], ["Temp (°C)", "Minutos"])
        
        # Entradas para nuevo paso
        self.nueva_temp_var = tk.StringVar()
        self.nuevo_min_var = tk.StringVar()
        
        # Frame para controles de rutina
        rutina_controls_frame = ttk.Frame(rutina_frame)
        rutina_controls_frame.grid(row=1, column=0, columnspan=2, sticky='ew', pady=5)
        rutina_controls_frame.columnconfigure(1, weight=1)
        rutina_controls_frame.columnconfigure(3, weight=1)
        
        ttk.Label(rutina_controls_frame, text="Temp (°C):").grid(row=0, column=0, sticky=tk.W, padx=(0,5))
        ttk.Entry(rutina_controls_frame, textvariable=self.nueva_temp_var, width=7).grid(row=0, column=1, sticky=tk.W, padx=5)
        ttk.Label(rutina_controls_frame, text="Minutos:").grid(row=0, column=2, sticky=tk.W, padx=(10,5))
        ttk.Entry(rutina_controls_frame, textvariable=self.nuevo_min_var, width=7).grid(row=0, column=3, sticky=tk.W, padx=5)
        
        # Frame para botones de rutina
        rutina_buttons_frame = ttk.Frame(rutina_frame)
        rutina_buttons_frame.grid(row=2, column=0, columnspan=2, sticky='ew', pady=5)
        rutina_buttons_frame.columnconfigure(0, weight=1)
        rutina_buttons_frame.columnconfigure(1, weight=1)
        
        ttk.Button(rutina_buttons_frame, text="Agregar Paso", command=self.agregar_paso_rutina).grid(row=0, column=0, sticky='ew', padx=(0,5))
        ttk.Button(rutina_buttons_frame, text="Eliminar Paso", command=self.eliminar_paso_rutina).grid(row=0, column=1, sticky='ew', padx=(5,0))


        self.display_target_temp_var.set(f"{TEMP_OBJETIVO_DEFAULT:.2f} °C")
        self.monitor_ds18b20_sensors()
        self.data_logger = DataLogger(main_frame, title="Registro de Datos", data_type='peltier')

    def validate_numeric(self, value_if_allowed):
        if value_if_allowed == "":
            return True
        try:
            float(value_if_allowed)
            return True
        except ValueError:
            return False

    def start_peltier(self):
        if not self.running:
            if not self.data_logger.data_folder:
                messagebox.showwarning("Carpeta no seleccionada", "Por favor selecciona una carpeta para guardar los datos antes de iniciar el sistema.")
                return
            if not self.rutina:
                messagebox.showwarning("Rutina vacía", "Por favor agrega al menos un paso a la rutina antes de iniciar.")
                return
            self.paso_actual = 0
            paso = self.rutina.get_paso_actual()
            self.spinbox_target_temp_var.set(paso["temp"])
            self.tiempo_objetivo_min = paso["min"]
            # Inicializar archivo de registro SOLO usando DataLogger
            headers = ['Fecha', 'Hora', 'Temp1_DS_°C', 'Temp2_DS_°C', 'Temp_Prom_DS_°C', 'Temp_Objetivo_°C', 'Estado_Calefaccion', 'Estado_Enfriamiento', 'Estado_Ventilador', 'Estado_Flujo', 'Paso_Rutina', 'Modo']
            if not self.data_logger.initialize_log_file(headers):
                messagebox.showerror("Error de Archivo", "No se pudo crear el archivo de registro.")
                return
            try:
                GPIO.output(PIN_VENTILADOR, GPIO.HIGH)
                print("GPIO: Ventilador ENCENDIDO para Peltier.")
            except Exception as e:
                print(f"Error al intentar ENCENDER el ventilador para Peltier: {e}")
                messagebox.showwarning("Error GPIO", "No se pudo encender el ventilador para el sistema Peltier.")
            self.running = True
    
            self.stop_event.clear()
            self.status_var.set("Estado: Ejecutando Sistema Peltier...")
            self.peltier_status_var.set("Peltier: Iniciando")
            self.on_button.config(state=tk.DISABLED)
            self.off_button.config(state=tk.NORMAL)
            self.tiempo_inicio = time.time()
            self.update_tiempo_restante()
            self.peltier_thread = threading.Thread(target=self.peltier_loop, daemon=True)
            self.peltier_thread.start()
        else:
            messagebox.showwarning("Advertencia", "El sistema Peltier ya está en ejecución.")
            print("Intento de iniciar sistema Peltier cuando ya estaba corriendo.")

    def stop_peltier(self, emergency=False):
        if self.running:
            action = "Parada de Emergencia" if emergency else "Apagado Normal"
            print(f"Iniciando secuencia de {action} del sistema Peltier...")
            self.status_var.set(f"Estado: Deteniendo Peltier ({action})...")
            self.root.update_idletasks()

            print(f"Apagando relés (calentar/enfriar/ventilador) por {action}...")
            try:
                GPIO.output(PIN_CALENTAR, GPIO.LOW)
                GPIO.output(PIN_ENFRIAR, GPIO.LOW)
                GPIO.output(PIN_VENTILADOR, GPIO.LOW)
                print("Relés apagados.")
            except Exception as e:
                print(f"Error al intentar APAGAR los relés en {action}: {e}")
                messagebox.showwarning("Error GPIO", f"No se pudieron apagar los relés correctamente durante el {action}.")

            self.stop_event.set()

            if not emergency:
                if self.peltier_thread and self.peltier_thread.is_alive():
                    print("Esperando finalización del hilo del sistema Peltier...")
                    self.peltier_thread.join(timeout=15)
                    if self.peltier_thread.is_alive():
                        print("ADVERTENCIA: El hilo del sistema Peltier no terminó limpiamente después de 15 segundos.")
                    else:
                        print("Hilo del sistema Peltier finalizado correctamente.")

            self.running = False
            final_status = "Estado: PARADA DE EMERGENCIA" if emergency else "Estado: Apagado. Monitoreando DS18B20."
            self.status_var.set(final_status)
            self.peltier_status_var.set("Peltier: Inactivo")
            self.on_button.config(state=tk.NORMAL)
            self.off_button.config(state=tk.DISABLED)
            self.tiempo_restante_var.set("Tiempo restante: --:--")
            try:
                GPIO.output(PIN_VENTILADOR, GPIO.LOW)
            except Exception as e:
                print(f"Error al intentar APAGAR el ventilador (estado parado): {e}")
        else:
            self.on_button.config(state=tk.NORMAL)
            self.off_button.config(state=tk.DISABLED)
            self.tiempo_restante_var.set("Tiempo restante: --:--")
            try:
                GPIO.output(PIN_VENTILADOR, GPIO.LOW)
            except Exception as e:
                print(f"Error al intentar APAGAR el ventilador (estado parado): {e}")
            print("El sistema Peltier no estaba en ejecución.")

        # Limpiar timer ID
        if hasattr(self, '_timer_id'):
            self._timer_id = None
        self.tiempo_restante_var.set("Tiempo restante: --:--")

    def on_closing(self):
        # Cancelar timer de tiempo restante
        if hasattr(self, '_timer_id') and self._timer_id:
            try:
                self.root.after_cancel(self._timer_id)
                self._timer_id = None
                print("Timer de tiempo restante cancelado.")
            except Exception as e:
                print(f"Error al cancelar timer: {e}")
        
        if self.running:
            if messagebox.askyesno("Salir", "El sistema Peltier está en ejecución.\n¿Forzar parada y salir?"):
                print("Cierre de ventana detectado mientras corría el sistema Peltier. Iniciando parada normal...")
                self.stop_peltier()
                
                # Desactivar todos los pines explícitamente antes de limpiar
                try:
                    print("Desactivando todos los pines GPIO del peltier...")
                    for pin in ALL_CONTROL_PINS:
                        GPIO.output(pin, GPIO.LOW)
                    print(f"Todos los pines del peltier desactivados: {ALL_CONTROL_PINS}")
                except Exception as e:
                    print(f"Error al desactivar pines GPIO del peltier: {e}")
                
                # Limpiar GPIO antes de cerrar
                try:
                    GPIO.cleanup()
                    print("GPIO del peltier limpiado correctamente.")
                except Exception as e:
                    print(f"Error al limpiar GPIO del peltier: {e}")
                
                self.root.after(100, self.root.destroy)
            else:
                print("Cierre de ventana cancelado por el usuario.")
                return
        else:
            print("Cerrando aplicación del peltier...")
            
            # Desactivar todos los pines explícitamente antes de limpiar
            try:
                print("Desactivando todos los pines GPIO del peltier...")
                for pin in ALL_CONTROL_PINS:
                    GPIO.output(pin, GPIO.LOW)
                print(f"Todos los pines del peltier desactivados: {ALL_CONTROL_PINS}")
            except Exception as e:
                print(f"Error al desactivar pines GPIO del peltier: {e}")
            
            # Limpiar GPIO antes de cerrar
            try:
                GPIO.cleanup()
                print("GPIO del peltier limpiado correctamente.")
            except Exception as e:
                print(f"Error al limpiar GPIO del peltier: {e}")
            
            self.root.destroy()
            try:
                self.tiempo_restante_var.set("Tiempo restante: --:--")
            except tk.TclError:
                pass

    def monitor_ds18b20_sensors(self):
        self.actualizar_estado_rutina()
        if not self.running:
            temp1 = read_ds18b20_temp(self.sensor_folder_1)
            temp2 = read_ds18b20_temp(self.sensor_folder_2)
            valid_temps_ds = []
            if temp1 is not None: valid_temps_ds.append(temp1)
            if temp2 is not None: valid_temps_ds.append(temp2)
            temp_prom_ds = sum(valid_temps_ds) / len(valid_temps_ds) if valid_temps_ds else None
            self.temp1_var.set(f"{temp1:.2f} °C" if temp1 is not None else "Error")
            self.temp2_var.set(f"{temp2:.2f} °C" if temp2 is not None else "Error")
            self.temp_avg_var.set(f"{temp_prom_ds:.2f} °C" if temp_prom_ds is not None else "N/A")
            self.root.after(2000, self.monitor_ds18b20_sensors)

    def peltier_loop(self):
        print("Hilo del sistema Peltier iniciado.")
        intervalo_ciclo = 4
        last_log_time = 0
        objetivo_alcanzado = False
        RAPID_HEAT_THRESHOLD = 2.0  # Umbral de subida rápida (°C)
        while not self.stop_event.is_set():
            start_time_ciclo = time.time()
            # --- Rutina: obtener paso actual ---
            if self.rutina.paso_actual >= len(self.rutina.pasos):
                print("Rutina finalizada. Apagando sistema automáticamente.")
                self.root.after(0, lambda: self.stop_peltier(emergency=False))
                break
            paso = self.rutina.get_paso_actual()
            self.spinbox_target_temp_var.set(paso["temp"])
            self.tiempo_objetivo_min = paso["min"]
            if self.tiempo_inicio is not None and self.tiempo_objetivo_min > 0:
                tiempo_transcurrido = (time.time() - self.tiempo_inicio) / 60.0
                if tiempo_transcurrido >= self.tiempo_objetivo_min:
                    # Si solo hay un paso, o es el último paso, apagar directamente
                    if len(self.rutina.pasos) == 1 or self.rutina.paso_actual + 1 >= len(self.rutina.pasos):
                        print("Rutina finalizada (un solo paso o último paso). Apagando sistema automáticamente.")
                        self.root.after(0, lambda: self.stop_peltier(emergency=False))
                        break
                    else:
                        self.rutina.avanzar()
                        print(f"Avanzando al paso {self.rutina.paso_actual+1} de la rutina.")
                        self.tiempo_inicio = time.time()
                        objetivo_alcanzado = False
                        continue
            temp1 = read_ds18b20_temp(self.sensor_folder_1)
            if self.stop_event.is_set(): break
            temp2 = read_ds18b20_temp(self.sensor_folder_2)
            if self.stop_event.is_set(): break
            valid_temps_ds = []
            if temp1 is not None: valid_temps_ds.append(temp1)
            if temp2 is not None: valid_temps_ds.append(temp2)
            temp_prom_ds = sum(valid_temps_ds) / len(valid_temps_ds) if valid_temps_ds else None
            tem_nominal_actual = self.spinbox_target_temp_var.get()
            estado_calefaccion = "OFF"
            estado_enfriamiento = "OFF"
            peltier_action_msg = "Error Lectura DS"
            estado_ventilador_log = "ON"
            estado_flujo_log = "Manual"  # Estado por defecto del flujo (controlado externamente)
            if temp_prom_ds is not None:
                if temp_prom_ds < tem_nominal_actual - RAPID_HEAT_THRESHOLD:
                    if not self.stop_event.is_set():
                        GPIO.output(PIN_CALENTAR, GPIO.HIGH)
                        GPIO.output(PIN_ENFRIAR, GPIO.LOW)
                        estado_calefaccion = "ON (Rápido)"
                        estado_enfriamiento = "OFF"
                        peltier_action_msg = "Subida rápida"
                    else:
                        estado_calefaccion = "OFF"
                        estado_enfriamiento = "OFF"
                        peltier_action_msg = "Parando..."
                else:
                    lower_threshold = tem_nominal_actual - (self.histeresis / 2)
                    upper_threshold = tem_nominal_actual + (self.histeresis / 2)
                    if not objetivo_alcanzado and lower_threshold <= temp_prom_ds <= upper_threshold:
                        objetivo_alcanzado = True
                        print("Temperatura objetivo alcanzada. Manteniendo temperatura hasta que termine el tiempo objetivo.")
                    if temp_prom_ds < tem_nominal_actual - (self.histeresis / 2):
                        if not self.stop_event.is_set():
                            GPIO.output(PIN_CALENTAR, GPIO.HIGH)
                            GPIO.output(PIN_ENFRIAR, GPIO.LOW)
                            estado_calefaccion = "ON"
                            estado_enfriamiento = "OFF"
                            peltier_action_msg = "Calentando"
                        else:
                            estado_calefaccion = "OFF"
                            estado_enfriamiento = "OFF"
                            peltier_action_msg = "Parando..."
                    elif temp_prom_ds > tem_nominal_actual + (self.histeresis / 2):
                        if not self.stop_event.is_set():
                            GPIO.output(PIN_CALENTAR, GPIO.LOW)
                            GPIO.output(PIN_ENFRIAR, GPIO.HIGH)
                            estado_calefaccion = "OFF"
                            estado_enfriamiento = "ON"
                            peltier_action_msg = "Enfriando"
                        else:
                            estado_calefaccion = "OFF"
                            estado_enfriamiento = "OFF"
                            peltier_action_msg = "Parando..."
                    else:
                        if not self.stop_event.is_set():
                            GPIO.output(PIN_CALENTAR, GPIO.LOW)
                            GPIO.output(PIN_ENFRIAR, GPIO.LOW)
                            estado_calefaccion = "OFF"
                            estado_enfriamiento = "OFF"
                            peltier_action_msg = "Estable"
                        else:
                            estado_calefaccion = "OFF"
                            estado_enfriamiento = "OFF"
                            peltier_action_msg = "Parando..."
            else:
                GPIO.output(PIN_CALENTAR, GPIO.LOW)
                GPIO.output(PIN_ENFRIAR, GPIO.LOW)
                estado_calefaccion = "OFF"
                estado_enfriamiento = "OFF"
                peltier_action_msg = "Error T° DS18B20"
            ahora = datetime.datetime.now()
            ahora_str_corta = ahora.strftime('%H:%M:%S')
            def schedule_gui_update_peltier(t1_ds, t2_ds, t_avg_ds, status_peltier, time_now):
                def update_task():
                    self.temp1_var.set(f"{t1_ds:.2f} °C" if t1_ds is not None else "Error")
                    self.temp2_var.set(f"{t2_ds:.2f} °C" if t2_ds is not None else "Error")
                    self.temp_avg_var.set(f"{t_avg_ds:.2f} °C" if t_avg_ds is not None else "N/A")
                    self.peltier_status_var.set(f"{status_peltier}")
                    if self.running:
                        self.status_var.set(f"Estado: Sistema Peltier Activo ({time_now}) | Paso {self.rutina.paso_actual+1}/{len(self.rutina.pasos)}")
                self.root.after(0, update_task)
            schedule_gui_update_peltier(temp1, temp2, temp_prom_ds, peltier_action_msg, ahora_str_corta)
            current_time = time.time()
            if current_time - last_log_time >= 1.0:
                ahora_str_fecha = ahora.strftime('%d/%m/%Y')
                ahora_str_hora = ahora.strftime('%H:%M:%S')
                log_temp1 = f"{temp1:.3f}" if temp1 is not None else "N/A"
                log_temp2 = f"{temp2:.3f}" if temp2 is not None else "N/A"
                log_temp_prom = f"{temp_prom_ds:.2f}" if temp_prom_ds is not None else "N/A"
                log_temp_obj = f"{tem_nominal_actual:.2f}"
                modo = 'Simulación' if self.sensor_folder_1 is None or self.sensor_folder_2 is None else 'Real'
                data_row = [ahora_str_fecha, ahora_str_hora, log_temp1, log_temp2, log_temp_prom, log_temp_obj, estado_calefaccion, estado_enfriamiento, estado_ventilador_log, estado_flujo_log, f"{self.rutina.paso_actual+1}/{len(self.rutina.pasos)}", modo]
                
                if not self.data_logger.log_data(data_row):
                    def schedule_log_error_update():
                        self.status_var.set(f"Estado: SISTEMA PELTIER ACTIVO ERROR AL ESCRIBIR LOG ({ahora_str_corta})")
                    self.root.after(0, schedule_log_error_update)
                last_log_time = current_time
            elapsed_time_ciclo = time.time() - start_time_ciclo
            wait_time = max(0, intervalo_ciclo - elapsed_time_ciclo)
            stopped_early = self.stop_event.wait(timeout=wait_time)
            if stopped_early:
                print("Hilo Peltier: Evento de parada recibida durante la espera. Saliendo.")
                break
        print("Hilo del sistema Peltier finalizado.")

    def update_tiempo_restante(self):
        """Actualiza el tiempo restante con manejo robusto de errores para Raspberry Pi"""
        try:
            # Verificar que el widget root exista
            if not (hasattr(self, 'root') and self.root and hasattr(self.root, 'winfo_exists')):
                print("[DEBUG] Widget root no disponible, deteniendo timer")
                return
                
            if not self.root.winfo_exists():
                print("[DEBUG] Widget root destruido, deteniendo timer")
                return
            
            # Verificar que la variable de tiempo restante exista
            if not (hasattr(self, 'tiempo_restante_var') and self.tiempo_restante_var):
                print("[DEBUG] Variable de tiempo restante no disponible")
                return
            
            if self.running and self.tiempo_inicio is not None and self.tiempo_objetivo_min > 0:
                tiempo_transcurrido = (time.time() - self.tiempo_inicio)
                tiempo_restante = max(0, self.tiempo_objetivo_min * 60 - tiempo_transcurrido)
                minutos = int(tiempo_restante // 60)
                segundos = int(tiempo_restante % 60)
                
                try:
                    self.tiempo_restante_var.set(f"Tiempo restante: {minutos:02d}:{segundos:02d}")
                except tk.TclError as e:
                    print(f"[DEBUG] Error al actualizar variable de tiempo: {e}")
                    return
                
                # Solo continuar si hay tiempo restante y el sistema sigue corriendo
                if tiempo_restante > 0 and self.running:
                    # Cancelar timer anterior si existe
                    if hasattr(self, '_timer_id') and self._timer_id:
                        try:
                            self.root.after_cancel(self._timer_id)
                        except tk.TclError:
                            pass
                    
                    # Programar siguiente actualización
                    try:
                        self._timer_id = self.root.after(1000, self.update_tiempo_restante)
                    except tk.TclError as e:
                        print(f"[DEBUG] Error al programar siguiente actualización: {e}")
                else:
                    try:
                        self.tiempo_restante_var.set("Tiempo restante: 00:00")
                    except tk.TclError:
                        pass
                    # Limpiar timer ID
                    if hasattr(self, '_timer_id'):
                        self._timer_id = None
            else:
                try:
                    self.tiempo_restante_var.set("Tiempo restante: --:--")
                except tk.TclError:
                    pass
                # Limpiar timer ID
                if hasattr(self, '_timer_id'):
                    self._timer_id = None
                    
        except Exception as e:
            print(f"[ERROR] Error inesperado en update_tiempo_restante: {e}")
            # Limpiar timer ID en caso de error
            if hasattr(self, '_timer_id'):
                self._timer_id = None

    # --- Métodos para la rutina ---
    def agregar_paso_rutina(self):
        try:
            temp = float(self.nueva_temp_var.get())
            minutos = float(self.nuevo_min_var.get())
            if not (0.0 <= temp <= 100.0):
                messagebox.showwarning("Valor Inválido", "La temperatura debe estar entre 0 y 100°C.")
                return
            if not (0.1 <= minutos <= 180):
                messagebox.showwarning("Valor Inválido", "El tiempo debe estar entre 0.1 y 180 minutos.")
                return
            self.rutina.agregar_paso({"temp": temp, "min": minutos})
            self.rutina_tree.insert("", "end", values=(f"{temp:.2f}", f"{minutos:.2f}"))
            self.nueva_temp_var.set("")
            self.nuevo_min_var.set("")
            self.actualizar_estado_rutina()
        except ValueError:
            messagebox.showerror("Error", "Valores inválidos para el paso.")

    def eliminar_paso_rutina(self):
        selected = self.rutina_tree.selection()
        indices = [self.rutina_tree.index(item) for item in selected]
        indices.sort(reverse=True)
        for idx in indices:
            self.rutina.eliminar_paso(idx)
        for item in selected:
            self.rutina_tree.delete(item)
        if self.rutina.paso_actual >= len(self.rutina.pasos):
            self.rutina.paso_actual = max(0, len(self.rutina.pasos)-1)
        self.actualizar_estado_rutina()

    def actualizar_estado_rutina(self):
        self.status_var.set("Modo Rutina: Los pasos de la rutina controlan temperatura y tiempo.")

if __name__ == "__main__":
    root = tk.Tk()
    # Llamar a la inicialización de GPIO
    initialize_gpio()
    app = PeltierControlApp(root)
    try:
        print("Iniciando interfaz gráfica...")
        root.mainloop()
    except KeyboardInterrupt:
        print("\nInterrupción de teclado detectada. Cerrando...")
    finally:
        print("Aplicación cerrada.")