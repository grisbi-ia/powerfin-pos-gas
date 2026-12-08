"""Foreign documents (PAS / EXT) across lookup, registration and invoicing.

Requirement (Naranjal, 2026-12-02): many customers come from Peru and have no
cédula nor RUC — only a DNI. The POS must be able to register and sell to them
without validating the document and **without calling the external registry**,
while still capturing name / address / email / phone.

SRI codes (Key49 ≥ 0.32.0): PAS → 06 (pasaporte), EXT → 08 (identificación del
exterior). `EXT` is our generic bucket for every non-passport foreign document.
"""

import json
from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models.dispatch import Dispatch, DispatchDetail
from app.models.person import Person
from app.models.shift import Shift
from app.api import persons as persons_api
from app.services import identity_service
from app.services.key49_service import (
    ID_TYPE_MAP,
    UnsupportedIdTypeError,
    _build_invoice_payload,
    _sri_id_type,
    emitir_factura,
)


def _dispatcher_headers():
    from app.services.auth_service import create_access_token
    token = create_access_token(2, "carlos")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def _forbid_external_lookup(monkeypatch):
    """Any DATAGO call during these tests is a failure, not a fallback."""
    async def boom(*args, **kwargs):  # pragma: no cover - must never run
        raise AssertionError("lookup_person() must not be called for PAS/EXT")

    # The router imports the symbol directly, so patch both references.
    monkeypatch.setattr(identity_service, "lookup_person", boom)
    monkeypatch.setattr(persons_api, "lookup_person", boom)


# ── Lookup: no registry for foreign documents ────────────────────────


class TestForeignLookup:
    @pytest.mark.asyncio
    async def test_ext_lookup_skips_external_api(self, client):
        resp = await client.get(
            "/api/pos/persons/lookup?id_type=EXT&id_number=12345678",
            headers=_dispatcher_headers(),
        )

        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["found"] is False
        assert body["external_lookup_skipped"] is True
        # Never reported as an outage or as "does not exist in the registry"
        assert "external_lookup_failed" not in body
        assert "no existe consulta" in body["warning"].lower()

    @pytest.mark.asyncio
    async def test_pas_lookup_skips_external_api(self, client):
        resp = await client.get(
            "/api/pos/persons/lookup?id_type=PAS&id_number=AB1234567",
            headers=_dispatcher_headers(),
        )

        assert resp.status_code == 200, resp.text
        assert resp.json()["external_lookup_skipped"] is True

    @pytest.mark.asyncio
    async def test_ext_format_is_enforced_without_check_digit(self, client):
        """Symbols and >20 chars are refused; any length 1-20 is accepted."""
        bad = await client.get(
            "/api/pos/persons/lookup?id_type=EXT&id_number=A%24%24B",
            headers=_dispatcher_headers(),
        )
        assert bad.status_code == 422
        assert "letras y números" in bad.json()["detail"]

        too_long = await client.get(
            f"/api/pos/persons/lookup?id_type=EXT&id_number={'9' * 21}",
            headers=_dispatcher_headers(),
        )
        assert too_long.status_code == 422
        assert "más de 20" in too_long.json()["detail"]

    @pytest.mark.asyncio
    async def test_registered_foreign_customer_is_found_locally(self, client, db):
        db.add(Person(
            person_id=900, id_type="EXT", id_number="12345678",
            name="JUAN PEREZ QUISPE", email="juan@ejemplo.pe",
        ))
        await db.commit()

        resp = await client.get(
            "/api/pos/persons/lookup?id_type=EXT&id_number=12345678",
            headers=_dispatcher_headers(),
        )

        data = resp.json()
        assert data["found"] is True
        assert data["source"] == "database"
        assert data["data"]["name"] == "JUAN PEREZ QUISPE"


# ── Registration keeps every captured field ──────────────────────────


class TestForeignRegistration:
    @pytest.mark.asyncio
    async def test_register_ext_customer_with_full_data(self, client):
        resp = await client.post(
            "/api/pos/customers",
            headers=_dispatcher_headers(),
            json={
                "id_type": "EXT",
                "id_number": "01234567",  # leading zero is part of the document
                "name": "MARIA QUISPE MAMANI",
                "email": "maria@ejemplo.pe",
                "phone": "51987654321",
                "address": "Av. Lima 123, Cusco",
            },
        )

        assert resp.status_code == 201, resp.text
        assert resp.json()["customer_id"] == "01234567"

    @pytest.mark.asyncio
    async def test_register_pas_customer(self, client):
        resp = await client.post(
            "/api/pos/customers",
            headers=_dispatcher_headers(),
            json={
                "id_type": "PAS",
                "id_number": "AB1234567",
                "name": "JUAN PEREZ QUISPE",
                "email": "juan@ejemplo.pe",
            },
        )

        assert resp.status_code == 201, resp.text

    @pytest.mark.asyncio
    async def test_register_ext_rejects_symbols(self, client):
        resp = await client.post(
            "/api/pos/customers",
            headers=_dispatcher_headers(),
            json={
                "id_type": "EXT",
                "id_number": "12#45678",
                "name": "JUAN PEREZ QUISPE",
                "email": "juan@ejemplo.pe",
            },
        )

        assert resp.status_code == 422
        assert "letras y números" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_recapture_to_ext(self, client, db):
        """A cleared identification can be replaced by a foreign document."""
        resp = await client.put(
            "/api/pos/persons/1",
            headers=_dispatcher_headers(),
            json={"id_type": "EXT", "id_number": "12345678"},
        )

        assert resp.status_code == 200, resp.text
        assert resp.json()["id_type"] == "EXT"
        assert resp.json()["id_number"] == "12345678"


# ── Key49: SRI mapping and no silent fallback ────────────────────────


class TestSriIdTypeMapping:
    def test_maps_every_supported_document(self):
        assert _sri_id_type("CED") == "05"
        assert _sri_id_type("RUC") == "04"
        assert _sri_id_type("PAS") == "06"
        assert _sri_id_type("EXT") == "08"
        assert _sri_id_type("ext") == "08"

    def test_unknown_types_do_not_default_to_cedula(self):
        assert _sri_id_type("DNI") is None
        assert _sri_id_type("") is None
        assert _sri_id_type(None) is None
        assert "DNI" not in ID_TYPE_MAP


async def _insert_dispatch(db, id_type: str, id_number: str) -> Dispatch:
    """Minimal valid individual dispatch whose recipient has `id_type`."""
    shift = Shift(user_id=1, opening_cash=Decimal("0.00"), status="OPEN")
    db.add(shift)
    await db.flush()

    person = (await db.execute(select(Person).where(Person.person_id == 1))).scalar_one()
    person.id_type = id_type
    person.id_number = id_number

    d = Dispatch(
        order_id="OV-TEST-FOREIGN",
        shift_id=shift.shift_id,
        dispenser_id=1,
        emission_point_id=1,
        dispatch_type_id=1,
        person_id=person.person_id,
        sequential_number="001-001-000000077",
        access_key="0712202601099323083900120022020000000321332722619",  # valid módulo 11 key
        subtotal=Decimal("50.00"),
        tax_amount=Decimal("7.50"),
        total=Decimal("57.50"),
        preset_type="MONEY",
        status="COLLECTED",
        created_at=datetime.now(),
    )
    db.add(d)
    await db.flush()

    db.add(DispatchDetail(
        dispatch_id=d.dispatch_id,
        product_id=1,
        quantity=Decimal("10.0000"),
        unit_price=Decimal("5.0000"),
        tax_rate=Decimal("0.1500"),
        subtotal=Decimal("50.00"),
        total=Decimal("57.50"),
    ))
    await db.flush()
    return d


class TestForeignInvoicePayload:
    @pytest.mark.asyncio
    async def test_ext_recipient_sends_sri_08(self, db):
        d = await _insert_dispatch(db, "EXT", "12345678")

        payload = await _build_invoice_payload(db, d)

        assert payload is not None
        assert payload["recipient"]["id_type"] == "08"
        assert payload["recipient"]["id"] == "12345678"

    @pytest.mark.asyncio
    async def test_pas_recipient_sends_sri_06(self, db):
        d = await _insert_dispatch(db, "PAS", "AB1234567")

        payload = await _build_invoice_payload(db, d)

        assert payload["recipient"]["id_type"] == "06"
        assert payload["recipient"]["id"] == "AB1234567"

    @pytest.mark.asyncio
    async def test_plate_still_travels_in_additional_info(self, db):
        """`additional_info.placa` is kept as traceability (license_plate is a
        separate, later phase)."""
        d = await _insert_dispatch(db, "EXT", "12345678")

        payload = await _build_invoice_payload(db, d)

        assert "placa" in payload["additional_info"]

    @pytest.mark.asyncio
    async def test_unknown_type_raises_instead_of_invoicing_as_cedula(self, db):
        d = await _insert_dispatch(db, "DNI", "12345678")

        with pytest.raises(UnsupportedIdTypeError):
            await _build_invoice_payload(db, d)

    @pytest.mark.asyncio
    async def test_unknown_type_marks_dispatch_failed_with_reason(self, db):
        """emitir_factura must leave a visible, actionable error — never a
        silent cédula invoice that Key49 will reject later."""
        d = await _insert_dispatch(db, "DNI", "12345678")
        dispatch_id = d.dispatch_id

        ok = await emitir_factura(db, dispatch_id)

        assert ok is False
        refreshed = (await db.execute(
            select(Dispatch).where(Dispatch.dispatch_id == dispatch_id)
        )).scalar_one()
        assert refreshed.sri_status == "FAILED"
        messages = json.loads(refreshed.sri_messages)
        assert any("no tiene código SRI" in m for m in messages)
        assert any("'DNI'" in m for m in messages)
        assert refreshed.key49_invoice_id is None
