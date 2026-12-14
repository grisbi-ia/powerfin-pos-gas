"""Tests for GET /api/pos/shifts/{id}/receipt-data (reprint of the close receipt).

Regression guard for the Naranjal bug: an OPEN shift has closed_at = NULL, which
the response schema cannot represent. It used to blow up with a Pydantic
ValidationError inside the handler (a bare 500). The endpoint must now refuse
explicitly with 409 and a message the dispatcher can act on.
"""

from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models.dispatch import Dispatch
from app.models.shift import Shift


def _parse_iso(value: str) -> datetime:
    """Parse an ISO instant, accepting both 'Z' (DB read) and '-05:00' (in-memory)."""
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _dispatcher_headers():
    from app.services.auth_service import create_access_token
    token = create_access_token(2, "carlos")
    return {"Authorization": f"Bearer {token}"}


async def _open_shift(client) -> int:
    resp = await client.post(
        "/api/pos/shifts/open",
        headers=_dispatcher_headers(),
        json={"opening_cash": 0},
    )
    assert resp.status_code == 201
    return resp.json()["shift_id"]


class TestShiftReceiptData:
    async def test_open_shift_returns_409_not_500(self, client):
        """A shift that is still open has no close receipt to reprint."""
        shift_id = await _open_shift(client)

        resp = await client.get(
            f"/api/pos/shifts/{shift_id}/receipt-data",
            headers=_dispatcher_headers(),
        )

        assert resp.status_code == 409, resp.text
        detail = resp.json()["detail"]
        assert "abierto" in detail
        assert "Cierra el turno" in detail

    async def test_closed_shift_returns_receipt_data(self, client, db):
        """The happy path keeps working: the receipt carries the close moment."""
        shift_id = await _open_shift(client)

        close_resp = await client.post(
            f"/api/pos/shifts/{shift_id}/close",
            headers=_dispatcher_headers(),
            json={},
        )
        assert close_resp.status_code == 200
        closed_at = close_resp.json()["closed_at"]

        resp = await client.get(
            f"/api/pos/shifts/{shift_id}/receipt-data",
            headers=_dispatcher_headers(),
        )

        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["shift_id"] == shift_id
        # Same instant as the close, so the reprint keeps the original date/time
        # (the two representations differ: in-memory tz offset vs UTC from the DB)
        assert _parse_iso(data["closed_at"]) == _parse_iso(closed_at)
        # The ticket prints USUARIO from `cashier_name`. `accounting_cash_code`
        # is the accounting code and nothing else (it used to carry the name on
        # this endpoint and the code on /close).
        assert data["cashier_name"] == "Carlos Sarmiento"
        assert data["accounting_cash_code"] == "CAJA-01"

    async def test_close_response_carries_cashier_and_both_moments(self, client):
        """The just-closed ticket must not print USUARIO: / APERTURA: blank.

        Regression: the POS read `user_name` from a shift store it had already
        cleared (`shift.clear()`), and sent `openedAt: ''` hardcoded.
        """
        shift_id = await _open_shift(client)

        close_resp = await client.post(
            f"/api/pos/shifts/{shift_id}/close",
            headers=_dispatcher_headers(),
            json={},
        )

        assert close_resp.status_code == 200, close_resp.text
        data = close_resp.json()
        assert data["cashier_name"] == "Carlos Sarmiento"
        assert data["accounting_cash_code"] == "CAJA-01"
        assert data["opened_at"] is not None
        assert data["closed_at"] is not None
        assert _parse_iso(data["opened_at"]) <= _parse_iso(data["closed_at"])

    async def test_closed_flag_without_closed_at_returns_409(self, client, db):
        """Inconsistent row (status CLOSED, closed_at NULL) must not 500 either."""
        shift_id = await _open_shift(client)

        shift = (
            await db.execute(select(Shift).where(Shift.shift_id == shift_id))
        ).scalar_one()
        shift.status = "CLOSED"
        shift.closed_at = None
        await db.commit()

        resp = await client.get(
            f"/api/pos/shifts/{shift_id}/receipt-data",
            headers=_dispatcher_headers(),
        )

        assert resp.status_code == 409, resp.text
        assert "abierto" in resp.json()["detail"]

    async def test_unknown_shift_returns_404(self, client):
        resp = await client.get(
            "/api/pos/shifts/999999/receipt-data",
            headers=_dispatcher_headers(),
        )

        assert resp.status_code == 404
        assert resp.json()["detail"] == "Turno no encontrado"

    async def test_requires_authentication(self, client):
        shift_id = await _open_shift(client)

        resp = await client.get(f"/api/pos/shifts/{shift_id}/receipt-data")

        assert resp.status_code == 401


class TestShiftDispatchesPayload:
    """The history screen reprints tickets from this list.

    The ticket prints `CAJERO` from it, so the field has to be there — it was
    missing and every reprint showed "CAJERO:" empty.
    """

    @pytest.mark.asyncio
    async def test_includes_cashier_name(self, client, db):
        shift_id = await _open_shift(client)

        db.add(Dispatch(
            order_id="OV-TEST-CASHIER",
            shift_id=shift_id,
            dispenser_id=1,
            hose_id=1,
            dispatch_type_id=1,
            status="COLLECTED",
            total=Decimal("0.50"),
            subtotal=Decimal("0.43"),
            tax_amount=Decimal("0.07"),
            created_at=datetime.now(),
        ))
        await db.commit()

        resp = await client.get(
            f"/api/pos/shifts/{shift_id}/dispatches",
            headers=_dispatcher_headers(),
        )

        assert resp.status_code == 200, resp.text
        rows = resp.json()
        assert len(rows) == 1
        # The shift belongs to the authenticated dispatcher (user 2)
        assert rows[0]["shift_id"] == shift_id
        assert rows[0]["cashier_name"] == "Carlos Sarmiento"
