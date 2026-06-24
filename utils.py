import datetime

def es_numero(val):
    try:
        float(val)
        return True
    except ValueError:
        return False

def formatear_fecha_hora():
    now = datetime.datetime.now()
    return now.strftime('%Y-%m-%d'), now.strftime('%H:%M:%S') 