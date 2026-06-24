"""
Utilidades para manejo robusto de temporizadores en Raspberry Pi
Autor: Sistema de Control de Cámara
Fecha: 2025-01-15

Este módulo proporciona funciones utilitarias para manejar temporizadores
de manera robusta en sistemas Raspberry Pi, evitando problemas comunes
con tkinter.after() en entornos embebidos.
"""

import tkinter as tk
import time
from typing import Optional, Callable, Any


class RobustTimer:
    """
    Clase para manejo robusto de temporizadores en aplicaciones tkinter
    especialmente diseñada para funcionar correctamente en Raspberry Pi.
    """
    
    def __init__(self, widget: tk.Widget, callback: Callable, interval_ms: int = 1000):
        """
        Inicializa el temporizador robusto.
        
        Args:
            widget: Widget tkinter que manejará el temporizador
            callback: Función a ejecutar en cada intervalo
            interval_ms: Intervalo en milisegundos (por defecto 1000ms = 1s)
        """
        self.widget = widget
        self.callback = callback
        self.interval_ms = interval_ms
        self.timer_id: Optional[str] = None
        self.is_running = False
        
    def start(self) -> bool:
        """
        Inicia el temporizador.
        
        Returns:
            bool: True si se inició correctamente, False en caso contrario
        """
        try:
            if self.is_running:
                self.stop()  # Detener timer anterior si existe
                
            if not self._is_widget_valid():
                return False
                
            self.is_running = True
            self._schedule_next()
            return True
            
        except Exception as e:
            print(f"[ERROR] Error al iniciar timer: {e}")
            return False
    
    def stop(self) -> None:
        """Detiene el temporizador de manera segura."""
        try:
            self.is_running = False
            if self.timer_id and self._is_widget_valid():
                self.widget.after_cancel(self.timer_id)
            self.timer_id = None
        except Exception as e:
            print(f"[ERROR] Error al detener timer: {e}")
    
    def _schedule_next(self) -> None:
        """Programa la siguiente ejecución del callback."""
        if not self.is_running or not self._is_widget_valid():
            self.is_running = False
            self.timer_id = None
            return
            
        try:
            # Ejecutar callback
            continue_timer = self.callback()
            
            # Si el callback retorna False, detener el timer
            if continue_timer is False:
                self.stop()
                return
                
            # Programar siguiente ejecución solo si sigue activo
            if self.is_running and self._is_widget_valid():
                self.timer_id = self.widget.after(self.interval_ms, self._schedule_next)
            else:
                self.is_running = False
                self.timer_id = None
                
        except tk.TclError as e:
            print(f"[DEBUG] Error de Tcl en timer: {e}")
            self.stop()
        except Exception as e:
            print(f"[ERROR] Error inesperado en timer: {e}")
            self.stop()
    
    def _is_widget_valid(self) -> bool:
        """
        Verifica si el widget sigue siendo válido.
        
        Returns:
            bool: True si el widget es válido, False en caso contrario
        """
        try:
            return (self.widget and 
                   hasattr(self.widget, 'winfo_exists') and 
                   self.widget.winfo_exists())
        except:
            return False


def create_countdown_timer(widget: tk.Widget, 
                         start_time: float, 
                         duration_minutes: float,
                         update_callback: Callable[[int, int], None],
                         finish_callback: Optional[Callable] = None) -> RobustTimer:
    """
    Crea un temporizador de cuenta regresiva robusto.
    
    Args:
        widget: Widget tkinter para el temporizador
        start_time: Tiempo de inicio (time.time())
        duration_minutes: Duración en minutos
        update_callback: Función que recibe (minutos, segundos) restantes
        finish_callback: Función a ejecutar cuando termine el tiempo
        
    Returns:
        RobustTimer: Instancia del temporizador
    """
    def countdown_callback():
        try:
            elapsed = time.time() - start_time
            remaining_seconds = max(0, int(duration_minutes * 60 - elapsed))
            
            minutes = remaining_seconds // 60
            seconds = remaining_seconds % 60
            
            # Actualizar display
            update_callback(minutes, seconds)
            
            # Si se acabó el tiempo
            if remaining_seconds <= 0:
                if finish_callback:
                    finish_callback()
                return False  # Detener timer
                
            return True  # Continuar timer
            
        except Exception as e:
            print(f"[ERROR] Error en countdown_callback: {e}")
            return False
    
    return RobustTimer(widget, countdown_callback, 1000)


def safe_after_cancel(widget: tk.Widget, timer_id: Optional[str]) -> None:
    """
    Cancela un timer de manera segura.
    
    Args:
        widget: Widget que maneja el timer
        timer_id: ID del timer a cancelar
    """
    if not timer_id:
        return
        
    try:
        if widget and hasattr(widget, 'winfo_exists') and widget.winfo_exists():
            widget.after_cancel(timer_id)
    except Exception as e:
        print(f"[DEBUG] Error al cancelar timer: {e}")


def safe_widget_update(widget: tk.Widget, update_func: Callable) -> bool:
    """
    Actualiza un widget de manera segura.
    
    Args:
        widget: Widget a actualizar
        update_func: Función que realiza la actualización
        
    Returns:
        bool: True si se actualizó correctamente, False en caso contrario
    """
    try:
        if not (widget and hasattr(widget, 'winfo_exists') and widget.winfo_exists()):
            return False
            
        update_func()
        return True
        
    except tk.TclError as e:
        print(f"[DEBUG] Error de Tcl al actualizar widget: {e}")
        return False
    except Exception as e:
        print(f"[ERROR] Error inesperado al actualizar widget: {e}")
        return False
