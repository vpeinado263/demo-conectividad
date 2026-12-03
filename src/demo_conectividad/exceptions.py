"""
Jerarquía de excepciones para demo_conectividad.

Define excepciones específicas para diferentes tipos de fallos,
permitiendo un manejo granular y políticas de reintento diferenciadas.
"""

class DemoConectividadError(Exception):
    """Excepción base para todos los errores del paquete demo_conectividad."""
    pass


class ConfigError(DemoConectividadError):
    """
    Error de configuración: faltan credenciales obligatorias,
    variables de entorno inválidas o configuración incompleta.
    """
    pass


class TransientError(DemoConectividadError):
    """
    Error transitorio reintentable: fallos temporales de red,
    timeouts, o sobrecarga momentánea del servidor.
    
    Las operaciones que levantan esta excepción pueden reintentarse
    con backoff exponencial.
    """
    pass


class PoolExhaustionError(DemoConectividadError):
    """
    Agotamiento del connection pool (DPY-4005).
    
    NO es reintentable con backoff simple: indica que el pool
    ha alcanzado su límite máximo y no hay conexiones disponibles.
    Requiere acción correctiva (liberar conexiones, aumentar max,
    o corregir fuga de conexiones).
    """
    pass