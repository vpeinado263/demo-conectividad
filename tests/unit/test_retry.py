"""
Pruebas unitarias para retry.py (sin Oracle).

Verifica retry_transitorio() y retry_transitorio_decorator().
"""

import time
from unittest.mock import MagicMock, patch

import pytest

from demo_conectividad.retry import (
    retry_transitorio,
    retry_transitorio_decorator,
)
from demo_conectividad.exceptions import PoolExhaustionError, TransientError


class TestRetryTransitorio:
    """Pruebas para retry_transitorio()."""

    def test_retry_transitorio_exito_primer_intento(self) -> None:
        """
        Verifica que retry_transitorio retorna el resultado si la función
        tiene éxito en el primer intento.
        """
        mock_func = MagicMock(return_value="resultado_ok")

        resultado = retry_transitorio(mock_func, max_intentos=3)

        assert resultado == "resultado_ok"
        assert mock_func.call_count == 1

    def test_retry_transitorio_reintenta_despues_transient_error(self) -> None:
        """
        Verifica que retry_transitorio reintenta después de TransientError
        y tiene éxito en el tercer intento.
        """
        mock_func = MagicMock(
            side_effect=[
                TransientError("Fallo 1"),
                TransientError("Fallo 2"),
                "exito",
            ]
        )

        with patch("demo_conectividad.retry.time.sleep") as mock_sleep:
            resultado = retry_transitorio(mock_func, max_intentos=3, backoff_base=0.01)

        assert resultado == "exito"
        assert mock_func.call_count == 3
        # Debe haber dormido 2 veces (entre intentos 1-2 y 2-3)
        assert mock_sleep.call_count == 2
        # Backoff: 0.01 * 2^0 = 0.01, 0.01 * 2^1 = 0.02
        mock_sleep.assert_any_call(0.01)
        mock_sleep.assert_any_call(0.02)

    def test_retry_transitorio_no_reintenta_pool_exhaustion(self) -> None:
        """
        Verifica que retry_transitorio NO reintenta PoolExhaustionError
        (lanza inmediatamente).
        """
        mock_func = MagicMock(side_effect=PoolExhaustionError("Pool agotado"))

        with pytest.raises(PoolExhaustionError):
            retry_transitorio(mock_func, max_intentos=3)

        assert mock_func.call_count == 1  # Solo un intento

    def test_retry_transitorio_agota_intentos(self) -> None:
        """
        Verifica que retry_transitorio lanza la última excepción
        si se agotan los intentos.
        """
        mock_func = MagicMock(side_effect=TransientError("Siempre falla"))

        with pytest.raises(TransientError) as exc_info:
            retry_transitorio(mock_func, max_intentos=3, backoff_base=0.01)

        assert "Siempre falla" in str(exc_info.value)
        assert mock_func.call_count == 3

    def test_retry_transitorio_no_reintenta_otras_excepciones(self) -> None:
        """
        Verifica que retry_transitorio NO reintenta excepciones
        que no están en excepciones_reintentables.
        """
        mock_func = MagicMock(side_effect=ValueError("Error no reintentable"))

        with pytest.raises(ValueError):
            retry_transitorio(mock_func, max_intentos=3)

        assert mock_func.call_count == 1

    def test_retry_transitorio_pasa_args_kwargs(self) -> None:
        """
        Verifica que retry_transitorio pasa correctamente args y kwargs
        a la función.
        """
        mock_func = MagicMock(return_value="ok")

        retry_transitorio(mock_func, "arg1", "arg2", kw1="val1", kw2="val2", max_intentos=1)

        mock_func.assert_called_once_with("arg1", "arg2", kw1="val1", kw2="val2")

    def test_retry_transitorio_backoff_exponencial(self) -> None:
        """
        Verifica que el backoff es exponencial: base * 2^(intento-1).
        """
        mock_func = MagicMock(side_effect=TransientError("Fallo"))

        with patch("demo_conectividad.retry.time.sleep") as mock_sleep:
            try:
                retry_transitorio(mock_func, max_intentos=4, backoff_base=1.0)
            except TransientError:
                pass

        # Esperas: 1*2^0=1, 1*2^1=2, 1*2^2=4
        expected_calls = [1.0, 2.0, 4.0]
        actual_calls = [call[0][0] for call in mock_sleep.call_args_list]
        assert actual_calls == expected_calls


class TestRetryTransitorioDecorator:
    """Pruebas para retry_transitorio_decorator()."""

    def test_decorador_retry_transitorio_exito(self) -> None:
        """
        Verifica que el decorador aplica reintentos correctamente
        a una función decorada.
        """
        call_count = 0

        @retry_transitorio_decorator(max_intentos=3, backoff_base=0.01)
        def funcion_que_falla_dos_veces():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise TransientError(f"Fallo {call_count}")
            return "exito"

        with patch("demo_conectividad.retry.time.sleep"):
            resultado = funcion_que_falla_dos_veces()

        assert resultado == "exito"
        assert call_count == 3

    def test_decorador_retry_transitorio_propaga_pool_exhaustion(self) -> None:
        """
        Verifica que el decorador propaga PoolExhaustionError inmediatamente.
        """
        @retry_transitorio_decorator(max_intentos=3)
        def funcion_pool_exhaustion():
            raise PoolExhaustionError("Pool agotado")

        with pytest.raises(PoolExhaustionError):
            funcion_pool_exhaustion()

    def test_decorador_retry_transitorio_preserva_metadata(self) -> None:
        """
        Verifica que el decorador preserva __name__, __doc__, etc.
        """
        @retry_transitorio_decorator(max_intentos=2)
        def mi_funcion():
            """Docstring original."""
            return 42

        assert mi_funcion.__name__ == "mi_funcion"
        assert mi_funcion.__doc__ == "Docstring original."

    def test_decorador_con_parametros_personalizados(self) -> None:
        """
        Verifica que el decorador acepta parámetros personalizados
        (max_intentos, backoff_base, excepciones_reintentables).
        """
        call_count = 0

        @retry_transitorio_decorator(max_intentos=2, backoff_base=0.01)
        def funcion_con_parametros():
            nonlocal call_count
            call_count += 1
            raise TransientError("Fallo")

        with patch("demo_conectividad.retry.time.sleep"):
            with pytest.raises(TransientError):
                funcion_con_parametros()

        assert call_count == 2

    def test_decorador_excepciones_reintentables_personalizadas(self) -> None:
        """
        Verifica que el decorador acepta excepciones_reintentables personalizadas.
        """
        class MiExcepcion(Exception):
            pass

        call_count = 0

        @retry_transitorio_decorator(
            max_intentos=2,
            backoff_base=0.01,
            excepciones_reintentables=(MiExcepcion,)
        )
        def funcion_excepcion_personalizada():
            nonlocal call_count
            call_count += 1
            raise MiExcepcion("Fallo personalizado")

        with patch("demo_conectividad.retry.time.sleep"):
            with pytest.raises(MiExcepcion):
                funcion_excepcion_personalizada()

        assert call_count == 2