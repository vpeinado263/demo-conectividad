"""
Carga y validación estricta de configuración para demo_conectividad.

Carga variables de entorno desde .env y expone constantes de configuración
junto con funciones de validación y obtención de configuración estructurada.
"""

import os
from dataclasses import dataclass
from dotenv import load_dotenv

from .exceptions import ConfigError

load_dotenv()

DB_HOST = os.environ.get("ORACLE_HOST", "localhost")
DB_PORT = int(os.environ.get("ORACLE_PORT", "1521"))
DB_SERVICE = os.environ.get("ORACLE_SERVICE", "FREEPDB1")
DB_USER = os.environ.get("ORACLE_USER")
DB_PASSWORD = os.environ.get("ORACLE_PASSWORD")

DSN = f"{DB_HOST}:{DB_PORT}/{DB_SERVICE}"


@dataclass(frozen=True)
class Config:
    """Configuración completa de conexión a Oracle Database."""
    host: str
    port: int
    service: str
    user: str
    password: str
    dsn: str

    @property
    def connect_params(self) -> dict:
        """Parámetros para oracledb.connect()."""
        return {"user": self.user, "password": self.password, "dsn": self.dsn}


def validar_credenciales() -> None:
    """
    Valida que las credenciales obligatorias estén presentes.
    
    Lanza:
        ConfigError: Si faltan ORACLE_USER o ORACLE_PASSWORD.
    """
    if not DB_USER:
        raise ConfigError(
            "Falta la variable de entorno ORACLE_USER. "
            "Defínala en el entorno o en un archivo .env."
        )
    if not DB_PASSWORD:
        raise ConfigError(
            "Falta la variable de entorno ORACLE_PASSWORD. "
            "Defínala en el entorno o en un archivo .env."
        )


def obtener_config() -> Config:
    """
    Retorna la configuración completa validada.
    
    Retorna:
        Config: Dataclass inmutable con todos los parámetros de conexión.
    
    Lanza:
        ConfigError: Si faltan credenciales obligatorias.
    """
    validar_credenciales()
    return Config(
        host=DB_HOST,
        port=DB_PORT,
        service=DB_SERVICE,
        user=DB_USER,
        password=DB_PASSWORD,
        dsn=DSN
    )


def obtener_config_sin_validar() -> Config:
    """
    Retorna la configuración sin validar credenciales.
    
    Útil para el modo --seguridad que solo muestra valores.
    
    Retorna:
        Config: Dataclass con los valores actuales (puede tener user/password None).
    """
    return Config(
        host=DB_HOST,
        port=DB_PORT,
        service=DB_SERVICE,
        user=DB_USER,
        password=DB_PASSWORD,
        dsn=DSN
    )