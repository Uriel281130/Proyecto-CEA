import tkinter as tk
from tkinter import ttk
import platform

# Intentar importar RPi.GPIO directamente
try:
    import RPi.GPIO as GPIO
    RASPBERRY_PI = True
except (ImportError, RuntimeError):
    # Crear un mock del módulo RPi.GPIO para desarrollo en Windows/otros sistemas si falla la importación
    class MockGPIO:
        BCM = "BCM"
        OUT = "OUT"
        HIGH = 1
        LOW = 0
        
        @staticmethod
        def setwarnings(state):
            print(f"[MOCK] GPIO.setwarnings({state})")
        
        @staticmethod
        def setmode(mode):
            print(f"[MOCK] GPIO.setmode({mode})")
        
        @staticmethod
        def setup(pin, mode):
            print(f"[MOCK] GPIO.setup(pin={pin}, mode={mode})")
        
        @staticmethod
        def output(pin, state):
            state_str = "HIGH" if state else "LOW"
            print(f"[MOCK] GPIO.output(pin={pin}, state={state_str})")
        
        @staticmethod
        def cleanup():
            print("[MOCK] GPIO.cleanup()")
    
    GPIO = MockGPIO()
    RASPBERRY_PI = False

from config import (
    PIN_HUMIDIFIER,
    PIN_VENTILADOR,
    PIN_CALENTAR,
    PIN_ENFRIAR,
    PIN_FLOW_CONTROL,
    PIN_APAGADO_TOTAL
)
ALL_CONTROL_PINS = [
    ("Humidificador", PIN_HUMIDIFIER),
    ("Ventilador", PIN_VENTILADOR),
    ("Calentar", PIN_CALENTAR),
    ("Enfriar", PIN_ENFRIAR),
    ("Control de Flujo", PIN_FLOW_CONTROL),
    ("Apagado Total (Relé Principal)", PIN_APAGADO_TOTAL)
]

class ControlPinesApp:
    def __init__(self, root):
        self.root = root
        title = "Control Individual de Pines GPIO"
        if not RASPBERRY_PI:
            title += " - MODO SIMULACIÓN"
        self.root.title(title)
        self.pin_vars = {}
        self.pin_labels = {}

        self.frame = ttk.Frame(root, padding=20)
        self.frame.pack(fill='both', expand=True)

        # Mostrar modo de operación
        if not RASPBERRY_PI:
            mode_label = ttk.Label(self.frame, text="MODO SIMULACION - Los comandos GPIO se mostraran en consola", 
                                 font=("Arial", 10), foreground="orange")
            mode_label.pack(pady=5)

        self.status_label = ttk.Label(self.frame, text="Estado de pines:", font=("Arial", 14))
        self.status_label.pack(pady=10)

        # Frame para interruptores y estados
        self.switch_frame = ttk.Frame(self.frame)
        self.switch_frame.pack(side='left', padx=10, anchor='n')
        self.status_frame = ttk.Frame(self.frame)
        self.status_frame.pack(side='left', padx=20, anchor='n')

        # Crear interruptores y etiquetas de estado para cada pin
        for i, (nombre, pin) in enumerate(ALL_CONTROL_PINS):
            var = tk.BooleanVar()
            cb = ttk.Checkbutton(
                self.switch_frame,
                text=f"{nombre} (GPIO {pin})",
                variable=var,
                command=lambda p=pin, v=var, n=nombre: self.toggle_pin(p, v, n)
            )
            cb.pack(anchor='w', pady=3)
            self.pin_vars[pin] = var
            # Etiqueta de estado
            lbl = ttk.Label(self.status_frame, text=f"{nombre}: APAGADO", width=22)
            lbl.pack(anchor='w', pady=3)
            self.pin_labels[pin] = lbl

        # Botón para apagar todos los pines
        self.apagar_todos_btn = ttk.Button(self.frame, text="Apagar todos los pines", command=self.apagar_todos)
        self.apagar_todos_btn.pack(pady=5, anchor='center')

        # Botón para encender todos los pines
        self.encender_todos_btn = ttk.Button(self.frame, text="Encender todos los pines", command=self.encender_todos)
        self.encender_todos_btn.pack(pady=5, anchor='center')

        # Configura el protocolo para llamar a on_closing cuando se cierra la ventana
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # Inicializar pines en LOW (apagados) al iniciar la aplicación
        self.init_pins()

    def init_pins(self):
        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)
        for nombre, pin in ALL_CONTROL_PINS:
            GPIO.setup(pin, GPIO.OUT)
            GPIO.output(pin, GPIO.LOW)
            self.pin_vars[pin].set(False)
            self.pin_labels[pin].config(text=f"{nombre}: APAGADO")

    def toggle_pin(self, pin, var, nombre):
        estado = var.get()
        GPIO.output(pin, GPIO.HIGH if estado else GPIO.LOW)
        estado_str = "ENCENDIDO" if estado else "APAGADO"
        self.pin_labels[pin].config(text=f"{nombre}: {estado_str}")
        self.status_label.config(text=f"{nombre} (GPIO {pin}): {estado_str}")

    def apagar_todos(self):
        for nombre, pin in ALL_CONTROL_PINS:
            GPIO.output(pin, GPIO.LOW)
            self.pin_vars[pin].set(False)
            self.pin_labels[pin].config(text=f"{nombre}: APAGADO")
        self.status_label.config(text="Todos los pines: APAGADOS")

    def encender_todos(self):
        for nombre, pin in ALL_CONTROL_PINS:
            GPIO.output(pin, GPIO.HIGH)
            self.pin_vars[pin].set(True)
            self.pin_labels[pin].config(text=f"{nombre}: ENCENDIDO")
        self.status_label.config(text="Todos los pines: ENCENDIDOS")

    def on_closing(self):
        # Apagar todos los pines antes de cerrar la aplicación
        for _, pin in ALL_CONTROL_PINS:
            GPIO.output(pin, GPIO.LOW)
        GPIO.cleanup()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = ControlPinesApp(root)
    root.mainloop()