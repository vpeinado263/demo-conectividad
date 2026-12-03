"""
Utilidad de reintentos con backoff exponencial para operaciones transitorias.

Proporciona función y decorador para reintentar operaciones que fallen
con TransientError, respetando PoolExhaustionError como no reintentable.
"""

import time
import functools
from typing import Callable, Any, Tuple, Type

from .exceptions import TransientError, PoolExhaustionError


def retry_transitorio(
    func: Callable,
    *args,
    max_intentos: int = 3,
    backoff_base: float = 1.0,
    excepciones_reintentables: Tuple[Type[Exception], ...] = (TransientError,),
    **kwargs
) -> Any:
    """
    Ejecuta una función con reintentos ante excepciones transitorias.
    
    Args:
        func: Función a ejecutar.
        *args: Argumentos posicionales para func.
        max_intentos: Número máximo de intentos (default: 3).
        backoff_base: Base del backoff exponencial en segundos (default: 1.0).
        excepciones_reintentables: Tupla de tipos de excepción a reintentar.
        **kwargs: Argumentos nombrados para func.
    
    Retorna:
        Resultado de func si tiene éxito.
    
    Lanza:
        PoolExhaustionError: Inmediatamente, sin reintentar.
        Última excepción reintentable: Si se agotan los intentos.
        Cualquier otra excepción: Inmediatamente.
    """
    ultimo_error = None
    
    for intento in range(1, max_intentos + 1):
        try:
            return func(*args, **kwargs)
        except PoolExhaustionError:
            # NO reintentar agotamiento de pool
            raise
        except excepciones_reintentables as e:
            ultimo_error = e
            if intento < max_intentos:
                wait_time = backoff_base * (2 ** (intento - 1))
                time.sleep(wait_time)
            continue
        except Exception:
            # Cualquier otra excepción: no reintentar
            raise
    
    # Agotados los intentos
    raise ultimo_error


def retry_transitorio_decorator(
    max_intentos: int = 3,
    backoff_base: float = 1.0,
    excepciones_reintentables: Tuple[Type[Exception], ...] = (TransientError,)
):
    """
    Decorador para aplicar reintentos transitorios a una función.
    
    Uso:
        @retry_transitorio_decorator(max_intentos=3)
        def mi_funcion():
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            return retry_transitorio(
                func,
                *args,
                max_intentos=max_intentos,
                backoff_base=backoff_base,
                excepciones_reintentables=excepciones_reintentables,
                **kwargs
            )
        return wrapper
    return decorator