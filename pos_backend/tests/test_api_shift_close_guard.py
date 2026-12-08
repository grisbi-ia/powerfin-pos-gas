"""Closing a shift must not leave money out of the cuadre.

`close_shift` used to block only COMPLETED (dispensed, not yet collected)
dispatches. A sale that is still AUTHORIZED on the pump — the nozzle was not
seated, the phone was lost, the PAY_IN never arrived — could be closed inside a
shift that had already been closed, leaving that cash outside the shift summary.

Real case: Naranjal 2026-12-08, OV-20261208083658-218 stayed AUTHORIZED for
46 minutes because the nozzle was badly seated.
"""

from datetime import datetime
from decimal import Decimal

import pytest

from app.models.dispatch import Dispatch
from app.models.shift import Shift


async def _open_shift(client, auth_headers) -> int:
    r = await client.post(
        "/api/pos/shifts/open",
        headers=auth_headers,
        json={"opening_cash": 0.0, "user_name": "Test"},
    )
    assert r.status_code in (200, 201), r.text
    return r.json()["shift_id"]


def _dispatch(shift_id: int, status: str = "AUTHORIZED") -> Dispatch:
    return Dispatch(
        order_id=f"OV-GUARD-{status}",
        shift_id=shift_id,
        dispenser_id=1,
        dispatch_type_id=1,
        person_id=1,
        access_key="0712202601099323083900120022020000000321332722619",
        subtotal=Decimal("8.70"),
        tax_amount=Decimal("1.30"),
        total=Decimal("10.00"),
        preset_type="VOLUME",
        preset_value="3.26",
        status=status,
        sri_status="PENDING",
        created_at=datetime.now(),
    )


@pytest.mark.asyncio
async def test_close_shift_blocked_while_a_dispatch_is_authorized(client, auth_headers, db):
    shift_id = await _open_shift(client, auth_headers)
    d = _dispatch(shift_id, "AUTHORIZED")
    db.add(d)
    await db.commit()

    close = await client.post(
        f"/api/pos/shifts/{shift_id}/close", headers=auth_headers, json={}
    )
    assert close.status_code == 409, close.text
    detail = close.json()["detail"]
    assert "en curso" in detail
    assert "1" in detail

    # Once the dispatch is resolved (cancelled by the cleanup or by the cashier)
    # the shift can be closed again.
    d.status = "CANCELLED"
    await db.commit()

    closed = await client.post(
        f"/api/pos/shifts/{shift_id}/close", headers=auth_headers, json={}
    )
    assert closed.status_code == 200, closed.text


@pytest.mark.asyncio
async def test_close_shift_ignores_cancelled_dispatches(client, auth_headers, db):
    shift_id = await _open_shift(client, auth_headers)
    db.add(_dispatch(shift_id, "CANCELLED"))
    await db.commit()

    close = await client.post(
        f"/api/pos/shifts/{shift_id}/close", headers=auth_headers, json={}
    )
    assert close.status_code == 200, close.text


@pytest.mark.asyncio
async def test_close_shift_does_not_count_other_shifts(client, auth_headers, db):
    shift_id = await _open_shift(client, auth_headers)

    other = Shift(user_id=1, opening_cash=Decimal("0.00"), status="OPEN")
    db.add(other)
    await db.flush()
    db.add(_dispatch(other.shift_id, "AUTHORIZED"))
    await db.commit()

    close = await client.post(
        f"/api/pos/shifts/{shift_id}/close", headers=auth_headers, json={}
    )
    assert close.status_code == 200, close.text
