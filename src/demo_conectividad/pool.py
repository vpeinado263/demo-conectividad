"""
Wrapper de Connection Pool para Oracle Database.

Encapsula oracledb.create_pool y operaciones de acquire/release,
exponiendo propiedades de estado (busy, max) y funciones puras
para benchmark y simulación de fuga de conexiones.
"""

import time
import oracledb
from typing import Dict, Any, List, Tuple

from .config import Config
from .exceptions import TransientError, PoolExhaustionError


class OracleConnectionPool:
    """
    Wrapper para connection pool de Oracle Database.
    
    Proporciona interfaz simplificada para crear pools, adquirir
    y liberar conexiones, y consultar estado del pool.
    """
    
    def __init__(self, pool: oracledb.ConnectionPool):
        self._pool = pool
    
    @property
    def busy(self) -> int:
        """Número de conexiones actualmente en uso (prestadas)."""
        return self._pool.busy
    
    @property
    def max(self) -> int:
        """Límite máximo de conexiones del pool."""
        return self._pool.max
    
    @property
    def pool(self) -> oracledb.ConnectionPool:
        """Acceso al pool subyacente de oracledb."""
        return self._pool
    
    @classmethod
    def crear_pool(
        cls,
        config: Config,
        min_conexiones: int = 2,
        max_conexiones: int = 5,
        incremento: int = 1,
        getmode: int = oracledb.POOL_GETMODE_WAIT,
        wait_timeout: int = 0
    ) -> "OracleConnectionPool":
        """
        Crea un nuevo connection pool.
        
        Args:
            config: Configuración validada con credenciales y DSN.
            min_conexiones: Conexiones mínimas al iniciar.
            max_conexiones: Límite máximo de conexiones.
            incremento: Cuántas conexiones agregar cuando se agoten.
            getmode: Modo de espera (POOL_GETMODE_WAIT, POOL_GETMODE_TIMEDWAIT, etc.)
            wait_timeout: Timeout en ms para POOL_GETMODE_TIMEDWAIT.
        
        Retorna:
            OracleConnectionPool: Wrapper del pool creado.
        
        Lanza:
            TransientError: Si falla la creación del pool.
        """
        try:
            pool = oracledb.create_pool(
                user=config.user,
                password=config.password,
                dsn=config.dsn,
                min=min_conexiones,
                max=max_conexiones,
                increment=incremento,
                getmode=getmode,
                wait_timeout=wait_timeout
            )
            return cls(pool)
        except oracledb.DatabaseError as e:
            raise TransientError(f"Error al crear pool: {e}") from e
        except Exception as e:
            raise TransientError(f"Error inesperado al crear pool: {e}") from e
    
    def adquirir(self) -> oracledb.Connection:
        """
        Adquiere una conexión del pool.
        
        Retorna:
            oracledb.Connection: Conexión prestada del pool.
        
        Lanza:
            PoolExhaustionError: Si el pool está agotado (DPY-4005).
            TransientError: Para otros errores transitorios.
        """
        try:
            return self._pool.acquire()
        except oracledb.DatabaseError as e:
            error_code = e.args[0].code if e.args else None
            if error_code == 4005:  # DPY-4005: pool exhausted
                raise PoolExhaustionError(f"Pool agotado (DPY-4005): {e}") from e
            raise TransientError(f"Error transitorio al adquirir conexión: {e}") from e
        except Exception as e:
            raise TransientError(f"Error inesperado al adquirir conexión: {e}") from e
    
    def liberar(self, conn: oracledb.Connection) -> None:
        """
        Devuelve una conexión al pool.
        
        Args:
            conn: Conexión a devolver.
        """
        if conn is not None:
            try:
                self._pool.release(conn)
            except Exception:
                pass  # Best effort cleanup
    
    def cerrar(self) -> None:
        """Cierra el pool y todas sus conexiones."""
        try:
            self._pool.close()
        except Exception:
            pass  # Best effort cleanup


# =============================================================================
# FUNCIONES PURAS PARA CASOS DE PRUEBA (SIN PRINTS)
# =============================================================================

def benchmark_sin_pool(config: Config, iteraciones: int) -> Dict[str, Any]:
    """
    Ejecuta benchmark sin connection pool (conexiones dedicadas).
    
    Args:
        config: Configuración validada.
        iteraciones: Número de consultas a ejecutar.
    
    Retorna:
        Dict con 'tiempo_total_ms', 'latencia_promedio_ms', 'latencias_ms' (lista).
    """
    latencias = []
    t0 = time.perf_counter()
    
    for _ in range(iteraciones):
        t_req_start = time.perf_counter()
        conn = oracledb.connect(**config.connect_params)
        cur = conn.cursor()
        cur.execute("SELECT SYSDATE FROM DUAL")
        cur.fetchall()
        cur.close()
        conn.close()
        t_req = (time.perf_counter() - t_req_start) * 1000
        latencias.append(t_req)
    
    tiempo_total = (time.perf_counter() - t0) * 1000
    return {
        "tiempo_total_ms": tiempo_total,
        "latencia_promedio_ms": sum(latencias) / len(latencias) if latencias else 0,
        "latencias_ms": latencias
    }


def benchmark_con_pool(config: Config, iteraciones: int, pool: OracleConnectionPool) -> Dict[str, Any]:
    """
    Ejecuta benchmark con connection pool (conexiones reutilizadas).
    
    Args:
        config: Configuración validada.
        iteraciones: Número de consultas a ejecutar.
        pool: Pool ya creado y listo para usar.
    
    Retorna:
        Dict con 'tiempo_total_ms', 'latencia_promedio_ms', 'latencias_ms' (lista).
    """
    latencias = []
    t0 = time.perf_counter()
    
    for _ in range(iteraciones):
        t_req_start = time.perf_counter()
        conn = pool.adquirir()
        cur = conn.cursor()
        cur.execute("SELECT SYSDATE FROM DUAL")
        cur.fetchall()
        cur.close()
        pool.liberar(conn)
        t_req = (time.perf_counter() - t_req_start) * 1000
        latencias.append(t_req)
    
    tiempo_total = (time.perf_counter() - t0) * 1000
    return {
        "tiempo_total_ms": tiempo_total,
        "latencia_promedio_ms": sum(latencias) / len(latencias) if latencias else 0,
        "latencias_ms": latencias
    }


def simular_fuga(
    config: Config,
    max_conexiones: int = 3,
    duracion_espera_segundos: int = 15,
    getmode: int = oracledb.POOL_GETMODE_TIMEDWAIT,
    wait_timeout: int = 2000
) -> Dict[str, Any]:
    """
    Simula una fuga de conexiones hasta agotar el pool.
    
    Args:
        config: Configuración validada.
        max_conexiones: Límite máximo del pool (min=max).
        duracion_espera_segundos: Segundos para mantener la fuga.
        getmode: Modo de espera del pool.
        wait_timeout: Timeout en ms para acquire.
    
    Retorna:
        Dict con resultados de la simulación.
    """
    pool = OracleConnectionPool.crear_pool(
        config=config,
        min_conexiones=max_conexiones,
        max_conexiones=max_conexiones,
        incremento=1,
        getmode=getmode,
        wait_timeout=wait_timeout
    )
    
    conexiones_fugadas = []
    resultados_peticiones = []
    
    try:
        # Peticiones 1..max_conexiones: cada una retiene su conexión
        for i in range(1, max_conexiones + 1):
            conn = pool.adquirir()
            cur = conn.cursor()
            cur.execute(f"SELECT 'Sesion Fugada #{i}' FROM DUAL")
            cur.fetchone()
            cur.close()
            conexiones_fugadas.append(conn)
            
            resultados_peticiones.append({
                "peticion": i,
                "estado": "fugada",
                "busy": pool.busy,
                "max": pool.max,
                "libres": pool.max - pool.busy
            })
        
        # Petición max_conexiones + 1: debe fallar por pool agotado
        t_start = time.perf_counter()
        excepcion_capturada = None
        try:
            conn_extra = pool.adquirir()
            pool.liberar(conn_extra)
            resultados_peticiones.append({
                "peticion": max_conexiones + 1,
                "estado": "inesperado_exito",
                "busy": pool.busy,
                "max": pool.max
            })
        except PoolExhaustionError as e:
            t_fail = (time.perf_counter() - t_start) * 1000
            excepcion_capturada = {
                "tipo": type(e).__name__,
                "mensaje": str(e),
                "tiempo_fallo_ms": t_fail,
                "diagnostico": "Pool Exhaustion (Agotamiento total)"
            }
            resultados_peticiones.append({
                "peticion": max_conexiones + 1,
                "estado": "fallo_pool_exhaustion",
                "tiempo_fallo_ms": t_fail,
                "excepcion": excepcion_capturada
            })
        except Exception as e:
            t_fail = (time.perf_counter() - t_start) * 1000
            excepcion_capturada = {
                "tipo": type(e).__name__,
                "mensaje": str(e),
                "tiempo_fallo_ms": t_fail,
                "diagnostico": "Error inesperado"
            }
            resultados_peticiones.append({
                "peticion": max_conexiones + 1,
                "estado": "fallo_inesperado",
                "tiempo_fallo_ms": t_fail,
                "excepcion": excepcion_capturada
            })
        
        # Mantener fuga por duración especificada
        time.sleep(duracion_espera_segundos)
        
        return {
            "conexiones_retenidas": len(conexiones_fugadas),
            "busy_final": pool.busy,
            "max": pool.max,
            "excepcion_capturada": excepcion_capturada,
            "peticiones": resultados_peticiones
        }
    
    finally:
        # Limpieza: liberar conexiones fugadas
        for conn in conexiones_fugadas:
            try:
                pool.liberar(conn)
            except Exception:
                pass
        pool.cerrar()


def obtener_info_pool(pool: OracleConnectionPool) -> Dict[str, int]:
    """
    Retorna estado actual del pool.
    
    Retorna:
        Dict con 'busy', 'max', 'libres'.
    """
    return {
        "busy": pool.busy,
        "max": pool.max,
        "libres": pool.max - pool.busy
    }