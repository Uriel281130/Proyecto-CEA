import os

# Pines únicos
PIN_VENTILADOR = 17
PIN_CALENTAR = 23
PIN_ENFRIAR = 22
PIN_HUMIDIFIER = 25
PIN_FLOW_CONTROL = 27
PIN_APAGADO_TOTAL = 24

ALL_CONTROL_PINS = [PIN_HUMIDIFIER, PIN_VENTILADOR, PIN_CALENTAR, PIN_ENFRIAR, PIN_FLOW_CONTROL]

# Umbrales y parámetros
HISTERESIS = 0.25
RAPID_HEAT_THRESHOLD = 2.0
TIEMPO_OBJETIVO_MIN_DEFAULT = 10.0
TEMP_OBJETIVO_DEFAULT = 25.0
HUMEDAD_OBJETIVO_DEFAULT = 50.0

# Lógica normal: Los pines se activan con HIGH (1) y se desactivan con LOW (0)
ACTIVE_STATE = 1    # HIGH - Para activar el dispositivo
INACTIVE_STATE = 0  # LOW - Para desactivar el dispositivo

# Configuración de datos
DEFAULT_DATA_FOLDER = os.path.join(os.path.expanduser("~"), "Datos_Camara")
CONFIG_FILE = "config_camara.json" 