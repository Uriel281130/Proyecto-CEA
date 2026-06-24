import tkinter as tk
from tkinter import ttk
import humidificador_flujo_modificado
from peltier_control import PeltierControlApp
import os
import datetime
import csv
from tkinter import filedialog
from data_logger import DataLogger
from hardware import get_gpio, initialize_gpio
from config import ALL_CONTROL_PINS, PIN_FLOW_CONTROL, PIN_APAGADO_TOTAL

def add_scrollable_frame(parent):
    # Crear canvas y barras de scroll
    canvas = tk.Canvas(parent, borderwidth=0)
    v_scroll = tk.Scrollbar(parent, orient="vertical", command=canvas.yview)
    h_scroll = tk.Scrollbar(parent, orient="horizontal", command=canvas.xview)
    scrollable_frame = ttk.Frame(canvas)

    scrollable_frame_id = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")

    def _on_frame_configure(event):
        # Actualizar la región de scroll
        canvas.configure(scrollregion=canvas.bbox("all"))
    scrollable_frame.bind("<Configure>", _on_frame_configure)

    def _on_canvas_configure(event):
        # Ajustar el ancho del frame al canvas
        canvas.itemconfig(scrollable_frame_id, width=canvas.winfo_width())
    canvas.bind("<Configure>", _on_canvas_configure)

    canvas.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

    canvas.grid(row=0, column=0, sticky="nsew")
    v_scroll.grid(row=0, column=1, sticky="ns")
    h_scroll.grid(row=1, column=0, sticky="ew")
    parent.grid_rowconfigure(0, weight=1)
    parent.grid_columnconfigure(0, weight=1)

    return scrollable_frame

def main():
    # Inicializar el sistema GPIO al inicio
    print("Inicializando sistema de control...")
    initialize_gpio()
    
    root = tk.Tk()
    root.title("Control de Camara de Experimentacion Ambiental (CEA)")
    root.geometry("1024x600")  # Resolución optimizada para Raspberry Pi
    root.grid_rowconfigure(0, weight=1)
    root.grid_columnconfigure(0, weight=1)

    # Crear el widget Notebook (pestañas)
    notebook = ttk.Notebook(root)
    notebook.grid(row=0, column=0, sticky='nsew')

    # Crear frame para cada pestaña
    frame_humidificador = ttk.Frame(notebook)
    frame_peltier = ttk.Frame(notebook)
    frame_monitor = ttk.Frame(notebook)

    # Agregar los frames al notebook
    notebook.add(frame_humidificador, text='Humidificador y Flujo')
    notebook.add(frame_peltier, text='Control Peltier')
    notebook.add(frame_monitor, text='Monitor de Datos (ESP32)')

    # --- Scroll en pestañas ---
    scrollable_humidificador = add_scrollable_frame(frame_humidificador)
    scrollable_peltier = add_scrollable_frame(frame_peltier)
    scrollable_monitor = add_scrollable_frame(frame_monitor)

    # Instanciar y construir las interfaces en sus pestañas respectivas
    humidificador_app = humidificador_flujo_modificado.HumidificadorFlujoApp(scrollable_humidificador)
    peltier_app = PeltierControlApp(scrollable_peltier)
    
    # --- Configuración Monitor de Datos ---
    # Buffer para optimizar actualizaciones
    text_buffer = []
    last_update_time = 0
    
    def update_monitor(text):
        nonlocal text_buffer, last_update_time
        import time
        current_time = time.time()
        
        # Agregar al buffer
        text_buffer.append(text)
        
        # Limitar tamaño del buffer para evitar consumo excesivo de memoria
        if len(text_buffer) > 50:
            text_buffer = text_buffer[-50:]
        
        # Actualizar UI solo cada 100ms o si hay más de 10 líneas en buffer
        if current_time - last_update_time > 0.1 or len(text_buffer) >= 10:
            def _append_text():
                try:
                    # Insertar todas las líneas del buffer de una vez
                    if text_buffer:
                        monitor_text.insert(tk.END, "\n".join(text_buffer) + "\n")
                        monitor_text.see(tk.END)
                        text_buffer.clear()
                    
                    # Limitar líneas para evitar consumo excesivo de memoria
                    line_count = int(monitor_text.index('end-1c').split('.')[0])
                    if line_count > 500:  # Reducido de 1000 a 500
                        monitor_text.delete('1.0', f'{line_count - 400}.0')
                except Exception as e:
                    print(f"Error actualizando monitor: {e}")
            
            # Ejecutar en el hilo principal de Tkinter
            root.after(0, _append_text)
            last_update_time = current_time

    # Crear un PanedWindow para permitir redimensionamiento dinámico
    main_paned_window = ttk.PanedWindow(scrollable_monitor, orient=tk.HORIZONTAL)
    main_paned_window.grid(row=2, column=0, columnspan=2, sticky='nsew', pady=2)

    # Frame izquierdo para Registro ESP32
    left_frame = ttk.Frame(main_paned_window)
    main_paned_window.add(left_frame, weight=1)

    # Frame derecho para Consola Serial
    right_frame = ttk.Frame(main_paned_window)
    main_paned_window.add(right_frame, weight=1)

    # Data Logger para ESP32 (Frame izquierdo) - ajustado para 720p
    esp32_logger = DataLogger(left_frame, title="Registro ESP32", data_type='esp32', auto_grid=False)
    esp32_logger.data_frame.grid(row=0, column=0, sticky='nsew', padx=2, pady=2)
    left_frame.grid_rowconfigure(0, weight=1)
    left_frame.grid_columnconfigure(0, weight=1)
    
    # Ajustar espaciado interno del DataLogger para 720p
    for widget in esp32_logger.data_frame.winfo_children():
        if isinstance(widget, (ttk.Button, ttk.Label, ttk.Entry, ttk.Combobox)):
            widget.grid_configure(padx=2, pady=1)
    
    # Configurar callback para mostrar datos en tiempo real
    if hasattr(esp32_logger, 'serial_handler'):
        esp32_logger.serial_handler.callback = update_monitor

    # Área de texto para el monitor (Frame derecho) - ajustado para 720p
    monitor_frame = ttk.LabelFrame(right_frame, text="Consola Serial", padding="5")
    monitor_frame.grid(row=0, column=0, sticky='nsew', padx=2, pady=2)
    right_frame.grid_rowconfigure(0, weight=1)
    right_frame.grid_columnconfigure(0, weight=1)

    monitor_text = tk.Text(monitor_frame, height=15, font=("Consolas", 8), bg="black", fg="lime")
    monitor_text.grid(row=0, column=0, sticky='nsew')
    
    monitor_scroll = ttk.Scrollbar(monitor_frame, orient="vertical", command=monitor_text.yview)
    monitor_scroll.grid(row=0, column=1, sticky='ns')
    monitor_text.configure(yscrollcommand=monitor_scroll.set)
    
    monitor_frame.grid_columnconfigure(0, weight=1)
    monitor_frame.grid_rowconfigure(0, weight=1)

    # Asegurarse de que el PanedWindow ocupe todo el espacio disponible
    scrollable_monitor.grid_columnconfigure(0, weight=1)
    scrollable_monitor.grid_rowconfigure(2, weight=1)

    # Configurar el cierre seguro
    def on_closing():
        print("Iniciando secuencia de cierre del sistema...")
        
        # Desconectar serial si está activo
        if hasattr(esp32_logger, 'serial_handler'):
            esp32_logger.serial_handler.disconnect()

        # Primero, desactivar todos los pines explícitamente
        try:
            GPIO = get_gpio()
            print("Desactivando todos los pines GPIO antes del cierre...")
            for pin in ALL_CONTROL_PINS:
                GPIO.output(pin, GPIO.LOW)
            print(f"Todos los pines desactivados: {ALL_CONTROL_PINS}")
        except Exception as e:
            print(f"Error al desactivar pines GPIO: {e}")

        if hasattr(humidificador_app, 'on_closing') and callable(humidificador_app.on_closing):
            try:
                humidificador_app.on_closing()
            except Exception as ex:
                print(f"Error al cerrar Humidificador: {ex}")

        if hasattr(peltier_app, 'on_closing') and callable(peltier_app.on_closing):
            try:
                peltier_app.on_closing()
            except Exception as ex:
                print(f"Error al cerrar Peltier: {ex}")

        # Limpiar GPIO globalmente como respaldo final
        try:
            GPIO = get_gpio()
            GPIO.cleanup()
            print("GPIO limpiado globalmente.")
        except Exception as e:
            print(f"Error al limpiar GPIO globalmente: {e}")

        print("Sistema cerrado completamente.")
        root.destroy()

    # --- Configuración Botón de Emergencia (Hardware) ---
    def emergencia_callback(channel):
        print(f"\n[URGENTE] ¡¡BOTÓN DE APAGADO TOTAL PRESIONADO (Pin {channel})!!")
        try:
            # Apagar todo a nivel hardware internamente
            GPIO = get_gpio()
            for pin in ALL_CONTROL_PINS:
                GPIO.output(pin, GPIO.LOW)
            # Encender el relay general en el pin 24 (Estado apagado total / Bloqueo)
            GPIO.output(PIN_APAGADO_TOTAL, GPIO.HIGH)
            print("Todos los relés apagados forzosamente, pin 24 bloqueando por hardware (HIGH).")

            # Detener lógica software en el hilo principal para evitar cuelgues
            def detener_logica_gui():
                # Detener Peltier
                if hasattr(peltier_app, 'stop_peltier') and peltier_app.running:
                    peltier_app.stop_peltier(emergency=True)
                
                # Detener Humidificador
                if hasattr(humidificador_app, 'estado_control_automatico') and humidificador_app.estado_control_automatico == 1:
                    humidificador_app.stop_control_thread()
                    if humidificador_app.humidificador_estado_logica == 1:
                        humidificador_app.apagar_humidificador_pulso()
                    if humidificador_app.flow_estado_logica == 1:
                        humidificador_app.apagar_flujo()
                    humidificador_app.update_humidifier_status("PARADA DE EMERGENCIA")
                    humidificador_app.estado_control_automatico = 0

            root.after(0, detener_logica_gui)
        except Exception as e:
            print(f"Error en callback de apagado total: {e}")

    try:
        GPIO = get_gpio()
        GPIO.setup(PIN_APAGADO_TOTAL, GPIO.OUT, initial=GPIO.HIGH)
        print(f"Pin de apagado total configurado como SALIDA y ENCENDIDO en GPIO {PIN_APAGADO_TOTAL}")
    except Exception as e:
        print(f"No se pudo configurar el botón de apagado total en GPIO {PIN_APAGADO_TOTAL}: {e}")

    # --- Botones de Emergencia en Pantalla ---
    btn_emergencia_hum = tk.Button(scrollable_humidificador, text="APAGADO TOTAL (Emergencia)", bg="#FF0000", fg="white", font=('Arial', 14, 'bold'), command=lambda: emergencia_callback("GUI Humidificador"))
    btn_emergencia_hum.grid(row=1, column=0, pady=20, padx=20, sticky="ew")

    btn_emergencia_pel = tk.Button(scrollable_peltier, text="APAGADO TOTAL (Emergencia)", bg="#FF0000", fg="white", font=('Arial', 14, 'bold'), command=lambda: emergencia_callback("GUI Peltier"))
    btn_emergencia_pel.grid(row=1, column=0, pady=20, padx=20, sticky="ew")

    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()


if __name__ == "__main__":
    main()
