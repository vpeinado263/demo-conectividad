"""
Pruebas unitarias para pool.py (mockeando oracledb).

Verifica OracleConnectionPool: crear_pool, adquirir, liberar, cerrar,
y funciones puras: benchmark_sin_pool, benchmark_con_pool, simular_fuga.
"""

import time
from unittest.mock import MagicMock, patch

import pytest

from demo_conectividad.config import Config
from demo_conectividad.pool import (
    OracleConnectionPool,
    benchmark_con_pool,
    benchmark_sin_pool,
    obtener_info_pool,
    simular_fuga,
)
from demo_conectividad.exceptions import PoolExhaustionError, TransientError


class TestOracleConnectionPoolCrearPool:
    """Pruebas para OracleConnectionPool.crear_pool()."""

    @patch("demo_conectividad.pool.oracledb.create_pool")
    def test_crear_pool_llama_create_pool_con_parametros(
        self, mock_create_pool: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica que crear_pool() llama a oracledb.create_pool con
        los parámetros correctos (min, max, increment, getmode, wait_timeout).
        """
        mock_pool = MagicMock()
        mock_create_pool.return_value = mock_pool

        pool = OracleConnectionPool.crear_pool(
            config=config_valida,
            min_conexiones=2,
            max_conexiones=5,
            incremento=1,
            getmode=1,  # POOL_GETMODE_WAIT
            wait_timeout=0
        )

        mock_create_pool.assert_called_once_with(
            user="test_user",
            password="test_pass",
            dsn="localhost:1521/FREEPDB1",
            min=2,
            max=5,
            increment=1,
            getmode=1,
            wait_timeout=0
        )
        assert isinstance(pool, OracleConnectionPool)
        assert pool._pool is mock_pool

    @patch("demo_conectividad.pool.oracledb.create_pool")
    def test_crear_pool_levanta_transient_error(
        self, mock_create_pool: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica que crear_pool() lanza TransientError si falla oracledb.create_pool.
        """
        import oracledb
        mock_error = oracledb.DatabaseError("Error al crear pool")
        mock_create_pool.side_effect = mock_error

        with pytest.raises(TransientError) as exc_info:
            OracleConnectionPool.crear_pool(config_valida)

        assert "crear pool" in str(exc_info.value).lower()


class TestOracleConnectionPoolAdquirir:
    """Pruebas para OracleConnectionPool.adquirir()."""

    def test_adquirir_retorna_conexion(self, config_valida: Config) -> None:
        """
        Verifica que adquirir() retorna una conexión del pool.
        """
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_pool.acquire.return_value = mock_conn

        pool_wrapper = OracleConnectionPool(mock_pool)
        conn = pool_wrapper.adquirir()

        mock_pool.acquire.assert_called_once()
        assert conn is mock_conn

    def test_adquirir_levanta_pool_exhaustion_when_dpy4005(
        self, config_valida: Config
    ) -> None:
        """
        Verifica que adquirir() lanza PoolExhaustionError cuando
        oracledb lanza DatabaseError con código 4005 (DPY-4005).
        """
        import oracledb
        mock_pool = MagicMock()
        mock_error = oracledb.DatabaseError("Pool exhausted")
        mock_error.args = [MagicMock(code=4005)]
        mock_pool.acquire.side_effect = mock_error

        pool_wrapper = OracleConnectionPool(mock_pool)

        with pytest.raises(PoolExhaustionError) as exc_info:
            pool_wrapper.adquirir()

        assert "DPY-4005" in str(exc_info.value)
        assert "agotado" in str(exc_info.value).lower()

    def test_adquirir_levanta_transient_error_otros_codigos(
        self, config_valida: Config
    ) -> None:
        """
        Verifica que adquirir() lanza TransientError para otros códigos
        de error de oracledb.
        """
        import oracledb
        mock_pool = MagicMock()
        mock_error = oracledb.DatabaseError("Error transitorio")
        mock_error.args = [MagicMock(code=12541)]
        mock_pool.acquire.side_effect = mock_error

        pool_wrapper = OracleConnectionPool(mock_pool)

        with pytest.raises(TransientError) as exc_info:
            pool_wrapper.adquirir()

        assert "transitorio" in str(exc_info.value).lower()


class TestOracleConnectionPoolLiberar:
    """Pruebas para OracleConnectionPool.liberar()."""

    def test_liberar_llama_release(self, config_valida: Config) -> None:
        """
        Verifica que liberar() llama a pool.release() con la conexión.
        """
        mock_pool = MagicMock()
        mock_conn = MagicMock()

        pool_wrapper = OracleConnectionPool(mock_pool)
        pool_wrapper.liberar(mock_conn)

        mock_pool.release.assert_called_once_with(mock_conn)

    def test_liberar_conexion_none_no_falla(self, config_valida: Config) -> None:
        """
        Verifica que liberar(None) no lanza excepción.
        """
        mock_pool = MagicMock()
        pool_wrapper = OracleConnectionPool(mock_pool)
        pool_wrapper.liberar(None)  # No debe lanzar
        mock_pool.release.assert_not_called()

    def test_liberar_con_excepcion_no_propaga(self, config_valida: Config) -> None:
        """
        Verifica que liberar() atrapa y silencia excepciones de release().
        """
        mock_pool = MagicMock()
        mock_pool.release.side_effect = Exception("Error al liberar")
        mock_conn = MagicMock()

        pool_wrapper = OracleConnectionPool(mock_pool)
        pool_wrapper.liberar(mock_conn)  # No debe lanzar


class TestOracleConnectionPoolCerrar:
    """Pruebas para OracleConnectionPool.cerrar()."""

    def test_cerrar_pool_llama_close(self, config_valida: Config) -> None:
        """
        Verifica que cerrar() llama a pool.close().
        """
        mock_pool = MagicMock()
        pool_wrapper = OracleConnectionPool(mock_pool)
        pool_wrapper.cerrar()
        mock_pool.close.assert_called_once()

    def test_cerrar_con_excepcion_no_propaga(self, config_valida: Config) -> None:
        """
        Verifica que cerrar() atrapa y silencia excepciones de close().
        """
        mock_pool = MagicMock()
        mock_pool.close.side_effect = Exception("Error al cerrar pool")
        pool_wrapper = OracleConnectionPool(mock_pool)
        pool_wrapper.cerrar()  # No debe lanzar


class TestOracleConnectionPoolPropiedades:
    """Pruebas para propiedades busy y max."""

    def test_busy_retorna_pool_busy(self, config_valida: Config) -> None:
        """
        Verifica que la propiedad busy delega al pool subyacente.
        """
        mock_pool = MagicMock()
        mock_pool.busy = 3
        pool_wrapper = OracleConnectionPool(mock_pool)
        assert pool_wrapper.busy == 3

    def test_max_retorna_pool_max(self, config_valida: Config) -> None:
        """
        Verifica que la propiedad max delega al pool subyacente.
        """
        mock_pool = MagicMock()
        mock_pool.max = 10
        pool_wrapper = OracleConnectionPool(mock_pool)
        assert pool_wrapper.max == 10


class TestBenchmarkSinPool:
    """Pruebas para benchmark_sin_pool() (función pura)."""

    @patch("demo_conectividad.pool.oracledb.connect")
    def test_benchmark_sin_pool_retorna_metricas(
        self, mock_connect: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica que benchmark_sin_pool() retorna dict con tiempo_total_ms,
        latencia_promedio_ms y latencias_ms.
        """
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_conn.cursor.return_value = mock_cur
        mock_connect.return_value = mock_conn

        resultado = benchmark_sin_pool(config_valida, iteraciones=3)

        assert "tiempo_total_ms" in resultado
        assert "latencia_promedio_ms" in resultado
        assert "latencias_ms" in resultado
        assert isinstance(resultado["latencias_ms"], list)
        assert len(resultado["latencias_ms"]) == 3
        assert mock_connect.call_count == 3
        assert mock_conn.close.call_count == 3


class TestBenchmarkConPool:
    """Pruebas para benchmark_con_pool() (función pura)."""

    def test_benchmark_con_pool_retorna_metricas(
        self, config_valida: Config
    ) -> None:
        """
        Verifica que benchmark_con_pool() usa pool.adquirir/liberar
        y retorna métricas correctas.
        """
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_conn.cursor.return_value = mock_cur
        # El wrapper llama a self._pool.acquire() y self._pool.release()
        mock_pool.acquire.return_value = mock_conn

        pool_wrapper = OracleConnectionPool(mock_pool)

        resultado = benchmark_con_pool(config_valida, iteraciones=3, pool=pool_wrapper)

        assert "tiempo_total_ms" in resultado
        assert "latencia_promedio_ms" in resultado
        assert "latencias_ms" in resultado
        assert len(resultado["latencias_ms"]) == 3
        assert mock_pool.acquire.call_count == 3
        assert mock_pool.release.call_count == 3


class TestSimularFuga:
    """Pruebas para simular_fuga()."""

    @patch("demo_conectividad.pool.OracleConnectionPool.crear_pool")
    @patch("demo_conectividad.pool.time.sleep")
    def test_simular_fuga_retorna_excepcion_pool_exhaustion(
        self, mock_sleep: MagicMock, mock_crear_pool: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica que simular_fuga() retorna excepcion_capturada con
        PoolExhaustionError cuando la (max+1)-ésima adquisición falla.
        """
        mock_pool = MagicMock()
        mock_conn = MagicMock()

        # Primeras 3 adquisiciones OK, 4ª lanza PoolExhaustionError
        mock_pool.adquirir.side_effect = [
            mock_conn, mock_conn, mock_conn,
            PoolExhaustionError("Pool agotado (DPY-4005)")
        ]
        mock_pool.busy = 3
        mock_pool.max = 3
        mock_crear_pool.return_value = mock_pool

        resultado = simular_fuga(
            config=config_valida,
            max_conexiones=3,
            duracion_espera_segundos=0
        )

        assert resultado["excepcion_capturada"] is not None
        assert resultado["excepcion_capturada"]["tipo"] == "PoolExhaustionError"
        assert resultado["excepcion_capturada"]["diagnostico"] == "Pool Exhaustion (Agotamiento total)"
        assert resultado["conexiones_retenidas"] == 3
        assert resultado["busy_final"] == 3
        assert resultado["max"] == 3

        # Verificar que se liberaron las conexiones fugadas en finally
        assert mock_pool.liberar.call_count == 3
        mock_pool.cerrar.assert_called_once()

    @patch("demo_conectividad.pool.OracleConnectionPool.crear_pool")
    @patch("demo_conectividad.pool.time.sleep")
    def test_simular_fuga_exito_inesperado_si_no_falla(
        self, mock_sleep: MagicMock, mock_crear_pool: MagicMock, config_valida: Config
    ) -> None:
        """
        Verifica comportamiento cuando la (max+1)-ésima adquisición
        inesperadamente tiene éxito.
        """
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_pool.adquirir.return_value = mock_conn
        mock_pool.busy = 3
        mock_pool.max = 3
        mock_crear_pool.return_value = mock_pool

        resultado = simular_fuga(
            config=config_valida,
            max_conexiones=3,
            duracion_espera_segundos=0
        )

        # La 4ta petición no debería fallar
        peticion_4 = resultado["peticiones"][3]
        assert peticion_4["estado"] == "inesperado_exito"


class TestObtenerInfoPool:
    """Pruebas para obtener_info_pool()."""

    def test_obtener_info_pool_retorna_estado(self, config_valida: Config) -> None:
        """
        Verifica que obtener_info_pool() retorna dict con busy, max, libres.
        """
        mock_pool = MagicMock()
        mock_pool.busy = 2
        mock_pool.max = 5

        pool_wrapper = OracleConnectionPool(mock_pool)
        info = obtener_info_pool(pool_wrapper)

        assert info == {"busy": 2, "max": 5, "libres": 3}