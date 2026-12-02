import math

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
class TestCashBalanceValidation:
    """Cash movements — no longer restrict negative balance (employee can deposit all physical cash)."""

    async def _open_shift(self, client: AsyncClient, headers: dict, opening: float = 0.0):
        r = await client.post("/api/pos/shifts/open", headers=headers, json={
            "opening_cash": opening, "user_name": "Test"
        })
        return r.json()["shift_id"]

    async def test_expense_allows_negative_balance(self, client, auth_headers):
        """EXPENSE is now always allowed — negative balance shows as shortage at close."""
        shift_id = await self._open_shift(client, auth_headers, opening=50.0)

        # Expense of $100 with only $50 available → now allowed (balance goes to -$50)
        r = await client.post("/api/pos/cash-movements", headers=auth_headers, json={
            "shift_id": shift_id, "type": "EXPENSE", "amount": 100.0,
            "observation": "Allowed — negative balance OK"
        })
        assert r.status_code == 201

    async def test_deposit_allows_negative_balance(self, client, auth_headers):
        """DEPOSIT is now always allowed."""
        shift_id = await self._open_shift(client, auth_headers, opening=10.0)

        r = await client.post("/api/pos/cash-movements", headers=auth_headers, json={
            "shift_id": shift_id, "type": "DEPOSIT", "amount": 200.0,
            "observation": "All cash deposited"
        })
        assert r.status_code == 201

    async def test_income_always_allowed(self, client, auth_headers):
        """INCOME movements are always allowed."""
        shift_id = await self._open_shift(client, auth_headers, opening=0.0)

        r = await client.post("/api/pos/cash-movements", headers=auth_headers, json={
            "shift_id": shift_id, "type": "INCOME", "amount": 999.99,
            "observation": "Depósito grande"
        })
        assert r.status_code == 201

    async def test_transfer_allows_negative_balance(self, client, auth_headers):
        """Transfer is now always allowed — negative balance OK."""
        shift_id = await self._open_shift(client, auth_headers, opening=30.0)

        # Need a recipient with an open shift
        admin_login = await client.post("/api/pos/auth/login", json={"username": "admin", "pin": "1234"})
        admin_token = admin_login.json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        await client.post("/api/pos/shifts/open", headers=admin_headers, json={"opening_cash": 0, "user_name": "Admin"})

        # Transfer $50 with only $30 available → now allowed
        r = await client.post("/api/pos/transfers", headers=auth_headers, json={
            "from_shift_id": shift_id,
            "to_user_id": 1,
            "amount": 50.0,
            "observation": "Allowed — negative OK"
        })
        assert r.status_code == 201


@pytest.mark.asyncio
class TestCashSummarySerialization:
    """El resumen debe devolver NÚMEROS, también cuando el saldo es negativo o cero.

    Regresión del 2026-12-01: un turno que quedó en cero devolvía
    `"current_balance": "-0.0"` (string, porque el middleware de Decimales no
    aceptaba el signo menos). El POS hacía `.toFixed()` sobre el string y la
    pantalla del resumen se rompía.
    """

    async def _open_shift(self, client: AsyncClient, headers: dict, opening: float = 0.0):
        r = await client.post("/api/pos/shifts/open", headers=headers, json={
            "opening_cash": opening, "user_name": "Test"
        })
        return r.json()["shift_id"]

    async def test_negative_balance_is_a_number_not_a_string(self, client, auth_headers):
        shift_id = await self._open_shift(client, auth_headers, opening=0.0)
        await client.post("/api/pos/cash-movements", headers=auth_headers, json={
            "shift_id": shift_id, "type": "EXPENSE", "amount": 100.0,
            "observation": "egreso sin caja",
        })

        r = await client.get(f"/api/pos/shifts/{shift_id}/cash-summary", headers=auth_headers)
        assert r.status_code == 200
        body = r.json()

        assert isinstance(body["current_balance"], (int, float)), \
            f"current_balance llegó como {type(body['current_balance'])}: {body['current_balance']!r}"
        assert body["current_balance"] == -100.0
        assert '"-100' not in r.text and '"-"0' not in r.text

    async def test_zero_balance_from_float_noise_is_not_negative(self, client, auth_headers):
        """Ingreso − egreso − depósito = 0, pero el float deja -2.7e-17 → round() = -0.0.

        Es exactamente el turno de `mrobles` (2026-12-01): entregó todo, quedó en
        cero y la pantalla del resumen se rompió porque ese -0.0 viajaba como el
        string "-0.0". Aquí se verifica el número y la ausencia del string.
        """
        shift_id = await self._open_shift(client, auth_headers, opening=0.0)
        for kind, amount in (("INCOME", 0.30), ("EXPENSE", 0.10), ("DEPOSIT", 0.20)):
            r = await client.post("/api/pos/cash-movements", headers=auth_headers, json={
                "shift_id": shift_id, "type": kind, "amount": amount,
                "observation": "noise de float → 0",
            })
            assert r.status_code == 201

        r = await client.get(f"/api/pos/shifts/{shift_id}/cash-summary", headers=auth_headers)
        body = r.json()

        assert isinstance(body["current_balance"], (int, float)), \
            f"llegó como {type(body['current_balance'])}: {body['current_balance']!r}"
        assert body["current_balance"] == 0.0
        assert math.copysign(1.0, body["current_balance"]) == 1.0, "el saldo quedó en -0.0"
        assert '"-0.0' not in r.text, f"cero negativo serializado como string: {r.text}"
        assert '"-' not in r.text.split("non_cash_sales")[0], \
            f"hay un negativo serializado como string: {r.text}"

    async def test_cash_movement_running_balance_is_a_number(self, client, auth_headers):
        """El mismo middleware cubre `running_balance` de los movimientos."""
        shift_id = await self._open_shift(client, auth_headers, opening=0.0)
        r = await client.post("/api/pos/cash-movements", headers=auth_headers, json={
            "shift_id": shift_id, "type": "EXPENSE", "amount": 25.5,
            "observation": "egreso",
        })
        assert r.status_code == 201
        body = r.json()
        assert isinstance(body["running_balance"], (int, float))
        assert body["running_balance"] == -25.5
