"""El middleware de Decimales también debe convertir los negativos.

`_DECIMAL_RE` no aceptaba el signo menos, así que un saldo de -0.0 se quedaba
como el string `"-0.0"`. El POS hace `.toFixed()` sobre esos valores y la
pantalla del resumen de turno se rompía (bug 2026-12-01, usuario `mrobles`).

Estos tests fijan dos cosas:
  1. los negativos SÍ se convierten;
  2. nada que no sea un decimal (códigos, placas, fechas, identificaciones)
     se toca — ese es el riesgo real de tocar una regex compartida.
"""

import pytest

from app.main import _fix_decimal_strings


def fix(text: str) -> str:
    return _fix_decimal_strings(text.encode()).decode()


class TestConvertsDecimals:
    @pytest.mark.parametrize("raw,expected", [
        ('{"v":"12.34"}', '{"v":12.34}'),
        ('{"v":"0.00"}', '{"v":0.00}'),
        ('{"v":"1234.5"}', '{"v":1234.5}'),
        ('{"v":"-0.0"}', '{"v":-0.0}'),
        ('{"v":"-0.00"}', '{"v":-0.00}'),
        ('{"v":"-50.00"}', '{"v":-50.00}'),
        ('{"v":"-1234.56"}', '{"v":-1234.56}'),
    ])
    def test_decimal_strings_become_numbers(self, raw, expected):
        assert fix(raw) == expected

    def test_already_numeric_is_untouched(self):
        raw = '{"v":-0.0,"w":12.34}'
        assert fix(raw) == raw


class TestLeavesEverythingElseAlone:
    """Formatos reales del dominio — el `-?` no debe tocarlos."""

    @pytest.mark.parametrize("raw", [
        '{"code":"CAJ000001"}',            # métodos de pago
        '{"code":"INV000007"}',            # productos
        '{"code":"001"}',                  # cero inicial: NO es un decimal
        '{"code":"-001"}',                 # sin punto decimal
        '{"order_id":"OV-20260617140847-689"}',
        '{"plate":"PXZ0853"}',
        '{"access_key":"17062026010190379760"}',
        '{"id_number":"1103875439"}',
        '{"opened_at":"2026-12-01T15:34:51-05:00"}',
        '{"name":"-TANQUE 1"}',
        '{"n":"5"}',                       # entero entre comillas: no se toca
    ])
    def test_non_decimal_strings_survive(self, raw):
        assert fix(raw) == raw

    def test_only_the_closing_quote_is_considered(self):
        # "-12.3" dentro de un texto más largo no debe convertirse
        raw = '{"note":"saldo -12.34 en caja"}'
        assert fix(raw) == raw
