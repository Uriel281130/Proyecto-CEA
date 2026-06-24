# Sistema de Control de Cámara de Experimentación Ambiental

## Descripción General

Este proyecto es un sistema de control para una cámara ambiental, diseñado para regular y monitorear con precisión la temperatura y la humedad. Utiliza una celda Peltier para el control de temperatura y un sistema de humidificación para el control de la humedad. La aplicación cuenta con una interfaz gráfica de usuario (GUI) construida con Tkinter, que permite una fácil configuración y seguimiento de las rutinas experimentales.

## Características Principales

- **Control Dual**: Manejo independiente de la temperatura (Peltier) y la humedad (humidificador y flujo).
- **Registro de Datos**: Almacenamiento automático de datos de sensores en archivos CSV, organizados por fecha.
- **Interfaz Gráfica Intuitiva**: GUI con pestañas para cada sistema, facilitando la configuración y el monitoreo.
- **Rutinas Programables**: Creación de secuencias de pasos con duraciones y valores objetivo específicos.
- **Adaptabilidad**: La interfaz se ajusta dinámicamente al tamaño de la ventana para una mejor experiencia de usuario.
- **Persistencia de Configuración**: El sistema recuerda la carpeta de datos y otras configuraciones entre sesiones.
- **Unificación de Datos**: Capacidad opcional para consolidar los archivos CSV de un día en un único archivo Excel con múltiples hojas.

---

## Guía de Uso

### 1. Interfaz Gráfica

La interfaz principal está organizada en dos pestañas:

- **Pestaña de Control Peltier**: Permite monitorear los sensores de temperatura DS18B20, controlar el sistema Peltier y ejecutar rutinas de temperatura.
- **Pestaña de Humidificador y Flujo**: Permite monitorear el sensor BME280 (humedad, temperatura, presión), controlar el humidificador, el flujo de aire y ejecutar rutinas de humedad.

Ambas pestañas están diseñadas con un layout de dos columnas para aprovechar mejor el espacio y mostrar la información de forma organizada.

### 2. Funcionamiento de los Botones

El panel de gestión de datos incluye varios botones para facilitar la administración:

- **Seleccionar Carpeta**: Abre un diálogo para elegir dónde se guardarán los archivos de datos.
- **Mostrar Estructura**: Muestra una ventana con un resumen de las carpetas y archivos generados, organizados por día.
- **Resetear Carpeta**: Restaura la carpeta de guardado a la ubicación por defecto (`~/Datos_Camara/`).
- **📋 Configuración**: Presenta una vista detallada del estado actual del sistema, incluyendo rutas, permisos y dependencias.

---

## Gestión de Datos

### 1. Estructura de Carpetas

El sistema organiza automáticamente todos los datos en carpetas separadas por día para facilitar su gestión.

```
📁 Carpeta_Principal/
├── 📁 2025-01-15/
│   ├── 📊 datos_14-30-25.csv
│   └── 📈 datos_unificados_2025-01-15.xlsx
└── 📁 2025-01-16/
    ├── 📊 datos_09-15-30.csv
    └── 📈 datos_unificados_2025-01-16.xlsx
```

- **Carpetas de Día**: `YYYY-MM-DD`
- **Archivos CSV**: `datos_HH-MM-SS.csv`
- **Archivos Excel**: `datos_unificados_YYYY-MM-DD.xlsx`

### 2. Unificación en Excel

Si se tiene instalada la librería `openpyxl`, el sistema puede unificar automáticamente todos los archivos CSV de un mismo día en un único archivo Excel. Cada CSV se convierte en una hoja separada dentro del archivo `.xlsx`.

- **Activación**: Marcar la casilla "Unificar archivos del mismo día en Excel".
- **Manual**: Usar el botón "Crear Excel Unificado del Día".

Si `openpyxl` no está instalado, la aplicación mostrará una notificación discreta y seguirá guardando los datos en formato CSV sin interrupciones.

### 3. Persistencia de Configuración

El sistema guarda la configuración en un archivo `config_camara.json` en el directorio principal. Esto permite recordar:

- La última carpeta de datos seleccionada.
- El estado de la opción de unificación de Excel.
- La fecha de la última sesión.

Esto elimina la necesidad de reconfigurar la carpeta de guardado cada vez que se inicia la aplicación.

---

## Estructura del Proyecto

### Carpetas
- **`.venv/`**: Entorno virtual de Python que aísla las dependencias del proyecto.
- **`Datos de humedad/`**: Carpeta donde se guardan los datos de las pruebas de humedad.
- **`Datos temperatura/`**: Carpeta donde se guardan los datos de las pruebas de temperatura.
- **`__pycache__/`**: Carpeta generada por Python para almacenar bytecode compilado y acelerar la carga de módulos.

### Archivos Principales
- **`README.md`**: Documentación principal del proyecto (este archivo).
- **`app_gui.py`**: Archivo principal que inicia la aplicación y construye la interfaz gráfica con pestañas.
- **`peltier_control.py`**: Contiene la lógica y la interfaz para la pestaña de control de temperatura (Peltier).
- **`humidificador_flujo_modificado.py`**: Contiene la lógica y la interfaz para la pestaña de control de humedad y flujo.
- **`requirements.txt`**: Lista las dependencias de Python necesarias para ejecutar el proyecto.

### Módulos de Soporte
- **`hardware.py`**: Abstrae la comunicación con el hardware (sensores, GPIO), permitiendo un modo de simulación si no se ejecuta en una Raspberry Pi.
- **`data_logger.py`**: Gestiona la escritura de los datos de los sensores en archivos CSV.
- **`rutinas.py`**: Define la lógica para ejecutar rutinas de control basadas en pasos (tiempo y valor objetivo).
- **`gui_components.py`**: Contiene componentes de la interfaz gráfica reutilizables, como la tabla de rutinas.
- **`config.py`**: Almacena constantes globales, como los números de los pines GPIO y umbrales de control.
- **`config_manager.py`**: Gestiona la carga y el guardado de la configuración del usuario en el archivo `config_camara.json`.
- **`config_camara.json`**: Archivo que guarda la configuración del usuario (ej. carpeta de datos) entre sesiones.
- **`utils.py`**: Contiene funciones de utilidad generales usadas en varias partes del proyecto.
- **`timer_utils.py`**: Módulo con utilidades para manejar los temporizadores de `tkinter` de forma robusta, especialmente para Raspberry Pi.

### Herramientas y Scripts Adicionales
- **`control_pines_gui.py`**: Herramienta de diagnóstico independiente para probar manualmente cada pin GPIO.
- **`bme280.py`**: Módulo de bajo nivel para interactuar con el sensor BME280.
- **`sensor db180b20.py`**: Script de prueba para leer los sensores de temperatura DS18B20.

---

## Detalles Técnicos

### 1. Arquitectura del Software

El proyecto tiene una estructura modular para facilitar el mantenimiento y la reutilización de código:

- `Control_GUI_tabs.py`: Interfaz principal que integra las pestañas.
- `peltier_control.py` / `humidificador_flujo_modificado.py`: Lógica principal de cada sistema.
- `data_logger.py`: Manejo del registro de datos en CSV.
- `hardware.py`: Abstracción para interactuar con los sensores y GPIO (modo real o simulado).
- `rutinas.py`: Lógica para la gestión de rutinas por pasos.
- `gui_components.py`: Componentes de la GUI reutilizables.
- `config_manager.py`: Gestiona la carga y guardado de la configuración persistente.
- `utils.py`: Funciones de utilidad (validación, formato, etc.).

### 2. Adaptabilidad de la Interfaz

La GUI utiliza las técnicas de `grid`, `columnconfigure` y `rowconfigure` de Tkinter para ser completamente adaptable. Los widgets se expanden y reorganizan para ajustarse al tamaño de la ventana, proporcionando una experiencia de usuario fluida en diferentes resoluciones de pantalla.

### 3. Correcciones del Temporizador

Se implementaron mejoras significativas en el manejo de los temporizadores (`tkinter.after()`) para garantizar su estabilidad, especialmente en sistemas como Raspberry Pi. Las correcciones incluyen:

- **Cancelación Segura**: Se cancelan los temporizadores anteriores antes de crear uno nuevo para evitar la acumulación.
- **Verificación de Widgets**: Se comprueba que los widgets existan antes de intentar actualizarlos.
- **Manejo de Errores**: Se capturan excepciones `TclError` para prevenir cierres inesperados de la aplicación.

---

## Instalación y Dependencias

1.  Clona o descarga el repositorio.
2.  Instala las dependencias necesarias ejecutando:

    ```bash
    pip install -r requirements.txt
    ```

### Dependencia Opcional: `openpyxl`

Para habilitar la funcionalidad de unificación de archivos CSV en un solo archivo Excel, instala `openpyxl`:

```bash
pip install openpyxl
```

Si esta librería no está presente, el sistema funcionará normalmente, pero la opción de crear archivos Excel no estará disponible.
