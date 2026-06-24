class Rutina:
    def __init__(self):
        self.pasos = []  # Cada paso es un dict, ej: {'temp': 25.0, 'min': 10}
        self.paso_actual = 0

    def agregar_paso(self, paso):
        self.pasos.append(paso)

    def eliminar_paso(self, idx):
        if 0 <= idx < len(self.pasos):
            del self.pasos[idx]
            if self.paso_actual >= len(self.pasos):
                self.paso_actual = max(0, len(self.pasos)-1)

    def avanzar(self):
        if self.paso_actual + 1 < len(self.pasos):
            self.paso_actual += 1
            return True
        return False

    def get_paso_actual(self):
        if self.pasos:
            return self.pasos[self.paso_actual]
        return None

    def reset(self):
        self.paso_actual = 0

    def limpiar(self):
        self.pasos = []
        self.paso_actual = 0 