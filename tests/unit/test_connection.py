"""
Pruebas unitarias para connection.py (mockeando oracledb).

Verifica OracleConnection: conectar, test_connection, ejecutar_diagnostico, cerrar.
"""

import pytest
from unittest.mock import MagicMock, patch

from demo_conectividad.config import Config
from demo_conectividad.connection import OracleConnection
from demo_conectividad.exceptions import TransientError, ConfigError


# Excepción personalizada para simular oracledb.DatabaseError
class MockDatabaseError(Exception):
    """Simula oracledb.DatabaseError para pruebas."""
    pass


class TestOracleConnectionConectar:
    """Pruebas para OracleConnection.conectar()."""

    @patch("demo_conectividad.connection.oracledb.connect")
    def test_conectar_retorna_conexion(
        self, mock_connect: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica que conectar() llama a oracledb.connect con los parámetros
        correctos y retorna la conexión.
        """
        mock_conn = MagicMock()
        mock_connect.return_value = mock_conn

        conn = OracleConnection.conectar(config_valida)

        mock_connect.assert_called_once_with(
            user="test_user",
            password="test_pass",
            dsn="localhost:1521/FREEPDB1"
        )
        assert conn is mock_conn

    def _crear_database_error(self, code: int) -> MockDatabaseError:
        """Crea un MockDatabaseError con el código dado."""
        error = MockDatabaseError("Error de base de datos")
        error.args = (MagicMock(code=code),)
        return error

    @patch("demo_conectividad.connection.oracledb.connect")
    @patch("demo_conectividad.connection.oracledb.DatabaseError", MockDatabaseError)
    def test_conectar_levanta_transient_error_codigo_1017(
        self, mock_connect: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica que conectar() lanza TransientError cuando oracledb.connect
        falla con código 1017 (invalid username/password).
        """
        mock_error = self._crear_database_error(1017)
        mock_connect.side_effect = mock_error

        with pytest.raises(TransientError) as exc_info:
            OracleConnection.conectar(config_valida)

        assert "transitorio" in str(exc_info.value).lower()

    @patch("demo_conectividad.connection.oracledb.connect")
    @patch("demo_conectividad.connection.oracledb.DatabaseError", MockDatabaseError)
    def test_conectar_levanta_transient_error_otros_codigos(
        self, mock_connect: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica que conectar() lanza TransientError para otros códigos
        de error de conexión conocidos.
        """
        for code in (12154, 12541, 12545, 12560):
            mock_error = self._crear_database_error(code)
            mock_connect.side_effect = mock_error

            with pytest.raises(TransientError):
                OracleConnection.conectar(config_valida)


class TestOracleConnectionCerrar:
    """Pruebas para OracleConnection.cerrar()."""

    def test_cerrar_conexion_none_no_falla(self) -> None:
        """
        Verifica que cerrar(None) no lanza excepción.
        """
        OracleConnection.cerrar(None)  # No debe lanzar

    def test_cerrar_conexion_valida_llama_close(self) -> None:
        """
        Verifica que cerrar() llama a close() en la conexión.
        """
        mock_conn = MagicMock()
        OracleConnection.cerrar(mock_conn)
        mock_conn.close.assert_called_once()

    def test_cerrar_conexion_con_excepcion_no_propaga(self) -> None:
        """
        Verifica que cerrar() atrapa y silencia excepciones de close().
        """
        mock_conn = MagicMock()
        mock_conn.close.side_effect = Exception("Error al cerrar")
        OracleConnection.cerrar(mock_conn)  # No debe lanzar


class TestOracleConnectionTestConnection:
    """Pruebas para OracleConnection.test_connection()."""

    @patch("demo_conectividad.connection.OracleConnection.conectar")
    @patch("demo_conectividad.connection.OracleConnection.cerrar")
    def test_test_connection_exitoso(
        self, mock_cerrar: MagicMock, mock_conectar: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica test_connection() retorna (True, mensaje) cuando la conexión
        y consulta son exitosas.
        """
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_cur.fetchone.return_value = ("FREEPDB1", "READ WRITE")
        mock_conn.cursor.return_value = mock_cur
        mock_conectar.return_value = mock_conn

        ok, msg = OracleConnection.test_connection(config_valida)

        assert ok is True
        assert "FREEPDB1" in msg
        assert "READ WRITE" in msg
        mock_conectar.assert_called_once_with(config_valida)
        mock_cerrar.assert_called_once_with(mock_conn)

    @patch("demo_conectividad.connection.OracleConnection.conectar")
    @patch("demo_conectividad.connection.OracleConnection.cerrar")
    def test_test_connection_falla_pdb_no_encontrada(
        self, mock_cerrar: MagicMock, mock_conectar: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica test_connection() retorna (False, msg) cuando no se encuentra la PDB.
        """
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_cur.fetchone.return_value = None
        mock_conn.cursor.return_value = mock_cur
        mock_conectar.return_value = mock_conn

        ok, msg = OracleConnection.test_connection(config_valida)

        assert ok is False
        assert "encontr" in msg.lower()
        mock_cerrar.assert_called_once_with(mock_conn)

    @patch("demo_conectividad.connection.OracleConnection.conectar")
    @patch("demo_conectividad.connection.OracleConnection.cerrar")
    def test_test_connection_falla_excepcion(
        self, mock_cerrar: MagicMock, mock_conectar: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica test_connection() retorna (False, msg) cuando hay excepción.
        """
        mock_conectar.side_effect = TransientError("Error de red")

        ok, msg = OracleConnection.test_connection(config_valida)

        assert ok is False
        assert "Error de red" in msg
        mock_cerrar.assert_called_once()


class TestOracleConnectionEjecutarDiagnostico:
    """Pruebas para OracleConnection.ejecutar_diagnostico()."""

    @patch("demo_conectividad.connection.OracleConnection.conectar")
    @patch("demo_conectividad.connection.OracleConnection.cerrar")
    def test_ejecutar_diagnostico_retorna_sesiones_y_banners(
        self, mock_cerrar: MagicMock, mock_conectar: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica que ejecutar_diagnostico() retorna dict con 'sesiones' y 'banners'.
        """
        mock_conn = MagicMock()
        mock_cur = MagicMock()

        # Mock para primera consulta (sesiones)
        mock_cur.fetchall.side_effect = [
            [  # filas de v$session/v$process
                (10, 12345, "SYS", "ACTIVE", 0, 5.2, 10.5, "sqlplus@host"),
                (20, 67890, "SYSTEM", "INACTIVE", 300, 2.1, 8.0, "python@host"),
            ],
            [  # filas de v$session_connect_info
                (10, "TCP Encryption AES256"),
                (10, "Native Network Encryption"),
            ],
        ]
        mock_conn.cursor.return_value = mock_cur
        mock_conectar.return_value = mock_conn

        resultado = OracleConnection.ejecutar_diagnostico(config_valida)

        assert "sesiones" in resultado
        assert "banners" in resultado
        assert len(resultado["sesiones"]) == 2
        assert len(resultado["banners"]) == 2

        sesion1 = resultado["sesiones"][0]
        assert sesion1["sid"] == 10
        assert sesion1["username"] == "SYS"
        assert sesion1["pga_used_mb"] == 5.2

        assert "[SID 10] TCP Encryption AES256" in resultado["banners"][0]
        mock_cerrar.assert_called_once_with(mock_conn)

    @patch("demo_conectividad.connection.OracleConnection.conectar")
    @patch("demo_conectividad.connection.OracleConnection.cerrar")
    def test_ejecutar_diagnostico_sin_sesiones(
        self, mock_cerrar: MagicMock, mock_conectar: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica ejecutar_diagnostico() cuando no hay sesiones de usuario.
        """
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_cur.fetchall.side_effect = [
            [],  # sin sesiones
            [],  # sin banners
        ]
        mock_conn.cursor.return_value = mock_cur
        mock_conectar.return_value = mock_conn

        resultado = OracleConnection.ejecutar_diagnostico(config_valida)

        assert resultado["sesiones"] == []
        assert resultado["banners"] == []

    @patch("demo_conectividad.connection.OracleConnection.conectar")
    @patch("demo_conectividad.connection.OracleConnection.cerrar")
    def test_ejecutar_diagnostico_levanta_transient_error(
        self, mock_cerrar: MagicMock, mock_conectar: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica que ejecutar_diagnostico() lanza TransientError en fallo.
        """
        mock_conectar.side_effect = TransientError("Fallo de conexión")

        with pytest.raises(TransientError) as exc_info:
            OracleConnection.ejecutar_diagnostico(config_valida)

        assert "diccionario de datos" in str(exc_info.value).lower()
        mock_cerrar.assert_called_once()