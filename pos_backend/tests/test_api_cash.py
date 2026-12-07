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


@pytest.mark.asyncio
class TestTransferNotDoubleCounted:
    """A received transfer must appear ONCE (its own line), not inside INGRESOS.

    Bug reportado: al recibir una transferencia, el Resumen de Caja mostraba el
    monto en "Ingresos" y otra vez en "Transferencias recibidas". El saldo no se
    duplicaba (la fórmula sumaba `income`, que ya las incluía, y no volvía a
    sumar las transferencias) — era solo visualización, pero en el ticket de
    cierre el POS sí sumaba ambas y el TOTAL EFECTIVO salía inflado.
    """

    async def _open_shift(self, client, headers, opening: float = 0.0) -> int:
        r = await client.post("/api/pos/shifts/open", headers=headers, json={
            "opening_cash": opening, "user_name": "Test"
        })
        return r.json()["shift_id"]

    async def _admin_with_shift(self, client) -> tuple[dict, int]:
        login = await client.post("/api/pos/auth/login", json={
            "username": "admin", "pin": "1234"
        })
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        shift_id = await self._open_shift(client, headers)
        return headers, shift_id

    async def test_received_transfer_is_not_income(self, client, auth_headers):
        sender_shift = await self._open_shift(client, auth_headers, opening=100.0)
        admin_headers, receiver_shift = await self._admin_with_shift(client)

        r = await client.post("/api/pos/transfers", headers=auth_headers, json={
            "from_shift_id": sender_shift, "to_user_id": 1, "amount": 40.0,
            "observation": "transferencia de prueba",
        })
        assert r.status_code == 201, r.text

        summary = (await client.get(
            f"/api/pos/shifts/{receiver_shift}/cash-summary", headers=admin_headers
        )).json()

        # Se reporta UNA sola vez, en su propia línea
        assert summary["total_transfers_received"] == 40.0
        assert summary["total_income"] == 0.0, (
            "la transferencia recibida volvió a sumarse a INGRESOS"
        )
        # El saldo sí la incluye (una vez)
        assert summary["current_balance"] == 40.0

    async def test_income_and_transfer_are_separate_lines(self, client, auth_headers):
        sender_shift = await self._open_shift(client, auth_headers, opening=100.0)
        admin_headers, receiver_shift = await self._admin_with_shift(client)

        # Un ingreso propio del receptor
        r = await client.post("/api/pos/cash-movements", headers=admin_headers, json={
            "shift_id": receiver_shift, "type": "INCOME", "amount": 10.0,
            "observation": "ingreso",
        })
        assert r.status_code == 201

        r = await client.post("/api/pos/transfers", headers=auth_headers, json={
            "from_shift_id": sender_shift, "to_user_id": 1, "amount": 40.0,
        })
        assert r.status_code == 201

        summary = (await client.get(
            f"/api/pos/shifts/{receiver_shift}/cash-summary", headers=admin_headers
        )).json()

        assert summary["total_income"] == 10.0
        assert summary["total_transfers_received"] == 40.0
        assert summary["current_balance"] == 50.0

    async def test_close_shift_reports_total_cash_once(self, client, auth_headers):
        """`total_cash` y sobrante/faltante deben cuadrar con la caja física."""
        sender_shift = await self._open_shift(client, auth_headers, opening=100.0)
        admin_headers, receiver_shift = await self._admin_with_shift(client)

        r = await client.post("/api/pos/transfers", headers=auth_headers, json={
            "from_shift_id": sender_shift, "to_user_id": 1, "amount": 40.0,
        })
        assert r.status_code == 201

        close = await client.post(
            f"/api/pos/shifts/{receiver_shift}/close", headers=admin_headers, json={}
        )
        assert close.status_code == 200, close.text
        body = close.json()

        assert body["cash_transfers_in"] == 40.0
        assert body["cash_income"] == 0.0
        # Nada de $80: la transferencia entra una sola vez
        assert body["total_cash"] == 40.0
        # El faltante es lo esperado (no se entregó el efectivo).
        # `surplus`/`shortage` son Decimal: un cero se serializa como "0"
        # (el middleware solo convierte strings con punto decimal).
        assert float(body["shortage"]) == 40.0
        assert float(body["surplus"]) == 0.0

    async def test_close_receipt_data_includes_total_cash(self, client, auth_headers):
        """La reimpresión debe traer el mismo total (antes imprimía $0.00)."""
        admin_headers, receiver_shift = await self._open_shift(client, auth_headers, opening=25.0), None
        shift_id = admin_headers
        close = await client.post(
            f"/api/pos/shifts/{shift_id}/close", headers=auth_headers, json={}
        )
        assert close.status_code == 200, close.text

        r = await client.get(
            f"/api/pos/shifts/{shift_id}/receipt-data", headers=auth_headers
        )
        assert r.status_code == 200, r.text
        assert r.json()["total_cash"] == 25.0
