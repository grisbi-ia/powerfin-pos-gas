"""Referencia del pago (cuenta + número de cheque) — límite de 100 caracteres.

`dispatch_payments.reference_code` es `varchar(100)`. Antes no había validación
ni `maxlength` en la UI: un texto más largo llegaba a PostgreSQL y el cobro
reventaba con un 500 *después* de haber despachado el combustible. El límite se
fija en el esquema (422 con mensaje claro) y en los dos formularios del POS.
"""

import pytest
from pydantic import ValidationError

from app.schemas import CollectDispatchRequest, PaymentItemRequest

# Caso real: cuenta corriente + número de cheque + banco.
CHEQUE_REF = "CTA CTE 001234567890 BANCO PICHINCHA - CHQ 00012345"


def _collect(reference_code: str) -> CollectDispatchRequest:
    return CollectDispatchRequest(
        collected_by_shift_id=1,
        payment_method_id=9,
        collected_amount="10.00",
        reference_code=reference_code,
    )


class TestReferenceLength:
    def test_realistic_cheque_reference_fits(self):
        assert len(CHEQUE_REF) <= 100
        assert _collect(CHEQUE_REF).reference_code == CHEQUE_REF

    def test_exactly_100_is_accepted(self):
        ref = "A" * 100
        assert _collect(ref).reference_code == ref

    def test_101_is_rejected_with_a_clear_error(self):
        with pytest.raises(ValidationError) as exc:
            _collect("A" * 101)
        assert "reference_code" in str(exc.value)

    def test_reference_is_optional(self):
        assert _collect(None).reference_code is None

    def test_split_payment_items_enforce_the_same_limit(self):
        ok = PaymentItemRequest(
            payment_method_id=9, amount="10.00", reference_code="A" * 100
        )
        assert len(ok.reference_code or "") == 100

        with pytest.raises(ValidationError):
            PaymentItemRequest(
                payment_method_id=9, amount="10.00", reference_code="A" * 101
            )
