import serial
from datetime import datetime

# Puerto donde está el ESP32
puerto = "COM5"

# velocidad (debe coincidir con Serial.begin)
baudrate = 115200

# archivo donde se guardarán los datos
archivo = open("datos_sensores.txt","a")

# abrir conexión serial
ser = serial.Serial(puerto, baudrate)

print("Guardando datos del ESP32...")

while True:

    linea = ser.readline().decode(errors='ignore').strip()

    if linea:

        # obtener fecha y hora actual
        tiempo = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # combinar hora con el dato recibido
        registro = tiempo + " | " + linea

        print(registro)

        archivo.write(registro + "\n")
        archivo.flush()