"""
demo_conectividad - Demostración de conectividad con Oracle Database.

Paquete principal que expone la API pública para:
- Configuración y validación de credenciales
- Conexiones individuales y pools
- Casos de prueba: benchmark, fuga, diagnóstico, seguridad
- Interfaz de línea de comandos (CLI)
"""

from .config import (
    Config,
    validar_credenciales,
    obtener_config,
    obtener_config_sin_validar,
    DB_HOST,
    DB_PORT,
    DB_SERVICE,
    DB_USER,
    DB_PASSWORD,
    DSN
)

from .exceptions import (
    DemoConectividadError,
    ConfigError,
    TransientError,
    PoolExhaustionError
)

from .connection import OracleConnection
from .pool import OracleConnectionPool
from .retry import retry_transitorio, retry_transitorio_decorator
from .cases import (
    BenchmarkCase,
    LeakCase,
    SecurityCase,
    DiagnosticoCase,
    ResultadoBenchmark,
    ResultadoLeak,
    ResultadoSeguridad,
    ResultadoDiagnostico
)
from .cli import main

__version__ = "1.0.0"

__all__ = [
    # Config
    "Config",
    "validar_credenciales",
    "obtener_config",
    "obtener_config_sin_validar",
    "DB_HOST",
    "DB_PORT",
    "DB_SERVICE",
    "DB_USER",
    "DB_PASSWORD",
    "DSN",
    # Exceptions
    "DemoConectividadError",
    "ConfigError",
    "TransientError",
    "PoolExhaustionError",
    # Connection
    "OracleConnection",
    # Pool
    "OracleConnectionPool",
    # Retry
    "retry_transitorio",
    "retry_transitorio_decorator",
    # Cases
    "BenchmarkCase",
    "LeakCase",
    "SecurityCase",
    "DiagnosticoCase",
    "ResultadoBenchmark",
    "ResultadoLeak",
    "ResultadoSeguridad",
    "ResultadoDiagnostico",
    # CLI
    "main",
]