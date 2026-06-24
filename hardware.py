import importlib
import sys
import os
import platform
import glob
import time


class GPIOBase:
    BCM = None
    OUT = None
    IN = None
    HIGH = None
    LOW = None
    PUD_UP = None
    PUD_DOWN = None
    FALLING = None
    RISING = None
    BOTH = None
    def setwarnings(self, flag): pass
    def setmode(self, mode): pass
    def setup(self, pins, mode, initial=None, pull_up_down=None): pass
    def output(self, pin, state): pass
    def cleanup(self): pass
    def input(self, pin): return self.LOW
    def add_event_detect(self, pin, edge, callback=None, bouncetime=None): pass


class GPIOSim(GPIOBase):
    BCM = 'BCM'
    OUT = 'OUT'
    IN = 'IN'
    HIGH = 1
    LOW = 0
    PUD_UP = 'PUD_UP'
    PUD_DOWN = 'PUD_DOWN'
    FALLING = 'FALLING'
    RISING = 'RISING'
    BOTH = 'BOTH'
    def setwarnings(self, flag): print(f"[Simulación] GPIO.setwarnings({flag})")
    def setmode(self, mode): print(f"[Simulación] GPIO.setmode({mode})")
    def setup(self, pins, mode, initial=None, pull_up_down=None):
        pins = pins if isinstance(pins, list) else [pins]
        for pin in pins:
            print(f"[Simulación] GPIO.setup(pin={pin}, mode={mode}, initial={initial}, pull_up_down={pull_up_down})")
    def output(self, pin, state): print(f"[Simulación] GPIO.output(pin={pin}, state={state})")
    def cleanup(self): print("[Simulación] GPIO.cleanup()")
    def input(self, pin): return self.LOW
    def add_event_detect(self, pin, edge, callback=None, bouncetime=None):
        print(f"[Simulación] GPIO.add_event_detect(pin={pin}, edge={edge}, bouncetime={bouncetime})")


class GPIOWrapper:
    def __init__(self, raw):
        self._raw = raw
        self._states = {}

    def __getattr__(self, name):
        return getattr(self._raw, name)

    def output(self, pin, state):
        self._raw.output(pin, state)
        self._states[pin] = state

        try:
            from config import PIN_APAGADO_TOTAL, PIN_HUMIDIFIER, PIN_VENTILADOR, PIN_CALENTAR, PIN_ENFRIAR, PIN_FLOW_CONTROL

            if pin == PIN_APAGADO_TOTAL:
                return

            if state == self._raw.HIGH:
                self._raw.output(PIN_APAGADO_TOTAL, self._raw.LOW)
            elif state == self._raw.LOW:
                control_pins = [PIN_HUMIDIFIER, PIN_VENTILADOR, PIN_CALENTAR, PIN_ENFRIAR, PIN_FLOW_CONTROL]
                all_off = all(self._states.get(p, self._raw.LOW) == self._raw.LOW for p in control_pins)
                if all_off:
                    self._raw.output(PIN_APAGADO_TOTAL, self._raw.HIGH)
        except Exception as e:
            print(f"Error en lógica de apagado total (pin {pin}): {e}")


_gpio_instance = None


def get_mode():
    mode = os.environ.get("CAMARA_MODE", "auto").strip().lower()
    if mode in {"pc", "pi", "auto"}:
        return mode
    return "auto"


def _is_raspberry_pi():
    if sys.platform != "linux":
        return False
    try:
        machine = platform.machine().lower()
        if machine.startswith("arm") or machine.startswith("aarch"):
            return True
    except Exception as e:
        print(f"Error detectando plataforma: {e}")
        return False
    return False


def get_gpio():
    global _gpio_instance
    if _gpio_instance is not None:
        return _gpio_instance

    mode = get_mode()

    if mode == "pc" or (mode == "pi" and sys.platform != "linux") or (mode == "auto" and not _is_raspberry_pi()):
        base_gpio = GPIOSim()
    else:
        try:
            import RPi.GPIO
            base_gpio = RPi.GPIO
        except ImportError:
            base_gpio = GPIOSim()

    _gpio_instance = GPIOWrapper(base_gpio)
    return _gpio_instance


def initialize_gpio():
    gpio = get_gpio()
    gpio.cleanup()
    gpio._states.clear()
    gpio.setwarnings(False)
    gpio.setmode(gpio.BCM)
    from config import ALL_CONTROL_PINS, PIN_APAGADO_TOTAL
    for pin in ALL_CONTROL_PINS:
        gpio.setup(pin, gpio.OUT, initial=gpio.LOW)
        gpio._states[pin] = gpio.LOW
    gpio.setup(PIN_APAGADO_TOTAL, gpio.OUT, initial=gpio.HIGH)
    gpio._states[PIN_APAGADO_TOTAL] = gpio.HIGH
    print("GPIO inicializado: todos los pines desactivados")


class BME280Sim:
    def readBME280All(self):
        sim_temp = 25.5
        sim_pres = 1015.2
        sim_hum = 48.0 + __import__('random').uniform(-0.5, 0.5)
        return sim_temp, sim_pres, sim_hum


def get_bme280():
    mode = get_mode()
    if mode == "pc":
        return BME280Sim()
    try:
        import bme280
        return bme280
    except ImportError:
        return BME280Sim()


def find_ds18b20_sensors():
    base_dir = '/sys/bus/w1/devices/'
    try:
        sensor_folders = glob.glob(base_dir + '28*')
        if len(sensor_folders) < 2:
            if len(sensor_folders) == 1:
                return sensor_folders[0], None
            else:
                return None, None
        return sensor_folders[0], sensor_folders[1]
    except Exception as e:
        print(f"Error buscando sensores DS18B20: {e}")
        return None, None


def read_ds18b20_temp(sensor_folder):
    if not sensor_folder:
        return round(__import__('random').uniform(20, 30), 2)
    try:
        device_file = os.path.join(sensor_folder, 'w1_slave')
        with open(device_file, 'r') as f:
            lines = f.readlines()
        if lines[0].strip().endswith('YES'):
            equals_pos = lines[1].find('t=')
            if equals_pos != -1:
                temp_string = lines[1][equals_pos+2:]
                temp_c = float(temp_string) / 1000.0
                if -55 < temp_c < 125:
                    return temp_c
        return None
    except Exception as e:
        print(f"Error leyendo sensor DS18B20 ({sensor_folder}): {e}")
        return None
