"""
Pruebas unitarias para config.py (sin Oracle).

Verifica carga de variables de entorno, validación de credenciales
y construcción del objeto Config y DSN.
"""

import pytest
from unittest.mock import patch
import sys

from demo_conectividad.config import (
    DB_HOST,
    DB_PORT,
    DB_SERVICE,
    DSN,
    Config,
    obtener_config,
    obtener_config_sin_validar,
    validar_credenciales,
)
from demo_conectividad.exceptions import ConfigError
import demo_conectividad.config as config_module


class TestValoresPorDefecto:
    """Pruebas para valores por defecto de constantes de configuración."""

    def test_valores_por_defecto_host_port_service(self) -> None:
        """
        Verifica que DB_HOST, DB_PORT y DB_SERVICE tienen los valores
        por defecto esperados cuando no hay variables de entorno.
        """
        assert DB_HOST == "localhost"
        assert DB_PORT == 1521
        assert DB_SERVICE == "FREEPDB1"

    def test_dsn_construido_correctamente(self) -> None:
        """
        Verifica que DSN se construye con el formato correcto:
        host:puerto/servicio.
        """
        assert DSN == f"{DB_HOST}:{DB_PORT}/{DB_SERVICE}"


class TestValidarCredenciales:
    """Pruebas para validar_credenciales()."""

    def test_validar_credenciales_levanta_config_error_sin_user(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """
        Verifica que validar_credenciales lanza ConfigError cuando
        falta ORACLE_USER.
        """
        monkeypatch.setattr(config_module, "DB_USER", None)
        monkeypatch.setattr(config_module, "DB_PASSWORD", "test_pass")

        with pytest.raises(ConfigError) as exc_info:
            validar_credenciales()

        assert "ORACLE_USER" in str(exc_info.value)

    def test_validar_credenciales_levanta_config_error_sin_password(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """
        Verifica que validar_credenciales lanza ConfigError cuando
        falta ORACLE_PASSWORD.
        """
        monkeypatch.setattr(config_module, "DB_USER", "test_user")
        monkeypatch.setattr(config_module, "DB_PASSWORD", None)

        with pytest.raises(ConfigError) as exc_info:
            validar_credenciales()

        assert "ORACLE_PASSWORD" in str(exc_info.value)


class TestObtenerConfig:
    """Pruebas para obtener_config() y obtener_config_sin_validar()."""

    def test_obtener_config_retorna_dataclass(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """
        Verifica que obtener_config() retorna un objeto Config con
        los valores correctos cuando las variables de entorno están seteadas.
        """
        monkeypatch.setattr(config_module, "DB_HOST", "db.example.com")
        monkeypatch.setattr(config_module, "DB_PORT", 1522)
        monkeypatch.setattr(config_module, "DB_SERVICE", "ORCLPDB1")
        monkeypatch.setattr(config_module, "DB_USER", "mi_usuario")
        monkeypatch.setattr(config_module, "DB_PASSWORD", "mi_password")
        monkeypatch.setattr(config_module, "DSN", "db.example.com:1522/ORCLPDB1")

        config = obtener_config()

        assert isinstance(config, Config)
        assert config.host == "db.example.com"
        assert config.port == 1522
        assert config.service == "ORCLPDB1"
        assert config.user == "mi_usuario"
        assert config.password == "mi_password"
        assert config.dsn == "db.example.com:1522/ORCLPDB1"

    def test_obtener_config_sin_validar_no_requiere_credenciales(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """
        Verifica que obtener_config_sin_validar() retorna Config con
        user/password None sin lanzar excepción.
        """
        monkeypatch.setattr(config_module, "DB_USER", None)
        monkeypatch.setattr(config_module, "DB_PASSWORD", None)

        config = obtener_config_sin_validar()

        assert isinstance(config, Config)
        assert config.user is None
        assert config.password is None
        assert config.host == "localhost"
        assert config.port == 1521
        assert config.service == "FREEPDB1"

    def test_obtener_config_con_valores_por_defecto(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """
        Verifica que obtener_config usa valores por defecto para
        host/puerto/servicio cuando no están en el entorno.
        """
        monkeypatch.setattr(config_module, "DB_USER", "test_user")
        monkeypatch.setattr(config_module, "DB_PASSWORD", "test_pass")
        monkeypatch.setattr(config_module, "DB_HOST", "localhost")
        monkeypatch.setattr(config_module, "DB_PORT", 1521)
        monkeypatch.setattr(config_module, "DB_SERVICE", "FREEPDB1")
        monkeypatch.setattr(config_module, "DSN", "localhost:1521/FREEPDB1")

        config = obtener_config()

        assert config.host == "localhost"
        assert config.port == 1521
        assert config.service == "FREEPDB1"


class TestConfigDataclass:
    """Pruebas para la dataclass Config."""

    def test_connect_params_retorna_dict_correcto(
        self, config_valida: Config
    ) -> None:
        """
        Verifica que connect_params retorna el diccionario esperado
        para oracledb.connect().
        """
        params = config_valida.connect_params

        assert params == {
            "user": "test_user",
            "password": "test_pass",
            "dsn": "localhost:1521/FREEPDB1"
        }

    def test_config_es_inmutable(self, config_valida: Config) -> None:
        """
        Verifica que Config es inmutable (frozen=True).
        """
        with pytest.raises(AttributeError):
            config_valida.host = "otro_host"

    def test_config_eq(self) -> None:
        """
        Verifica igualdad de objetos Config.
        """
        c1 = Config(
            host="localhost", port=1521, service="FREEPDB1",
            user="u", password="p", dsn="localhost:1521/FREEPDB1"
        )
        c2 = Config(
            host="localhost", port=1521, service="FREEPDB1",
            user="u", password="p", dsn="localhost:1521/FREEPDB1"
        )
        assert c1 == c2