import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import time
import datetime
import tkinter as tk
from tkinter import ttk, messagebox
import threading
from data_logger import DataLogger
from hardware import get_gpio, initialize_gpio, get_bme280, BME280Sim
from rutinas import Rutina
from gui_components import crear_tabla_rutina, crear_selector_carpeta
from config import HISTERESIS, PIN_VENTILADOR, PIN_CALENTAR, PIN_ENFRIAR, PIN_HUMIDIFIER, PIN_FLOW_CONTROL, ALL_CONTROL_PINS

GPIO = get_gpio()
bme280 = get_bme280()

class HumidificadorFlujoApp:
    def __init__(self, parent):
        self.parent = parent
        self.frame = ttk.Frame(parent)
        self.frame.grid(row=0, column=0, sticky='nsew')
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)

        # Configurar pesos para que las columnas se expandan
        self.frame.columnconfigure(0, weight=1)  # Columna izquierda
        self.frame.columnconfigure(1, weight=2)  # Columna derecha (rutinas, más ancha)
        self.frame.rowconfigure(0, weight=1)     # Fila principal para controles y sensores
        self.frame.rowconfigure(1, weight=0)     # Fila para guardado de datos (tamaño fijo)

        # Variables de estado
        self.hysteresis_threshold = HISTERESIS
        self.estado_control_automatico = 0
        self.humidificador_estado_logica = 0
        self.flow_estado_logica = 0  # El flujo inicia apagado
        self.tiempo_objetivo_min = 10
        self.inicio_rampa_timestamp = None
        self.rampa_cumplida = False
        self.latest_temperature = None
        self.latest_pressure = None
        self.latest_humidity = None
        self.stop_thread_event = threading.Event()
        self.control_thread = None
        self.auto_save_active = False
        self.save_interval_id = None
        self._timer_id = None  # ID del timer para tiempo restante

        # --- Rutina de pasos ---
        self.rutina = Rutina()  # Usar clase Rutina

        # --- GUI ---
        self.style = ttk.Style()
        self.style.theme_use('clam')
        self.style.configure('Emergency.TButton', background='#FF0000', foreground='white', font=('Arial', 12, 'bold'))
        self.style.map('Emergency.TButton',
              background=[('active', '#CC0000'), ('!active', '#FF0000'), ('disabled', 'gray')],
              foreground=[('active', 'white'), ('disabled', 'darkgray')])

        # --- COLUMNA IZQUIERDA: Sensores y Control de Humidificador ---
        left_column_frame = ttk.Frame(self.frame)
        left_column_frame.grid(row=0, column=0, sticky='nsew', padx=(0,5), pady=5)
        left_column_frame.columnconfigure(0, weight=1)
        left_column_frame.rowconfigure(1, weight=1)  # Hacer que el control se expanda

        # Frame de Sensores (parte superior izquierda)
        self.humidifier_frame = ttk.LabelFrame(left_column_frame)
        self.humidifier_frame.grid(row=0, column=0, sticky='ew', pady=(0,5))
        self.humidifier_frame.columnconfigure(0, weight=1)

        self.sensor_frame = ttk.LabelFrame(self.humidifier_frame, text="Datos del Sensor BME280")
        self.sensor_frame.grid(row=0, column=0, padx=5, pady=5, sticky="ew")
        self.sensor_frame.columnconfigure(1, weight=1)

        self.label_temp = ttk.Label(self.sensor_frame, text="Temperatura:")
        self.label_temp.grid(row=0, column=0, padx=5, pady=2, sticky="w")
        self.label_temp_value = ttk.Label(self.sensor_frame, text="-- °C")
        self.label_temp_value.grid(row=0, column=1, padx=5, pady=2, sticky="w")

        self.label_pres = ttk.Label(self.sensor_frame, text="Presión:")
        self.label_pres.grid(row=1, column=0, padx=5, pady=2, sticky="w")
        self.label_pres_value = ttk.Label(self.sensor_frame, text="-- hPa")
        self.label_pres_value.grid(row=1, column=1, padx=5, pady=2, sticky="w")

        self.label_hum = ttk.Label(self.sensor_frame, text="Humedad Actual:")
        self.label_hum.grid(row=2, column=0, padx=5, pady=2, sticky="w")
        self.label_hum_value = ttk.Label(self.sensor_frame, text="-- %")
        self.label_hum_value.grid(row=2, column=1, padx=5, pady=2, sticky="w")

        self.label_water_conc = ttk.Label(self.sensor_frame, text="Concentración de Agua:")
        self.label_water_conc.grid(row=3, column=0, padx=5, pady=2, sticky="w")
        self.label_water_conc_value = ttk.Label(self.sensor_frame, text="-- g/m³")
        self.label_water_conc_value.grid(row=3, column=1, padx=5, pady=2, sticky="w")

        self.label_target_humidity = ttk.Label(self.sensor_frame, text="Humedad Objetivo:")
        self.label_target_humidity.grid(row=4, column=0, padx=5, pady=5, sticky="w")
        self.label_target_humidity_value = ttk.Label(self.sensor_frame, text=f"-- min", font=('Arial', 10, 'bold'))
        self.label_target_humidity_value.grid(row=4, column=1, padx=5, pady=5, sticky="w")

        self.label_time_remaining = ttk.Label(self.sensor_frame, text="Tiempo restante: --:--", font=('Arial', 10, 'bold'))
        self.label_time_remaining.grid(row=5, column=0, columnspan=2, padx=5, pady=5, sticky="w")

        # Control de Humidificador (parte inferior izquierda)
        self.control_humidifier_frame = ttk.LabelFrame(left_column_frame, text="  Modo de Control")
        self.control_humidifier_frame.grid(row=1, column=0, sticky='nsew', pady=5)
        self.control_humidifier_frame.columnconfigure(0, weight=1)
        self.control_humidifier_frame.columnconfigure(1, weight=1)

        self.button_start_auto = ttk.Button(self.control_humidifier_frame, text="Iniciar Control (Encendido Automático)", command=self.start_automatic_control)
        self.button_start_auto.grid(row=0, column=0, columnspan=2, padx=5, pady=5, sticky="ew")

        self.button_manual_pulse = ttk.Button(self.control_humidifier_frame, text="Pulso Manual (1 Pulso)", command=self.manual_pulse)
        self.button_manual_pulse.grid(row=1, column=0, columnspan=2, padx=5, pady=5, sticky="ew")

        self.label_humidifier_status = ttk.Label(self.control_humidifier_frame, text="Estado Humidificador: Inicializando...", font=('Arial', 10, 'italic'))
        self.label_humidifier_status.grid(row=2, column=0, columnspan=2, padx=5, pady=5, sticky="ew")

        # --- COLUMNA DERECHA: Estado de Rutina y Rutinas ---
        right_column_frame = ttk.Frame(self.frame)
        right_column_frame.grid(row=0, column=1, sticky='nsew', padx=(5,0), pady=5)
        right_column_frame.columnconfigure(0, weight=1)
        right_column_frame.rowconfigure(1, weight=1)  # Hacer que las rutinas se expandan

        # --- Estado de Rutina (parte superior derecha) ---
        status_frame = ttk.Frame(right_column_frame, relief=tk.SUNKEN, borderwidth=1)
        status_frame.grid(row=0, column=0, sticky='ew', pady=(0,5))
        status_frame.columnconfigure(0, weight=1)
        
        self.status_var = tk.StringVar(value="Estado: Sin rutina definida")
        ttk.Label(status_frame, textvariable=self.status_var, anchor=tk.W).pack(side=tk.LEFT, padx=5, pady=2)

        # --- Rutina de Pasos (parte inferior derecha) ---
        self.rutina_frame = ttk.LabelFrame(right_column_frame, text="Rutina de Humedad", padding="10")
        self.rutina_frame.grid(row=1, column=0, sticky='nsew', pady=5)
        self.rutina_frame.columnconfigure(1, weight=1)
        self.rutina_frame.rowconfigure(0, weight=1)  # Hacer que la tabla se expanda
        
        # Crear tabla de rutina
        self.rutina_tree = crear_tabla_rutina(self.rutina_frame, ("hum", "min"), ("Humedad (%)", "Minutos"))
        
        # Entradas para nuevo paso
        self.nueva_hum_var = tk.StringVar()
        self.nuevo_min_var = tk.StringVar()
        
        # Frame para controles de rutina
        rutina_controls_frame = ttk.Frame(self.rutina_frame)
        rutina_controls_frame.grid(row=1, column=0, columnspan=2, sticky='ew', pady=5)
        rutina_controls_frame.columnconfigure(1, weight=1)
        rutina_controls_frame.columnconfigure(3, weight=1)
        
        ttk.Label(rutina_controls_frame, text="Humedad (%):").grid(row=0, column=0, sticky="w", padx=(0,5))
        ttk.Entry(rutina_controls_frame, textvariable=self.nueva_hum_var, width=7).grid(row=0, column=1, sticky="w", padx=5)
        ttk.Label(rutina_controls_frame, text="Minutos:").grid(row=0, column=2, sticky="w", padx=(10,5))
        ttk.Entry(rutina_controls_frame, textvariable=self.nuevo_min_var, width=7).grid(row=0, column=3, sticky="w", padx=5)
        
        # Frame para botones de rutina
        rutina_buttons_frame = ttk.Frame(self.rutina_frame)
        rutina_buttons_frame.grid(row=2, column=0, columnspan=2, sticky='ew', pady=5)
        rutina_buttons_frame.columnconfigure(0, weight=1)
        rutina_buttons_frame.columnconfigure(1, weight=1)
        
        ttk.Button(rutina_buttons_frame, text="Agregar Paso", command=self.agregar_paso_rutina).grid(row=0, column=0, sticky='ew', padx=(0,5))
        ttk.Button(rutina_buttons_frame, text="Eliminar Paso", command=self.eliminar_paso_rutina).grid(row=0, column=1, sticky='ew', padx=(5,0))

        # --- Control de Flujo (arriba del guardado de datos) ---
        self.flow_control_frame = ttk.LabelFrame(self.frame, text="Control de Flujo (GPIO 27)", padding="5")
        self.flow_control_frame.grid(row=1, column=0, columnspan=2, sticky='ew', padx=10, pady=(5,0))
        self.flow_control_frame.columnconfigure(0, weight=1)
        self.flow_control_frame.columnconfigure(1, weight=1)

        self.btn_encender = ttk.Button(self.flow_control_frame, text="Encender Flujo", command=self.encender_flujo)
        self.btn_encender.grid(row=0, column=0, padx=5, pady=5, sticky="ew")

        self.btn_apagar = ttk.Button(self.flow_control_frame, text="Apagar Flujo", command=self.apagar_flujo)
        self.btn_apagar.grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        self.label_flow_status = tk.Label(self.flow_control_frame, text="Estado Flujo: APAGADO (Manual)", fg="red", font=("Arial", 10, 'italic'))
        self.label_flow_status.grid(row=1, column=0, columnspan=2, padx=5, pady=5, sticky="ew")

        # --- Guardado de Datos (abajo de todo, ocupando ambas columnas) ---
        self.save_frame = ttk.LabelFrame(self.frame)
        self.save_frame.grid(row=2, column=0, columnspan=2, sticky='ew', padx=10, pady=5)
        self.save_frame.columnconfigure(0, weight=1)

        # Inicializar el logger de datos, que creará sus propios widgets de selección de carpeta
        self.data_logger = DataLogger(self.save_frame, title="  Guardar datos de humedad", data_type='humidificador')

        # Inicialización de sensores y estado
        self.realizar_lectura_inicial()
        self.update_sensor_periodically()
        self.update_step_counter()  # Inicializar el contador de pasos

    def on_closing(self):
        print("Cerrando aplicación del humidificador...")
        
        # Cancelar timer de tiempo restante
        if hasattr(self, '_timer_id') and self._timer_id:
            try:
                self.parent.after_cancel(self._timer_id)
                self._timer_id = None
                print("Timer de tiempo restante cancelado.")
            except Exception as e:
                print(f"Error al cancelar timer: {e}")
        
        # Detener hilos de control si están activos
        if self.estado_control_automatico == 1 and self.control_thread is not None and self.control_thread.is_alive():
            self.stop_control_thread()
            print("Esperando que el hilo de control termine antes de salir...")
            if self.control_thread is not None:
                self.control_thread.join(timeout=1.0)
                if self.control_thread.is_alive():
                    print("Advertencia: El hilo de control del humidificador no terminó limpiamente al cerrar.")
        elif self.control_thread is not None and self.control_thread.is_alive():
            print(f"Intentando detener hilo del humidificador en estado inesperado ({self.estado_control_automatico}) al cerrar.")
            self.stop_control_thread()
            if self.control_thread is not None:
                self.control_thread.join(timeout=1.0)
                if self.control_thread.is_alive():
                    print("Advertencia: Hilo de control del humidificador no terminó limpiamente al cerrar en estado inesperado.")
        
        # Desactivar todos los pines explícitamente antes de limpiar
        try:
            print("Desactivando todos los pines GPIO del humidificador...")
            for pin in ALL_CONTROL_PINS:
                GPIO.output(pin, GPIO.LOW)
            print(f"Todos los pines del humidificador desactivados: {ALL_CONTROL_PINS}")
        except Exception as e:
            print(f"Error al desactivar pines GPIO del humidificador: {e}")
        
        # Limpiar GPIO antes de cerrar
        try:
            GPIO.cleanup()
            print("GPIO del humidificador limpiado correctamente.")
        except Exception as e:
            print(f"Error al limpiar GPIO del humidificador: {e}")
        
        if hasattr(self.parent, 'destroy'):
            self.parent.destroy()
        print("Aplicación del humidificador cerrada completamente.")

    def seleccionar_archivo_guardado(self):
        self.data_logger.select_folder()

    def guardado_automatico_humedad(self):
        # Solo proceder si el auto-guardado está activo, una carpeta de datos está seleccionada, y el control es automático
        if self.auto_save_active and self.data_logger.data_folder and self.estado_control_automatico == 1:
            # Asegurarse de que el archivo de log esté inicializado antes de intentar guardar
            if not self.data_logger.log_filename:
                headers = ['Fecha', 'Hora', 'Temperatura (°C)', 'Presión (hPa)', 'Humedad (%)', 'Concentración Agua (g/m³)', 'Flujo Encendido', 'Paso Rutina', 'Modo']
                if not self.data_logger.initialize_log_file(headers):
                    messagebox.showerror("Error de Guardado", "No se pudo inicializar el archivo de log. Asegúrate de tener permisos de escritura.")
                    self.auto_save_active = False # Detener auto-guardado si falla la inicialización
                    return

            self.guardar_dato_actual()
            # Reprogramar el siguiente guardado si sigue activo
            self.save_interval_id = self.parent.after(1000, self.guardado_automatico_humedad)
        else:
            # Si las condiciones para el auto-guardado no se cumplen, asegurarse de que esté realmente detenido
            self.auto_save_active = False
            if self.save_interval_id:
                self.parent.after_cancel(self.save_interval_id)
                self.save_interval_id = None
            print("[DEBUG] Guardado automático detenido (condiciones no cumplidas).")

    def stop_control_thread(self):
        print("Señal de detención del hilo de control del humidificador enviada.")
        self.stop_thread_event.set()

    def encender_flujo(self):
        print(f"Activando GPIO {PIN_FLOW_CONTROL} (Flujo)")
        GPIO.output(PIN_FLOW_CONTROL, GPIO.HIGH)
        self.flow_estado_logica = 1
        self.update_flow_status("ENCENDIDO", "green")
        print(f"GPIO {PIN_FLOW_CONTROL} configurado a HIGH.")

    def apagar_flujo(self):
        print(f"Desactivando GPIO {PIN_FLOW_CONTROL} (Flujo)")
        GPIO.output(PIN_FLOW_CONTROL, GPIO.LOW)
        self.flow_estado_logica = 0
        self.update_flow_status("APAGADO", "red")
        print(f"GPIO {PIN_FLOW_CONTROL} configurado a LOW.")

    def update_sensor_periodically(self):
        if hasattr(bme280, 'readBME280All'):
            try:
                self.latest_temperature, self.latest_pressure, self.latest_humidity = bme280.readBME280All()
            except Exception as e:
                print(f"Error al leer el sensor simulado periódicamente: {e}")
                self.latest_temperature, self.latest_pressure, self.latest_humidity = None, None, None
        else:
            self.latest_temperature, self.latest_pressure, self.latest_humidity = None, None, None

        if self.parent.winfo_exists():
            if self.latest_temperature is not None and self.latest_pressure is not None and self.latest_humidity is not None:
                self.update_sensor_labels(self.latest_temperature, self.latest_pressure, self.latest_humidity)
            else:
                self.update_sensor_labels("--", "--", "--")
            self.parent.after(10000, self.update_sensor_periodically)

    def encender_humidificador_pulsos(self):
        """Enciende el humidificador con 4 pulsos HIGH-LOW."""
        print(f"Ejecutando 4 pulsos para ENCENDER humidificador en GPIO {PIN_HUMIDIFIER}.")
        for _ in range(4):
            GPIO.output(PIN_HUMIDIFIER, GPIO.HIGH)
            time.sleep(0.3)
            GPIO.output(PIN_HUMIDIFIER, GPIO.LOW)
            time.sleep(0.3)
        GPIO.output(PIN_HUMIDIFIER, GPIO.LOW)
        self.humidificador_estado_logica = 1

    def apagar_humidificador_pulso(self):
        """Apaga el humidificador con 1 pulso HIGH-LOW."""
        print(f"Ejecutando 1 pulso para APAGAR humidificador en GPIO {PIN_HUMIDIFIER}.")
        GPIO.output(PIN_HUMIDIFIER, GPIO.HIGH)
        time.sleep(0.3)
        GPIO.output(PIN_HUMIDIFIER, GPIO.LOW)
        time.sleep(0.3)
        GPIO.output(PIN_HUMIDIFIER, GPIO.LOW)
        self.humidificador_estado_logica = 0

    def start_automatic_control(self):
        if len(self.rutina.pasos) == 0:
            messagebox.showwarning("Rutina Vacía", "Por favor, agrega al menos un paso a la rutina para iniciar el control automático.")
            return

        if self.estado_control_automatico == 1:
            print("Control automático ya está activo.")
            return

        if self.control_thread and self.control_thread.is_alive():
            print("Señalando al hilo de control existente para detenerse antes de iniciar el control automático.")
            self.stop_control_thread()
            if self.control_thread is not None and self.control_thread.is_alive():
                self.control_thread.join(timeout=0.5)
                if self.control_thread is not None and self.control_thread.is_alive():
                    print("Advertencia: El hilo de control anterior no terminó limpiamente.")
        
        self.stop_thread_event.clear()
        self.estado_control_automatico = 1
        self.paso_actual = 0 # Reiniciar la rutina
        self.rutina.reset() # Asegurarse que la instancia de Rutina también resetee su contador
        self.inicio_rampa_timestamp = time.time() # Iniciar el contador de tiempo para el primer paso
        self.update_humidifier_status("Control Automático INICIADO")
        self.button_start_auto.config(state=tk.DISABLED) # Deshabilitar para evitar múltiples inicios
        # Mantener el botón de pulso manual habilitado durante el control automático

        # Obtener el primer paso para mostrar el objetivo inicial
        primer_paso = self.rutina.get_paso_actual()
        self.tiempo_objetivo_min = primer_paso["min"]
        self.label_target_humidity_value.config(text=f"{primer_paso['hum']}% / {primer_paso['min']} min")
        self.update_time_remaining_label()
        self.update_step_counter()  # Actualizar contador al iniciar control automático
        print(f"Iniciando rutina, paso 1: Humedad {primer_paso['hum']}%, Tiempo {primer_paso['min']} min")

        # Encender el humidificador usando la función ya existente
        self.encender_humidificador_pulsos()
        self.humidificador_estado_logica = 1 # Asegurar el estado lógico después del encendido

        self.control_thread = threading.Thread(target=self.automatic_control_loop, daemon=True)
        self.control_thread.start()
        
        # Activar el guardado automático inmediatamente al iniciar el control automático
        self.auto_save_active = True
        self.guardado_automatico_humedad()

    def manual_pulse(self):
        if self.estado_control_automatico == 1:
            print("Deteniendo hilo automático para Pulso Manual.")
            self.stop_control_thread()
            if self.control_thread is not None and self.control_thread.is_alive():
                self.control_thread.join(timeout=0.5)
                if self.control_thread is not None and self.control_thread.is_alive():
                    print("Advertencia: El hilo automático no terminó limpiamente antes del pulso manual.")
        elif self.estado_control_automatico == 3:
            print(f"Cambiando de estado {self.estado_control_automatico} a Pulso Manual.")
        
        self.estado_control_automatico = 2
        self.humidificador_estado_logica = 0
        self.stop_thread_event.clear()
        
        # Ejecutar pulso manual directamente
        try:
            print(f"Ejecutando pulso HIGH-LOW (1 pulso) en GPIO {PIN_HUMIDIFIER} para pulso manual.")
            GPIO.output(PIN_HUMIDIFIER, GPIO.HIGH)
            time.sleep(0.3)
            GPIO.output(PIN_HUMIDIFIER, GPIO.LOW)
            time.sleep(0.3)
            GPIO.output(PIN_HUMIDIFIER, GPIO.LOW)
            print("Pulso manual ejecutado correctamente.")
            self.update_humidifier_status("Pulso Manual Ejecutado")
        except Exception as e:
            print(f"Error al ejecutar pulso manual en GPIO del humidificador: {e}")
            GPIO.output(PIN_HUMIDIFIER, GPIO.LOW)
            self.update_humidifier_status("ERROR PULSO MANUAL")
        
        self.button_start_auto.config(state=tk.NORMAL)
        self.button_manual_pulse.config(state=tk.NORMAL)
        self.button_emergency_stop.config(state=tk.NORMAL)





    def calcular_humedad_absoluta(self, temp, hum_relativa):
        """
        Calcula la humedad absoluta (concentración de agua) en g/m³
        usando temperatura (°C) y humedad relativa (%).
        """
        if temp is None or hum_relativa is None:
            return None
        
        try:
            # Constantes para la fórmula de Magnus-Tetens
            a = 17.27
            b = 237.7  # °C
            
            # Presión de saturación del vapor de agua (hPa)
            presion_saturacion = 6.112 * (10 ** ((a * temp) / (b + temp)))
            
            # Presión real del vapor de agua (hPa)
            presion_vapor = (hum_relativa / 100.0) * presion_saturacion
            
            # Humedad absoluta (g/m³)
            # Usando la ecuación de gas ideal: ρ_v = (p_v * M_w) / (R * T)
            # Donde: M_w = 18.01528 g/mol, R = 8.314 J/(mol·K)
            temp_kelvin = temp + 273.15
            humedad_absoluta = (presion_vapor * 100 * 18.01528) / (8.314 * temp_kelvin)
            
            return humedad_absoluta
        except Exception as e:
            print(f"Error al calcular humedad absoluta: {e}")
            return None

    def update_sensor_labels(self, temp, pres, hum):
        if self.parent.winfo_exists():
            self.label_temp_value.config(text=f"{temp:.2f} °C" if isinstance(temp, (int, float)) else "-- °C")
            self.label_pres_value.config(text=f"{pres:.2f} hPa" if isinstance(pres, (int, float)) else "-- hPa")
            self.label_hum_value.config(text=f"{hum:.2f}%" if isinstance(hum, (int, float)) else "-- %")
            
            # Calcular y mostrar concentración de agua (humedad absoluta)
            if isinstance(temp, (int, float)) and isinstance(hum, (int, float)):
                humedad_abs = self.calcular_humedad_absoluta(temp, hum)
                if humedad_abs is not None:
                    self.label_water_conc_value.config(text=f"{humedad_abs:.2f} g/m³")
                else:
                    self.label_water_conc_value.config(text="-- g/m³")
            else:
                self.label_water_conc_value.config(text="-- g/m³")

    def update_humidifier_status(self, message):
        if self.parent.winfo_exists():
            self.label_humidifier_status.config(text=f"Estado Humidificador: {message}")

    def update_flow_status(self, message, color):
        if self.parent.winfo_exists():
            self.label_flow_status.config(text=f"Estado Flujo: {message}", fg=color)

    def update_step_counter(self):
        """Actualiza el contador de pasos de la rutina"""
        if self.parent.winfo_exists():
            if len(self.rutina.pasos) == 0:
                self.status_var.set("Estado: Sin rutina definida")
            else:
                current_step = self.rutina.paso_actual + 1
                total_steps = len(self.rutina.pasos)
                if hasattr(self, 'estado_control_automatico') and self.estado_control_automatico == 1:
                    # Durante ejecución automática, mostrar paso actual y objetivo
                    paso = self.rutina.get_paso_actual()
                    if paso:
                        self.status_var.set(f"Estado: Control Automático Activo | Paso {current_step}/{total_steps}")
                    else:
                        self.status_var.set(f"Estado: Control Automático | Paso {current_step}/{total_steps}")
                else:
                    # Cuando no está ejecutándose, solo mostrar el total
                    self.status_var.set(f"Estado: Rutina con {total_steps} paso{'s' if total_steps != 1 else ''} definido{'s' if total_steps != 1 else ''}")

    def update_time_remaining_label(self):
        """Actualiza la etiqueta de tiempo restante con manejo robusto de errores para Raspberry Pi"""
        try:
            print(f"[DEBUG] Actualizando etiqueta de tiempo restante. Estado automático: {self.estado_control_automatico}, inicio_rampa_timestamp: {self.inicio_rampa_timestamp}")
            
            # Verificar que el widget padre y la etiqueta existan
            if not (hasattr(self, 'parent') and self.parent and hasattr(self.parent, 'winfo_exists')):
                print("[DEBUG] Widget padre no disponible, deteniendo timer")
                return
                
            if not self.parent.winfo_exists():
                print("[DEBUG] Widget padre destruido, deteniendo timer")
                return
                
            if not (hasattr(self, 'label_time_remaining') and self.label_time_remaining):
                print("[DEBUG] Etiqueta de tiempo no disponible, deteniendo timer")
                return
            
            # Verificar condiciones para actualizar el timer
            if self.estado_control_automatico == 1 and self.inicio_rampa_timestamp is not None:
                tiempo_objetivo_seg = self.tiempo_objetivo_min * 60
                tiempo_transcurrido = time.time() - self.inicio_rampa_timestamp
                tiempo_restante = max(0, int(tiempo_objetivo_seg - tiempo_transcurrido))
                minutos = tiempo_restante // 60
                segundos = tiempo_restante % 60
                
                try:
                    self.label_time_remaining.config(text=f"Tiempo restante: {minutos:02d}:{segundos:02d}")
                except tk.TclError as e:
                    print(f"[DEBUG] Error al actualizar etiqueta de tiempo: {e}")
                    return
                
                # Solo continuar si hay tiempo restante y el control sigue activo
                if tiempo_restante > 0 and self.estado_control_automatico == 1:
                    # Cancelar timer anterior si existe
                    if hasattr(self, '_timer_id') and self._timer_id:
                        try:
                            self.parent.after_cancel(self._timer_id)
                        except tk.TclError:
                            pass
                    
                    # Programar siguiente actualización
                    try:
                        self._timer_id = self.parent.after(1000, self.update_time_remaining_label)
                    except tk.TclError as e:
                        print(f"[DEBUG] Error al programar siguiente actualización: {e}")
                else:
                    try:
                        self.label_time_remaining.config(text="Tiempo restante: 00:00")
                    except tk.TclError:
                        pass
                    # Limpiar timer ID
                    if hasattr(self, '_timer_id'):
                        self._timer_id = None
            else:
                try:
                    self.label_time_remaining.config(text="Tiempo restante: --:--")
                except tk.TclError:
                    pass
                # Limpiar timer ID
                if hasattr(self, '_timer_id'):
                    self._timer_id = None
                    
        except Exception as e:
            print(f"[ERROR] Error inesperado en update_time_remaining_label: {e}")
            # Limpiar timer ID en caso de error
            if hasattr(self, '_timer_id'):
                self._timer_id = None

    def guardar_dato_actual(self):
        if not self.data_logger.data_folder:
            return
            
        now = datetime.datetime.now()
        fecha = now.strftime('%Y-%m-%d')
        hora = now.strftime('%H:%M:%S')
        temp = self.latest_temperature if self.latest_temperature is not None else ''
        pres = self.latest_pressure if self.latest_pressure is not None else ''
        hum = self.latest_humidity if self.latest_humidity is not None else ''
        flujo = self.flow_estado_logica if hasattr(self, 'flow_estado_logica') else ''
        paso_rutina = self.rutina.paso_actual + 1 if hasattr(self, 'rutina') and self.rutina and self.rutina.pasos else ''
        
        # Calcular concentración de agua (humedad absoluta)
        conc_agua = ''
        if self.latest_temperature is not None and self.latest_humidity is not None:
            humedad_abs = self.calcular_humedad_absoluta(self.latest_temperature, self.latest_humidity)
            if humedad_abs is not None:
                conc_agua = f"{humedad_abs:.2f}"
        
        # Determinar el modo de operación (simulación o real)
        modo_operacion = "Simulación" if isinstance(bme280, BME280Sim) else "Real"

        print(f"[DEBUG] Guardando datos - Paso Rutina: {paso_rutina}, Concentración Agua: {conc_agua} g/m³, Modo: {modo_operacion}")

        # Inicializar el archivo si es necesario
        if not self.data_logger.log_filename:
            headers = ['Fecha', 'Hora', 'Temperatura (°C)', 'Presión (hPa)', 'Humedad (%)', 'Concentración Agua (g/m³)', 'Flujo Encendido', 'Paso Rutina', 'Modo']
            if not self.data_logger.initialize_log_file(headers):
                return
                
        # Guardar los datos
        data_row = [fecha, hora, temp, pres, hum, conc_agua, flujo, paso_rutina, modo_operacion]
        self.data_logger.log_data(data_row)

    def realizar_lectura_inicial(self):
        print("Realizando lectura inicial del sensor...")
        try:
            self.latest_temperature, self.latest_pressure, self.latest_humidity = bme280.readBME280All()
            print("Lectura inicial exitosa.")
            
            if isinstance(bme280, BME280Sim):
                messagebox.showwarning(
                    "Sensor BME280 Simulado",
                    "No se encontró el sensor BME280 real. Los datos de humedad, temperatura y presión serán simulados."
                )

            self.update_sensor_labels(self.latest_temperature, self.latest_pressure, self.latest_humidity)
            self.update_humidifier_status("Listo. Datos iniciales cargados.")
            self.update_flow_status("Listo.", "black")
            print("GUI lista.")
        except Exception as e:
            print(f"Error al realizar la lectura inicial del sensor: {e}")
            self.latest_temperature, self.latest_pressure, self.latest_humidity = None, None, None
            self.update_sensor_labels("--", "--", "--")
            self.update_humidifier_status(f"Error Sensor Inicial: {e}")
            self.update_flow_status("Error Inicial.", "red")
            print("No se pudieron cargar los datos iniciales del sensor.")
            
            if isinstance(bme280, BME280Sim):
                messagebox.showwarning(
                    "Error y Simulación BME280",
                    f"Error inesperado durante la simulación del sensor BME280: {e}\n"
                    "Los datos de humedad, temperatura y presión seguirán simulándose."
                )
            else:
                messagebox.showerror(
                    "Error Sensor BME280 Real",
                    f"Error al realizar la lectura inicial del sensor BME280 real: {e}\n"
                    "Asegúrate de que el sensor esté correctamente conectado y los módulos instalados."
                )
        self.update_sensor_periodically()

    def agregar_paso_rutina(self):
        try:
            hum = float(self.nueva_hum_var.get())
            minutos = float(self.nuevo_min_var.get())
            if not (0.0 <= hum <= 100.0):
                self.update_humidifier_status("La humedad debe estar entre 0 y 100%.")
                return
            if not (0.1 <= minutos <= 180):
                self.update_humidifier_status("El tiempo debe estar entre 0.1 y 180 minutos.")
                return
            self.rutina.agregar_paso({"hum": hum, "min": minutos})
            self.rutina_tree.insert("", "end", values=(f"{hum:.2f}", f"{minutos:.2f}"))
            self.nueva_hum_var.set("")
            self.nuevo_min_var.set("")
            self.update_step_counter()  # Actualizar contador después de agregar paso
        except ValueError:
            self.update_humidifier_status("Valores inválidos para el paso.")

    def eliminar_paso_rutina(self):
        selected = self.rutina_tree.selection()
        indices = [self.rutina_tree.index(item) for item in selected]
        indices.sort(reverse=True)
        for idx in indices:
            self.rutina.eliminar_paso(idx)
        for item in selected:
            self.rutina_tree.delete(item)
        if self.rutina.paso_actual >= len(self.rutina.pasos):
            self.rutina.paso_actual = max(0, len(self.rutina.pasos) - 1)
        self.update_step_counter()  # Actualizar contador después de eliminar paso

    def automatic_control_loop(self):
        print("Hilo de control automático del humidificador iniciado.")
        while not self.stop_thread_event.is_set():
            if self.estado_control_automatico == 1:
                # Si hay rutina, usar el paso actual
                rutina_activa = len(self.rutina.pasos) > 0
                if rutina_activa:
                    paso = self.rutina.get_paso_actual()
                    if paso:
                        self.tiempo_objetivo_min = paso["min"]
                        self.label_target_humidity_value.config(text=f"{paso['hum']}% / {paso['min']} min")

                humedad_medida = self.latest_humidity
                tiempo_transcurrido = time.time() - self.inicio_rampa_timestamp if self.inicio_rampa_timestamp else 0
                tiempo_objetivo_seg = self.tiempo_objetivo_min * 60
                
                print(f"[DEBUG] Tiempo transcurrido: {tiempo_transcurrido:.2f}s, Tiempo objetivo: {tiempo_objetivo_seg:.2f}s")
                print(f"[DEBUG] Rutina activa: {rutina_activa}, Paso actual: {self.rutina.paso_actual + 1}/{len(self.rutina.pasos)}")
                
                if humedad_medida is None:
                    print("[DEBUG] Humedad medida es None, esperando más datos.")
                    time.sleep(2)
                    continue

                try:
                    target_humidity = paso["hum"]
                    lower_threshold = target_humidity - self.hysteresis_threshold
                    upper_threshold = target_humidity + self.hysteresis_threshold
                    print(f"[DEBUG] Humedad medida: {humedad_medida:.2f}%, Objetivo: {target_humidity:.2f}%, Umbrales: [{lower_threshold:.2f}%, {upper_threshold:.2f}%]")

                    if tiempo_transcurrido >= tiempo_objetivo_seg:
                        print(f"[DEBUG] CONDICION DE AVANCE CUMPLIDA. Tiempo objetivo ({tiempo_objetivo_seg:.2f}s) alcanzado o superado ({tiempo_transcurrido:.2f}s).")
                        # Avanzar al siguiente paso de la rutina si existe
                        if rutina_activa and self.rutina.avanzar():
                            paso = self.rutina.get_paso_actual()
                            self.tiempo_objetivo_min = paso["min"]
                            self.label_target_humidity_value.config(text=f"{paso['hum']}% / {paso['min']} min")
                            print(f"[DEBUG] AVANZANDO -> Paso {self.rutina.paso_actual + 1} de la rutina: Humedad {paso['hum']}%, Tiempo {self.tiempo_objetivo_min} min")
                            self.inicio_rampa_timestamp = time.time()
                            # Forzar una actualización inmediata del tiempo restante en la GUI
                            self.parent.after_idle(self.update_time_remaining_label)
                            # Actualizar contador de pasos cuando avanza la rutina
                            self.parent.after_idle(self.update_step_counter)
                        else:
                            print("[DEBUG] Rutina finalizada o sin más pasos para avanzar.")
                            print("Rutina finalizada o sin más pasos. Se apaga el humidificador.")
                            if self.humidificador_estado_logica == 1:
                                self.apagar_humidificador_pulso()
                            self.update_humidifier_status("Rutina completada. Apagado.")
                            self.estado_control_automatico = 0
                            self.stop_thread_event.set()
                            # Detener guardado automático cuando la rutina finaliza
                            self.auto_save_active = False
                            if self.save_interval_id:
                                self.parent.after_cancel(self.save_interval_id)
                                self.save_interval_id = None
                            # Re-habilitar los botones de control
                            self.button_start_auto.config(state=tk.NORMAL)
                            self.button_manual_pulse.config(state=tk.NORMAL)
                            # Actualizar contador cuando la rutina finaliza
                            self.parent.after_idle(self.update_step_counter)
                            break

                    # --- Lógica ON/OFF para mantener la humedad ---
                    if self.estado_control_automatico == 1:
                        if humedad_medida < lower_threshold:
                            if self.humidificador_estado_logica == 0:
                                print(f"Humedad ({humedad_medida:.2f}%) bajo el umbral ({lower_threshold:.2f}%). Encendiendo humidificador (4 pulsos).")
                                self.encender_humidificador_pulsos()
                                self.update_humidifier_status("Humidificador ENCENDIDO (humedad baja)")
                        elif humedad_medida > upper_threshold:
                            if self.humidificador_estado_logica == 1:
                                print(f"Humedad ({humedad_medida:.2f}%) sobre el umbral ({upper_threshold:.2f}%). Apagando humidificador (1 pulso).")
                                self.apagar_humidificador_pulso()
                                self.update_humidifier_status("Humidificador APAGADO (humedad alta)")
                        else:
                            self.update_humidifier_status("Humedad en rango objetivo.")

                except Exception as e:
                    print(f"Error en el bucle de control automático (lógica): {e}")
                    if not self.stop_thread_event.is_set():
                        time.sleep(2)
                        continue
                    else:
                        # Detener guardado automático si el hilo de control se detiene por un error
                        self.auto_save_active = False
                        if self.save_interval_id:
                            self.parent.after_cancel(self.save_interval_id)
                            self.save_interval_id = None
                        break
                if not self.stop_thread_event.is_set():
                    time.sleep(5)
            else:
                time.sleep(0.5)
        print("Hilo de control automático del humidificador finalizado limpiamente.")