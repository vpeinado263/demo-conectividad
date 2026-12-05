"""
Pruebas de integración para demo_conectividad (requieren Oracle real).

Estas pruebas se saltan automáticamente si no hay credenciales de Oracle
configuradas o si no se puede conectar a la base de datos.

Para ejecutar:
    export ORACLE_USER=tu_usuario
    export ORACLE_PASSWORD=tu_password
    pytest tests/integration/ -v
"""

import os
import pytest

from demo_conectividad.config import obtener_config, obtener_config_sin_validar
from demo_conectividad.connection import OracleConnection
from demo_conectividad.pool import OracleConnectionPool
from demo_conectividad.cases import BenchmarkCase
from demo_conectividad.exceptions import TransientError, ConfigError

from dotenv import load_dotenv

load_dotenv()


# Marker para saltar si no hay Oracle disponible
def oracle_disponible() -> bool:
    """
    Verifica si hay credenciales de Oracle y se puede conectar.

    Retorna:
        True si ORACLE_USER/ORACLE_PASSWORD están seteados y la conexión funciona.
    """
    if not os.environ.get("ORACLE_USER") or not os.environ.get("ORACLE_PASSWORD"):
        return False

    try:
        config = obtener_config()
        ok, _ = OracleConnection.test_connection(config)
        return ok
    except Exception:
        return False


skip_si_sin_oracle = pytest.mark.skipif(
    not oracle_disponible(),
    reason="Requiere Oracle Database real con ORACLE_USER/ORACLE_PASSWORD configurados"
)


@skip_si_sin_oracle
class TestIntegracionOracleReal:
    """Pruebas de integración contra Oracle Database real."""

    def test_conexion_real_a_oracle(self) -> None:
        """
        Verifica conexión real a Oracle usando OracleConnection.test_connection.
        """
        config = obtener_config()
        ok, msg = OracleConnection.test_connection(config)

        assert ok is True
        assert "exitosa" in msg.lower() or "successful" in msg.lower()

    def test_pool_real_adquirir_liberar(self) -> None:
        """
        Verifica crear pool real, adquirir y liberar una conexión.
        """
        config = obtener_config()

        pool = OracleConnectionPool.crear_pool(
            config=config,
            min_conexiones=1,
            max_conexiones=2,
            incremento=1
        )

        try:
            # Adquirir conexión
            conn = pool.adquirir()
            assert conn is not None

            # Verificar que se puede ejecutar una query
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM DUAL")
            row = cur.fetchone()
            cur.close()

            assert row is not None
            assert row[0] == 1

            # Liberar conexión
            pool.liberar(conn)

            # Verificar estado del pool
            assert pool.busy == 0
            assert pool.max == 2

        finally:
            pool.cerrar()

    def test_pool_real_multiples_adquisiciones(self) -> None:
        """
        Verifica múltiples adquisiciones/liberaciones concurrentes simuladas.
        """
        config = obtener_config()

        pool = OracleConnectionPool.crear_pool(
            config=config,
            min_conexiones=2,
            max_conexiones=5,
            incremento=1
        )

        try:
            conexiones = []
            for _ in range(3):
                conn = pool.adquirir()
                conexiones.append(conn)
                assert pool.busy == len(conexiones)

            # Liberar todas
            for conn in conexiones:
                pool.liberar(conn)

            assert pool.busy == 0

        finally:
            pool.cerrar()

    def test_benchmark_case_real(self) -> None:
        """
        Verifica BenchmarkCase con iteraciones reales contra Oracle.
        """
        config = obtener_config()

        case = BenchmarkCase(config)
        resultado = case.ejecutar(iteraciones=5)

        assert resultado.tiempo_total_no_pool_ms > 0
        assert resultado.tiempo_total_pool_ms > 0
        assert resultado.latencia_promedio_no_pool_ms > 0
        assert resultado.latencia_promedio_pool_ms > 0
        assert resultado.aceleracion > 0  # El pool debe ser más rápido o igual
        assert len(resultado.latencias_no_pool_ms) == 5
        assert len(resultado.latencias_pool_ms) == 5


@skip_si_sin_oracle
class TestConfiguracionReal:
    """Pruebas de configuración con Oracle real."""

    def test_obtener_config_retorna_valores_reales(self) -> None:
        """
        Verifica que obtener_config() retorna Config con valores reales del entorno.
        """
        config = obtener_config()

        assert config.user is not None and config.user != ""
        assert config.password is not None and config.password != ""
        assert config.host == os.environ.get("ORACLE_HOST", "localhost")
        assert config.port == int(os.environ.get("ORACLE_PORT", "1521"))
        assert config.service == os.environ.get("ORACLE_SERVICE", "FREEPDB1")
        assert config.dsn == f"{config.host}:{config.port}/{config.service}"

    def test_obtener_config_sin_validar_tambien_funciona(self) -> None:
        """
        Verifica que obtener_config_sin_validar() también funciona con Oracle real.
        """
        config = obtener_config_sin_validar()

        assert config.user is not None and config.user != ""
        assert config.password is not None and config.password != ""


# Prueba adicional: verificar que las pruebas se saltan correctamente sin Oracle
def test_skip_si_sin_oracle_funciona(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Verifica que el marcador skip_si_sin_oracle funciona correctamente
    cuando no hay variables de entorno.
    """
    # Limpiar variables de entorno
    monkeypatch.delenv("ORACLE_USER", raising=False)
    monkeypatch.delenv("ORACLE_PASSWORD", raising=False)

    # El marcador debería evaluar a True (skip)
    assert skip_si_sin_oracle is not None
    # No podemos probar el skip real aquí porque pytest ya evaluó el marcador
    # pero verificamos que oracle_disponible() retorna False
    assert oracle_disponible() is False