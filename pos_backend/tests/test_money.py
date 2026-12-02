"""`money()` — redondeo a centavos sin cero negativo.

`round(-1e-16, 2)` devuelve **-0.0**, que se imprime "-0.00" en el ticket y se
serializa como string si llega a un campo Decimal. `money()` lo normaliza.
"""

import math
from decimal import Decimal

import pytest

from app.services.money import money


class TestMoney:
    @pytest.mark.parametrize("value", [
        -0.0, 0.0, -1e-16, -0.001, Decimal("-0.0"), Decimal("-0.004"), "-0.0", "", None,
    ])
    def test_anything_that_is_zero_becomes_positive_zero(self, value):
        result = money(value)
        assert result == 0.0
        assert math.copysign(1.0, result) == 1.0, "quedó un cero negativo"

    @pytest.mark.parametrize("value", [
        10.005, 10.006, -50.0, 1234.565, Decimal("7.125"), -12.345, "0.01", 0.02,
    ])
    def test_rounding_semantics_are_unchanged(self, value):
        """money() NO cambia el redondeo vigente: solo normaliza el signo del cero.

        Esta es la garantía importante para producción: los montos que ya se
        calculaban con `round()` siguen dando exactamente lo mismo.
        """
        expected = round(float(value), 2)
        assert money(value) == expected

    def test_negative_values_keep_their_sign(self):
        assert money(-50.0) == -50.0
        assert math.copysign(1.0, money(-50.0)) == -1.0

    def test_garbage_does_not_explode(self):
        assert money("no-es-un-numero") == 0.0
