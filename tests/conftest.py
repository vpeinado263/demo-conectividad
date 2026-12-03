"""
Fixtures comunes para pruebas de demo_conectividad.

Proporciona configuración y mocks compartidos para todas las pruebas.
"""

import os
import sys
from pathlib import Path
from typing import Generator
from unittest.mock import MagicMock

import pytest

# Asegurar que src/ está en el path para importar demo_conectividad
SRC_PATH = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC_PATH))

from demo_conectividad.config import Config


@pytest.fixture
def config_valida() -> Config:
    """
    Fixture que retorna un objeto Config válido para pruebas.

    Retorna:
        Config con valores de prueba estándar (sin credenciales reales).
    """
    return Config(
        host="localhost",
        port=1521,
        service="FREEPDB1",
        user="test_user",
        password="test_pass",
        dsn="localhost:1521/FREEPDB1"
    )


@pytest.fixture
def mock_oracledb(monkeypatch: pytest.MonkeyPatch) -> Generator[MagicMock, None, None]:
    """
    Fixture que mockea el módulo oracledb completo.

    Retorna:
        Mock del módulo oracledb para uso en pruebas.
    """
    mock = MagicMock()
    monkeypatch.setitem(sys.modules, "oracledb", mock)
    yield mock


@pytest.fixture(autouse=True)
def limpiar_variables_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Limpia variables de entorno relevantes antes de cada prueba.

    Esto asegura aislamiento entre pruebas que dependen de variables de entorno.
    """
    monkeypatch.delenv("ORACLE_HOST", raising=False)
    monkeypatch.delenv("ORACLE_PORT", raising=False)
    monkeypatch.delenv("ORACLE_SERVICE", raising=False)
    monkeypatch.delenv("ORACLE_USER", raising=False)
    monkeypatch.delenv("ORACLE_PASSWORD", raising=False)


@pytest.fixture
def set_env_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Configura variables de entorno estándar para pruebas de configuración.

    Uso:
        def test_algo(set_env_vars):
            # ORACLE_USER y ORACLE_PASSWORD ya están seteados
    """
    monkeypatch.setenv("ORACLE_HOST", "localhost")
    monkeypatch.setenv("ORACLE_PORT", "1521")
    monkeypatch.setenv("ORACLE_SERVICE", "FREEPDB1")
    monkeypatch.setenv("ORACLE_USER", "test_user")
    monkeypatch.setenv("ORACLE_PASSWORD", "test_pass")