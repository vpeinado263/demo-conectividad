"""
Casos de prueba como clases puras (lógica sin I/O de consola).

Cada caso encapsula un escenario de demostración y retorna resultados
estructurados (dicts), sin prints ni input. La capa CLI se encarga
de la presentación.
"""

from dataclasses import dataclass
from typing import Dict, Any, List

from .config import Config
from .connection import OracleConnection
from .pool import (
    OracleConnectionPool,
    benchmark_sin_pool,
    benchmark_con_pool,
    simular_fuga,
    obtener_info_pool
)
from .exceptions import TransientError, ConfigError


@dataclass
class ResultadoBenchmark:
    """Resultado estructurado del benchmark."""
    tiempo_total_no_pool_ms: float
    latencia_promedio_no_pool_ms: float
    tiempo_total_pool_ms: float
    latencia_promedio_pool_ms: float
    aceleracion: float
    ahorro_ms: float
    latencias_no_pool_ms: List[float]
    latencias_pool_ms: List[float]


class BenchmarkCase:
    """Caso de prueba: Benchmark de rendimiento Sin Pool vs Con Pool."""
    
    def __init__(self, config: Config):
        self.config = config
    
    def ejecutar(self, iteraciones: int = 30) -> ResultadoBenchmark:
        """
        Ejecuta el benchmark completo.
        
        Args:
            iteraciones: Número de consultas por fase.
        
        Retorna:
            ResultadoBenchmark con todas las métricas.
        
        Lanza:
            TransientError: Si falla la conexión o el pool.
            ConfigError: Si la configuración es inválida.
        """
        # Fase 1: Sin pool
        resultado_no_pool = benchmark_sin_pool(self.config, iteraciones)
        
        # Fase 2: Con pool
        pool = OracleConnectionPool.crear_pool(
            config=self.config,
            min_conexiones=2,
            max_conexiones=5,
            incremento=1
        )
        try:
            resultado_pool = benchmark_con_pool(self.config, iteraciones, pool)
        finally:
            pool.cerrar()
        
        # Calcular métricas comparativas
        t_no_pool = resultado_no_pool["tiempo_total_ms"]
        t_pool = resultado_pool["tiempo_total_ms"]
        aceleracion = t_no_pool / t_pool if t_pool > 0 else 1.0
        ahorro = t_no_pool - t_pool
        
        return ResultadoBenchmark(
            tiempo_total_no_pool_ms=t_no_pool,
            latencia_promedio_no_pool_ms=resultado_no_pool["latencia_promedio_ms"],
            tiempo_total_pool_ms=t_pool,
            latencia_promedio_pool_ms=resultado_pool["latencia_promedio_ms"],
            aceleracion=aceleracion,
            ahorro_ms=ahorro,
            latencias_no_pool_ms=resultado_no_pool["latencias_ms"],
            latencias_pool_ms=resultado_pool["latencias_ms"]
        )


@dataclass
class ResultadoLeak:
    """Resultado estructurado de la simulación de fuga."""
    conexiones_retenidas: int
    busy_final: int
    max_conexiones: int
    excepcion_capturada: Dict[str, Any] | None
    peticiones: List[Dict[str, Any]]
    tiempo_fallo_ms: float | None


class LeakCase:
    """Caso de prueba: Simulación de fuga de conexiones (Connection Leak)."""
    
    def __init__(self, config: Config):
        self.config = config
    
    def ejecutar(
        self,
        max_conexiones: int = 3,
        duracion_espera_segundos: int = 15
    ) -> ResultadoLeak:
        """
        Ejecuta la simulación de fuga de conexiones.
        
        Args:
            max_conexiones: Límite del pool (min=max).
            duracion_espera_segundos: Segundos manteniendo la fuga.
        
        Retorna:
            ResultadoLeak con detalles de la simulación.
        """
        resultado = simular_fuga(
            config=self.config,
            max_conexiones=max_conexiones,
            duracion_espera_segundos=duracion_espera_segundos
        )
        
        excepcion = resultado.get("excepcion_capturada")
        tiempo_fallo = excepcion.get("tiempo_fallo_ms") if excepcion else None
        
        return ResultadoLeak(
            conexiones_retenidas=resultado["conexiones_retenidas"],
            busy_final=resultado["busy_final"],
            max_conexiones=resultado["max"],
            excepcion_capturada=excepcion,
            peticiones=resultado["peticiones"],
            tiempo_fallo_ms=tiempo_fallo
        )


@dataclass
class ResultadoSeguridad:
    """Resultado estructurado de la demostración de seguridad."""
    user: str | None
    password_masked: str
    dsn: str


class SecurityCase:
    """Caso de prueba: Demostración de seguridad (Hardcoding vs Variables de Entorno)."""
    
    def __init__(self, config: Config):
        self.config = config
    
    def ejecutar(self) -> ResultadoSeguridad:
        """
        Retorna los valores de configuración con password enmascarado.
        
        Retorna:
            ResultadoSeguridad con credenciales (password oculto).
        """
        pwd = self.config.password or ""
        return ResultadoSeguridad(
            user=self.config.user,
            password_masked="*" * len(pwd),
            dsn=self.config.dsn
        )


@dataclass
class ResultadoDiagnostico:
    """Resultado estructurado del diagnóstico forense."""
    sesiones: List[Dict[str, Any]]
    banners: List[str]


class DiagnosticoCase:
    """Caso de prueba: Diagnóstico forense en V$SESSION y V$PROCESS."""
    
    def __init__(self, config: Config):
        self.config = config
    
    def ejecutar(self) -> ResultadoDiagnostico:
        """
        Ejecuta diagnóstico completo de sesiones y transporte.
        
        Retorna:
            ResultadoDiagnostico con sesiones y banners.
        
        Lanza:
            TransientError: Si falla la conexión o consultas.
        """
        resultado = OracleConnection.ejecutar_diagnostico(self.config)
        return ResultadoDiagnostico(
            sesiones=resultado["sesiones"],
            banners=resultado["banners"]
        )