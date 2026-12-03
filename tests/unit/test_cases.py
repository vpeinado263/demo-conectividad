"""
Pruebas unitarias para cases.py (mockeando connection y pool internos).

Verifica BenchmarkCase, LeakCase, SecurityCase, DiagnosticoCase.
"""

from unittest.mock import MagicMock, patch

import pytest

from demo_conectividad.cases import (
    BenchmarkCase,
    DiagnosticoCase,
    LeakCase,
    SecurityCase,
    ResultadoBenchmark,
    ResultadoLeak,
    ResultadoSeguridad,
    ResultadoDiagnostico,
)
from demo_conectividad.config import Config
from demo_conectividad.exceptions import TransientError, ConfigError


class TestBenchmarkCase:
    """Pruebas para BenchmarkCase."""

    @patch("demo_conectividad.cases.benchmark_sin_pool")
    @patch("demo_conectividad.cases.benchmark_con_pool")
    @patch("demo_conectividad.cases.OracleConnectionPool.crear_pool")
    def test_benchmark_case_ejecutar_retorna_resultado(
        self, mock_crear_pool: MagicMock, mock_benchmark_pool: MagicMock,
        mock_benchmark_sin_pool: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica que ejecutar() retorna ResultadoBenchmark con
        aceleración calculada correctamente.
        """
        # Mock pool
        mock_pool = MagicMock()
        mock_crear_pool.return_value = mock_pool

        # Mock resultados de benchmark
        mock_benchmark_sin_pool.return_value = {
            "tiempo_total_ms": 3000.0,
            "latencia_promedio_ms": 100.0,
            "latencias_ms": [100.0, 100.0, 100.0],
        }
        mock_benchmark_pool.return_value = {
            "tiempo_total_ms": 1000.0,
            "latencia_promedio_ms": 33.33,
            "latencias_ms": [33.33, 33.33, 33.34],
        }

        case = BenchmarkCase(config_valida)
        resultado = case.ejecutar(iteraciones=3)

        assert isinstance(resultado, ResultadoBenchmark)
        assert resultado.tiempo_total_no_pool_ms == 3000.0
        assert resultado.tiempo_total_pool_ms == 1000.0
        assert resultado.aceleracion == 3.0  # 3000/1000
        assert resultado.ahorro_ms == 2000.0
        assert len(resultado.latencias_no_pool_ms) == 3
        assert len(resultado.latencias_pool_ms) == 3

        mock_crear_pool.assert_called_once()
        mock_pool.cerrar.assert_called_once()

    @patch("demo_conectividad.cases.benchmark_sin_pool")
    @patch("demo_conectividad.cases.OracleConnectionPool.crear_pool")
    def test_benchmark_case_cierra_pool_en_finally(
        self, mock_crear_pool: MagicMock, mock_benchmark_sin_pool: MagicMock,
        config_valida: Config
    ) -> None:
        """
        Verifica que el pool se cierra incluso si benchmark_con_pool falla.
        """
        mock_pool = MagicMock()
        mock_crear_pool.return_value = mock_pool
        mock_benchmark_sin_pool.return_value = {
            "tiempo_total_ms": 1000.0,
            "latencia_promedio_ms": 50.0,
            "latencias_ms": [50.0] * 20,
        }
        mock_pool.adquirir.side_effect = TransientError("Error pool")

        case = BenchmarkCase(config_valida)

        with pytest.raises(TransientError):
            case.ejecutar(iteraciones=20)

        mock_pool.cerrar.assert_called_once()


class TestLeakCase:
    """Pruebas para LeakCase."""

    @patch("demo_conectividad.cases.simular_fuga")
    def test_leak_case_ejecutar_retorna_resultado(
        self, mock_simular_fuga: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica que ejecutar() retorna ResultadoLeak con los campos correctos.
        """
        mock_simular_fuga.return_value = {
            "conexiones_retenidas": 3,
            "busy_final": 3,
            "max": 3,
            "excepcion_capturada": {
                "tipo": "PoolExhaustionError",
                "mensaje": "Pool agotado (DPY-4005)",
                "tiempo_fallo_ms": 5.2,
                "diagnostico": "Pool Exhaustion (Agotamiento total)"
            },
            "peticiones": [
                {"peticion": 1, "estado": "fugada", "busy": 1, "max": 3, "libres": 2},
                {"peticion": 2, "estado": "fugada", "busy": 2, "max": 3, "libres": 1},
                {"peticion": 3, "estado": "fugada", "busy": 3, "max": 3, "libres": 0},
                {"peticion": 4, "estado": "fallo_pool_exhaustion", "tiempo_fallo_ms": 5.2},
            ],
        }

        case = LeakCase(config_valida)
        resultado = case.ejecutar(max_conexiones=3, duracion_espera_segundos=0)

        assert isinstance(resultado, ResultadoLeak)
        assert resultado.conexiones_retenidas == 3
        assert resultado.busy_final == 3
        assert resultado.max_conexiones == 3
        assert resultado.excepcion_capturada is not None
        assert resultado.excepcion_capturada["tipo"] == "PoolExhaustionError"
        assert resultado.tiempo_fallo_ms == 5.2
        assert len(resultado.peticiones) == 4

    @patch("demo_conectividad.cases.simular_fuga")
    def test_leak_case_sin_excepcion_capturada(
        self, mock_simular_fuga: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica ResultadoLeak cuando no hay excepción (caso inusual).
        """
        mock_simular_fuga.return_value = {
            "conexiones_retenidas": 3,
            "busy_final": 3,
            "max": 3,
            "excepcion_capturada": None,
            "peticiones": [],
        }

        case = LeakCase(config_valida)
        resultado = case.ejecutar(max_conexiones=3, duracion_espera_segundos=0)

        assert resultado.excepcion_capturada is None
        assert resultado.tiempo_fallo_ms is None


class TestSecurityCase:
    """Pruebas para SecurityCase."""

    def test_security_case_ejecutar_password_enmascarado(
        self, config_valida: Config
    ) -> None:
        """
        Verifica que password_masked tiene asteriscos igual a longitud del password.
        """
        config_con_password = Config(
            host="localhost",
            port=1521,
            service="FREEPDB1",
            user="test_user",
            password="secreto123",  # 10 caracteres
            dsn="localhost:1521/FREEPDB1"
        )

        case = SecurityCase(config_con_password)
        resultado = case.ejecutar()

        assert isinstance(resultado, ResultadoSeguridad)
        assert resultado.user == "test_user"
        assert resultado.password_masked == "**********"  # 10 asteriscos
        assert resultado.dsn == "localhost:1521/FREEPDB1"

    def test_security_case_password_none_masked_vacio(
        self, config_valida: Config
    ) -> None:
        """
        Verifica que password None produce password_masked vacío.
        """
        config_sin_password = Config(
            host="localhost",
            port=1521,
            service="FREEPDB1",
            user="test_user",
            password=None,
            dsn="localhost:1521/FREEPDB1"
        )

        case = SecurityCase(config_sin_password)
        resultado = case.ejecutar()

        assert resultado.password_masked == ""

    def test_security_case_password_vacio_masked_vacio(
        self, config_valida: Config
    ) -> None:
        """
        Verifica que password vacío produce password_masked vacío.
        """
        config_vacio = Config(
            host="localhost",
            port=1521,
            service="FREEPDB1",
            user="test_user",
            password="",
            dsn="localhost:1521/FREEPDB1"
        )

        case = SecurityCase(config_vacio)
        resultado = case.ejecutar()

        assert resultado.password_masked == ""


class TestDiagnosticoCase:
    """Pruebas para DiagnosticoCase."""

    @patch("demo_conectividad.cases.OracleConnection.ejecutar_diagnostico")
    def test_diagnostico_case_ejecutar_retorna_sesiones_banners(
        self, mock_ejecutar_diagnostico: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica que ejecutar() retorna ResultadoDiagnostico con
        sesiones y banners del diagnóstico mockeado.
        """
        mock_ejecutar_diagnostico.return_value = {
            "sesiones": [
                {"sid": 10, "username": "SYS", "status": "ACTIVE", "pga_used_mb": 5.2},
                {"sid": 20, "username": "SYSTEM", "status": "INACTIVE", "pga_used_mb": 2.1},
            ],
            "banners": [
                "[SID 10] TCP Encryption AES256",
                "[SID 10] Native Network Encryption",
            ],
        }

        case = DiagnosticoCase(config_valida)
        resultado = case.ejecutar()

        assert isinstance(resultado, ResultadoDiagnostico)
        assert len(resultado.sesiones) == 2
        assert resultado.sesiones[0]["username"] == "SYS"
        assert len(resultado.banners) == 2
        assert "AES256" in resultado.banners[0]

    @patch("demo_conectividad.cases.OracleConnection.ejecutar_diagnostico")
    def test_diagnostico_case_propaga_transient_error(
        self, mock_ejecutar_diagnostico: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica que ejecutar() propaga TransientError del diagnóstico.
        """
        mock_ejecutar_diagnostico.side_effect = TransientError("Error diagnóstico")

        case = DiagnosticoCase(config_valida)

        with pytest.raises(TransientError) as exc_info:
            case.ejecutar()

        assert "Error diagnóstico" in str(exc_info.value)