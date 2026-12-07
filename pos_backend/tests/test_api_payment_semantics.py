"""Payment method semantics (v0.46.0).

`is_counter_payment` answers "can the cashier pick it by hand?" and
`credit_contract_type` answers "which contract type does it belong to?".

Background: with a single `is_active` flag, CREDITO SERCOP was offered as a
manual button. A cash sale could then be stamped as "credit" — and a credit
payment never counts as cash (`payment_method_id == 1` drives the drawer), so
the shift closed with a surplus. In PAUTE, 35 public-sector invoices were
recorded as TARJETA and 1 as EFECTIVO.

These tests pin the three rules:
  1. A credit-only method requires a contract of that exact type.
  2. A dispatch with a contract cannot be collected with a counter method.
  3. The admin CRUD refuses a credit-only method that is also a counter method.
"""

from app.models.payment import PaymentMethod


async def _open_shift(client, auth_headers):
    await client.post("/api/pos/shifts/open", headers=auth_headers, json={
        "opening_cash": 0, "user_name": "Carlos Sarmiento"
    })


async def _current_shift_id(client, auth_headers) -> int:
    r = await client.get("/api/pos/shifts/current", headers=auth_headers)
    return r.json()["shift_id"]


async def _completed_dispatch(client, auth_headers, *, plate: str | None = None,
                              dispatch_type: str = "SALE",
                              contract_id: int | None = None,
                              amount: float = 50.0) -> str:
    """Create + complete a dispatch and return its order_id."""
    body = {
        "dispenser_id": 1, "hose_id": 1, "side": "A",
        "preset_type": "MONEY", "preset_value": f"{amount:.2f}",
        "unit_price": 3.103, "payment_method_id": 1,
        "dispatch_type_code": dispatch_type,
        "items": [
            {"product_id": 1, "quantity": 6.44, "unit_price": 3.103, "tax_rate": 0.12}
        ],
    }
    if plate:
        body["plate"] = plate
    if contract_id:
        body["credit_contract_id"] = contract_id

    r = await client.post("/api/pos/dispatches", headers=auth_headers, json=body)
    assert r.status_code == 201, r.text
    order_id = r.json()["order_id"]

    r = await client.post(
        f"/api/pos/dispatches/{order_id}/complete", headers=auth_headers, json={
            "order_id": order_id, "amount": amount, "unit_price": 5,
            "volume": "10", "payment_method_id": 1, "fusion_sale_id": "100",
        }
    )
    assert r.status_code == 200, r.text
    return order_id


async def _collect(client, auth_headers, order_id: str, method_id: int,
                   shift_id: int, amount: float = 50.0):
    return await client.post(
        f"/api/pos/dispatches/{order_id}/collect", headers=auth_headers, json={
            "collected_by_shift_id": shift_id,
            "payment_method_id": method_id,
            "collected_amount": amount,
            "change_amount": 0,
        }
    )


class TestConfigExposesSemantics:
    async def test_config_includes_flags(self, client, auth_headers):
        r = await client.get("/api/pos/config", headers=auth_headers)
        assert r.status_code == 200
        methods = {m["code"]: m for m in r.json()["payment_methods"]}

        assert methods["EFECTIVO"]["is_counter_payment"] is True
        assert methods["EFECTIVO"]["credit_contract_type"] is None

        # Seed: CREDITO is the public-sector credit method (contract 2)
        assert methods["CREDITO"]["is_counter_payment"] is False
        assert methods["CREDITO"]["credit_contract_type"] == "NO_INDEFINIDO"


class TestCollectPaymentGuard:
    async def test_credit_method_without_contract_is_rejected(
        self, client, auth_headers
    ):
        """A cash sale stamped as 'credit' is exactly how the drawer leaked."""
        await _open_shift(client, auth_headers)
        shift_id = await _current_shift_id(client, auth_headers)
        order_id = await _completed_dispatch(client, auth_headers, plate="ABC1234")

        r = await _collect(client, auth_headers, order_id, method_id=3,
                           shift_id=shift_id)
        assert r.status_code == 422
        assert "método de crédito" in r.json()["detail"].lower()

    async def test_counter_method_on_credit_dispatch_is_rejected(
        self, client, auth_headers
    ):
        """PAUTE bug: public-sector dispatches collected with TARJETA/EFECTIVO."""
        await _open_shift(client, auth_headers)
        shift_id = await _current_shift_id(client, auth_headers)
        order_id = await _completed_dispatch(
            client, auth_headers, plate="XYZ5678",
            dispatch_type="CREDIT", contract_id=2,  # NO_INDEFINIDO
        )

        r = await _collect(client, auth_headers, order_id, method_id=1,
                           shift_id=shift_id)
        assert r.status_code == 422
        assert "contrato" in r.json()["detail"].lower()

    async def test_mismatched_contract_type_is_rejected(
        self, client, auth_headers, db
    ):
        """An INDEFINIDO contract cannot be collected with the SERCOP method."""
        db.add(PaymentMethod(
            payment_method_id=9, code="CREDITO_DIRECTO", name="Crédito Directo",
            sri_code="20", is_counter_payment=False,
            credit_contract_type="INDEFINIDO",
        ))
        await db.commit()

        await _open_shift(client, auth_headers)
        shift_id = await _current_shift_id(client, auth_headers)
        order_id = await _completed_dispatch(
            client, auth_headers, plate="ABC1234",
            dispatch_type="CREDIT", contract_id=1,  # INDEFINIDO
        )

        r = await _collect(client, auth_headers, order_id, method_id=3,
                           shift_id=shift_id)  # NO_INDEFINIDO method
        assert r.status_code == 422
        assert "no corresponde" in r.json()["detail"].lower()

    async def test_matching_credit_method_is_accepted(self, client, auth_headers):
        await _open_shift(client, auth_headers)
        shift_id = await _current_shift_id(client, auth_headers)
        order_id = await _completed_dispatch(
            client, auth_headers, plate="XYZ5678",
            dispatch_type="CREDIT", contract_id=2,  # NO_INDEFINIDO
        )

        r = await _collect(client, auth_headers, order_id, method_id=3,
                           shift_id=shift_id)
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "COLLECTED"

    async def test_cash_sale_with_cash_is_accepted(self, client, auth_headers):
        await _open_shift(client, auth_headers)
        shift_id = await _current_shift_id(client, auth_headers)
        order_id = await _completed_dispatch(client, auth_headers, plate="ABC1234")

        r = await _collect(client, auth_headers, order_id, method_id=1,
                           shift_id=shift_id)
        assert r.status_code == 200, r.text

    async def test_unknown_method_is_404(self, client, auth_headers):
        await _open_shift(client, auth_headers)
        shift_id = await _current_shift_id(client, auth_headers)
        order_id = await _completed_dispatch(client, auth_headers, plate="ABC1234")

        r = await _collect(client, auth_headers, order_id, method_id=999,
                           shift_id=shift_id)
        assert r.status_code == 404


class TestAdminPaymentMethodInvariant:
    """A method bound to a contract type is never a manual button."""

    async def _admin_headers(self):
        from app.services.auth_service import create_access_token
        token = create_access_token(1, "admin", expire_minutes=240)
        return {"Authorization": f"Bearer {token}"}

    async def test_create_credit_method_as_counter_is_rejected(self, client):
        headers = await self._admin_headers()
        r = await client.post("/api/admin/payment-methods", headers=headers, json={
            "code": "CREDITO_X", "name": "Crédito X", "sri_code": "20",
            "is_counter_payment": True, "credit_contract_type": "INDEFINIDO",
        })
        assert r.status_code == 422
        assert "is_counter_payment" in r.json()["detail"]

    async def test_create_credit_method_as_hidden_is_accepted(self, client):
        headers = await self._admin_headers()
        r = await client.post("/api/admin/payment-methods", headers=headers, json={
            "code": "CREDITO_Y", "name": "Crédito Y", "sri_code": "20",
            "is_counter_payment": False, "credit_contract_type": "INDEFINIDO",
        })
        assert r.status_code == 201, r.text
        assert r.json()["credit_contract_type"] == "INDEFINIDO"
        assert r.json()["is_counter_payment"] is False

    async def test_update_to_credit_type_on_counter_method_is_rejected(self, client):
        headers = await self._admin_headers()
        # Method 4 (YALOBOX) is a normal counter method in the seed
        r = await client.put("/api/admin/payment-methods/4", headers=headers, json={
            "credit_contract_type": "INDEFINIDO",
        })
        assert r.status_code == 422

    async def test_invalid_contract_type_is_rejected(self, client):
        headers = await self._admin_headers()
        r = await client.post("/api/admin/payment-methods", headers=headers, json={
            "code": "CREDITO_Z", "name": "Crédito Z", "sri_code": "20",
            "is_counter_payment": False, "credit_contract_type": "OTRO",
        })
        assert r.status_code == 422
