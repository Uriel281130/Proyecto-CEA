#!/usr/bin/env python3
"""
Módulo para manejar la configuración persistente del sistema
"""

import json
import os
from config import DEFAULT_DATA_FOLDER, CONFIG_FILE

class ConfigManager:
    def __init__(self):
        self.config_file = CONFIG_FILE
        self.default_config = {
            "data_folder": DEFAULT_DATA_FOLDER,  # Carpeta compartida (legacy)
            "data_folder_humidificador": os.path.join(DEFAULT_DATA_FOLDER, "Humidificador"),
            "data_folder_peltier": os.path.join(DEFAULT_DATA_FOLDER, "Peltier"),
            "data_folder_esp32": os.path.join(DEFAULT_DATA_FOLDER, "ESP32"),
            "last_serial_port": "",
            "serial_baudrate": 115200,
            "unified_excel_enabled": True,
            "last_session_date": None
        }
        self.config = self.load_config()
    
    def load_config(self):
        """Carga la configuración desde el archivo JSON"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    loaded_config = json.load(f)
                    # Asegurar que todas las claves por defecto estén presentes
                    config = self.default_config.copy()
                    config.update(loaded_config)
                    print(f"Configuración cargada desde: {self.config_file}")
                    return config
            else:
                print(f"Archivo de configuración no encontrado. Usando configuración por defecto.")
                return self.default_config.copy()
        except Exception as e:
            print(f"Error al cargar configuración: {e}. Usando configuración por defecto.")
            return self.default_config.copy()
    
    def save_config(self):
        """Guarda la configuración actual en el archivo JSON"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)
            print(f"Configuración guardada en: {self.config_file}")
            return True
        except Exception as e:
            print(f"Error al guardar configuración: {e}")
            return False
    
    def get_data_folder(self, data_type=None):
        """Obtiene la carpeta de datos configurada
        
        Args:
            data_type: 'humidificador', 'peltier', o None para carpeta compartida (legacy)
        """
        if data_type == 'humidificador':
            return self.config.get("data_folder_humidificador", os.path.join(DEFAULT_DATA_FOLDER, "Humidificador"))
        elif data_type == 'peltier':
            return self.config.get("data_folder_peltier", os.path.join(DEFAULT_DATA_FOLDER, "Peltier"))
        elif data_type == 'esp32':
            return self.config.get("data_folder_esp32", os.path.join(DEFAULT_DATA_FOLDER, "ESP32"))
        else:
            # Carpeta compartida (legacy)
            return self.config.get("data_folder", DEFAULT_DATA_FOLDER)
    
    def set_data_folder(self, folder_path, data_type=None):
        """Establece la carpeta de datos y la guarda
        
        Args:
            folder_path: Ruta de la carpeta
            data_type: 'humidificador', 'peltier', o None para carpeta compartida (legacy)
        """
        if folder_path and os.path.isdir(folder_path):
            if data_type == 'humidificador':
                self.config["data_folder_humidificador"] = folder_path
                print(f"Carpeta de Humidificador actualizada: {folder_path}")
            elif data_type == 'peltier':
                self.config["data_folder_peltier"] = folder_path
                print(f"Carpeta de Peltier actualizada: {folder_path}")
            elif data_type == 'esp32':
                self.config["data_folder_esp32"] = folder_path
                print(f"Carpeta de ESP32 actualizada: {folder_path}")
            else:
                # Carpeta compartida (legacy)
                self.config["data_folder"] = folder_path
                print(f"Carpeta de datos actualizada: {folder_path}")
            self.save_config()
            return True
        else:
            print(f"Carpeta inválida: {folder_path}")
            return False
    
    def get_unified_excel_enabled(self):
        """Obtiene si Excel unificado está habilitado"""
        return self.config.get("unified_excel_enabled", True)
    
    def set_unified_excel_enabled(self, enabled):
        """Establece si Excel unificado está habilitado"""
        self.config["unified_excel_enabled"] = bool(enabled)
        self.save_config()
        print(f"Excel unificado {'habilitado' if enabled else 'deshabilitado'}")
    
    def get_last_session_date(self):
        """Obtiene la fecha de la última sesión"""
        return self.config.get("last_session_date")
    
    def set_last_session_date(self, date_str):
        """Establece la fecha de la última sesión"""
        self.config["last_session_date"] = date_str
        self.save_config()

    def get_last_serial_port(self):
        """Obtiene el último puerto serial utilizado"""
        return self.config.get("last_serial_port", "")

    def set_last_serial_port(self, port):
        """Establece el último puerto serial y lo guarda"""
        self.config["last_serial_port"] = port
        self.save_config()

    def get_serial_baudrate(self):
        """Obtiene la velocidad del puerto serial"""
        return self.config.get("serial_baudrate", 115200)

    def set_serial_baudrate(self, baudrate):
        """Establece la velocidad del puerto serial y la guarda"""
        try:
            self.config["serial_baudrate"] = int(baudrate)
            self.save_config()
        except ValueError:
            print(f"Baudrate inválido: {baudrate}")
    
    def reset_to_defaults(self):
        """Resetea la configuración a los valores por defecto"""
        self.config = self.default_config.copy()
        self.save_config()
        print("Configuración reseteada a valores por defecto")
    
    def show_current_config(self):
        """Muestra la configuración actual"""
        print("\n--- Configuración Actual ---")
        print("=" * 40)
        for key, value in self.config.items():
            if key == "data_folder":
                print(f"  Carpeta compartida (legacy): {value}")
            elif key == "data_folder_humidificador":
                print(f"  Carpeta Humidificador: {value}")
            elif key == "data_folder_peltier":
                print(f"  Carpeta Peltier: {value}")
            elif key == "data_folder_esp32":
                print(f"  Carpeta ESP32: {value}")
            elif key == "last_serial_port":
                print(f"  Ultimo Puerto: {value or 'Ninguno'}")
            elif key == "serial_baudrate":
                print(f"  Velocidad Serial: {value}")
            elif key == "unified_excel_enabled":
                print(f"  Excel unificado: {'Habilitado' if value else 'Deshabilitado'}")
            elif key == "last_session_date":
                print(f"  Ultima sesion: {value or 'Nunca'}")
        print("=" * 40)

# Instancia global del gestor de configuración
config_manager = ConfigManager()

if __name__ == "__main__":
    # Mostrar configuración actual
    config_manager.show_current_config()
    
    # Ejemplo de uso
    print(f"\nCarpeta de datos actual: {config_manager.get_data_folder()}")
    print(f"Excel unificado: {config_manager.get_unified_excel_enabled()}")
