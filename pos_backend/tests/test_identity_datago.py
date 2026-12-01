"""DATAGO identity lookup — configuration, master switch and auth header.

The provider credential used to live hardcoded in this module. It now lives in
`system_config` and the whole call can be switched off per station, so these
tests pin down the three things that must never regress:

  1. `datago_enabled=false` → **no HTTP request at all** (no timeout, no cost).
  2. Enabled → the request carries `X-API-Key` and the configured profile.
  3. A rejected credential is a *provider* error (visible), never
     "identification does not exist" (which would block the sale).
"""

import functools

import httpx
import pytest
from sqlalchemy import select, text, update

from app.models.company import SystemConfig
from app.models.person import Person
from app.services import identity_service
from app.services.identity_service import (
    IdentityDisabledError,
    IdentityNotFoundError,
    IdentityProviderError,
    PersonData,
    lookup_person,
)

CED = "0912345675"

CED_PAYLOAD = {
    "httpStatus": "OK",
    "successful": True,
    "personId": CED,
    "brokerId": "sercobaco",
    "data": {
        "d_datos": {
            "d_cedula": CED,
            "d_nombre": "PEREZ JUAN CARLOS",
            "d_domicilio": "GUAYAS/GUAYAQUIL/TARQUI",
        },
        "d_emails": [{"email": "juan@example.com||otro@example.com"}],
        "d_telefonos": [{"telefono": "0991112222||042222333"}],
    },
}

RUC = "1790010937001"

RUC_PAYLOAD = {
    "httpStatus": "OK",
    "successful": True,
    "data": {
        "contribuyente": {"razonSocial": "BANCO PICHINCHA CA"},
        "establecimientos": [
            {"direccionCompleta": "SUCURSAL NORTE", "matriz": "NO"},
            {"direccionCompleta": "AV. AMAZONAS 4567", "matriz": "SI"},
        ],
    },
}


class _FakeClient:
    """Drop-in for `httpx.AsyncClient` that records the outgoing request."""

    calls: list = []

    def __init__(self, payload=None, status=200, timeout=None):
        self.payload = payload
        self.status = status
        self.timeout = timeout

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, headers=None):
        _FakeClient.calls.append({"url": url, "headers": headers or {}})
        request = httpx.Request("GET", url)
        response = httpx.Response(self.status, request=request)
        if self.status >= 400:
            raise httpx.HTTPStatusError(
                "error", request=request, response=response
            )
        return _FakeClient._json_response(response, self.payload)

    @staticmethod
    def _json_response(response, payload):
        class _Resp:
            def __init__(self):
                self.status_code = response.status_code

            def raise_for_status(self):
                pass

            def json(self):
                return payload

        return _Resp()


@pytest.fixture(autouse=True)
def _reset_calls():
    _FakeClient.calls = []
    yield
    _FakeClient.calls = []


@pytest.fixture
def fake_http(monkeypatch):
    """Patch the module's httpx.AsyncClient with a recording fake."""

    def _install(payload=None, status=200):
        client = functools.partial(_FakeClient, payload=payload, status=status)
        monkeypatch.setattr(identity_service.httpx, "AsyncClient", client)
        return client

    return _install


async def _set_config(db, key: str, value: str):
    await db.execute(
        update(SystemConfig).where(SystemConfig.key == key).values(value=value)
    )
    await db.commit()


class TestMasterSwitch:
    async def test_disabled_does_not_touch_the_provider(self, db, monkeypatch):
        """`datago_enabled=false` must not open a socket, let alone wait 5 s."""
        used = []

        class _Explode:
            def __init__(self, *a, **kw):
                used.append(kw)

            async def __aenter__(self):
                raise AssertionError("no debe crearse un cliente HTTP")

            async def __aexit__(self, *exc):
                return False

        monkeypatch.setattr(identity_service.httpx, "AsyncClient", _Explode)
        await _set_config(db, "datago_enabled", "false")

        with pytest.raises(IdentityDisabledError):
            await lookup_person(db, "CED", CED)

        assert used == []

    async def test_enabled_without_api_key_is_explicit(self, db, fake_http):
        """Enabled but unconfigured must SAY so — never a baked-in credential."""
        fake_http(payload=CED_PAYLOAD)
        await _set_config(db, "datago_enabled", "true")
        await _set_config(db, "datago_api_key", "")

        with pytest.raises(IdentityProviderError) as exc:
            await lookup_person(db, "CED", CED)

        assert "datago_api_key" in str(exc.value)
        assert _FakeClient.calls == []


class TestRequestShape:
    async def test_sends_api_key_header_and_configured_profile(self, db, fake_http):
        fake_http(payload=CED_PAYLOAD)
        await _set_config(db, "datago_enabled", "true")
        await _set_config(db, "datago_timeout_seconds", "3")

        person = await lookup_person(db, "CED", CED)

        assert len(_FakeClient.calls) == 1
        call = _FakeClient.calls[0]
        assert call["url"] == f"http://datago.test/v1/info/BASIC/sercobaco/{CED}"
        assert call["headers"] == {"X-API-Key": "dgo_test_0000000000000000000000000"}
        assert "Authorization" not in call["headers"]

        assert person.name == "PEREZ JUAN CARLOS"
        assert person.address == "GUAYAS/GUAYAQUIL/TARQUI"
        assert person.email == "juan@example.com"      # first of the || list
        assert person.phone == "0991112222"
        assert person.id_type == "CED"

    async def test_profile_and_base_url_are_configurable(self, db, fake_http):
        fake_http(payload=CED_PAYLOAD)
        await _set_config(db, "datago_enabled", "true")
        await _set_config(db, "datago_endpoint_profile", "ALL")
        await _set_config(db, "datago_base_url", "https://datago.example/")

        await lookup_person(db, "CED", CED)

        assert _FakeClient.calls[0]["url"] == (
            f"https://datago.example/v1/info/ALL/sercobaco/{CED}"
        )

    async def test_ruc_prefers_matriz_address(self, db, fake_http):
        fake_http(payload=RUC_PAYLOAD)
        await _set_config(db, "datago_enabled", "true")

        person = await lookup_person(db, "RUC", RUC)

        assert person.name == "BANCO PICHINCHA CA"
        assert person.address == "AV. AMAZONAS 4567"
        assert person.id_type == "RUC"


class TestErrorClassification:
    async def test_404_is_not_found(self, db, fake_http):
        fake_http(status=404)
        await _set_config(db, "datago_enabled", "true")

        with pytest.raises(IdentityNotFoundError):
            await lookup_person(db, "CED", CED)

    async def test_401_is_a_provider_error_not_a_verdict(self, db, fake_http):
        """A rejected credential must never mean "this cédula does not exist"."""
        fake_http(status=401)
        await _set_config(db, "datago_enabled", "true")

        with pytest.raises(IdentityProviderError) as exc:
            await lookup_person(db, "CED", CED)

        message = str(exc.value)
        assert "datago_api_key" in message
        assert not isinstance(exc.value, IdentityNotFoundError)


class TestPosEndpoint:
    async def test_lookup_disabled_returns_immediate_warning(
        self, client, auth_headers
    ):
        """POS must fall back to manual capture, without a 5 s wait or an error.

        The seed leaves `datago_enabled=false`, so no configuration is needed
        here — and no request can leave the process.
        """
        r = await client.get(
            "/api/pos/persons/lookup",
            params={"id_type": "CED", "id_number": "0101644193"},
            headers=auth_headers,
        )
        assert r.status_code == 200
        body = r.json()
        assert body["found"] is False
        assert body["external_lookup_disabled"] is True
        assert "deshabilitada" in body["warning"]

    async def test_identity_endpoint_disabled_is_503(self, client, auth_headers):
        r = await client.get(
            "/api/pos/identity/lookup",
            params={"id_type": "CED", "id_number": "0101644193"},
            headers=auth_headers,
        )
        assert r.status_code == 503
        assert "datago_enabled" in r.json()["detail"]


class TestAutoSave:
    """The auto-save must not depend on how the unique constraint is named.

    The Alembic migration creates `uq_persons_id_type_id_number` while the
    model declares `persons_id_type_id_number_key`. A database built with
    `alembic upgrade head` (every station) and one built with `create_all`
    (the test schema) therefore disagree. Naming the constraint in
    `ON CONFLICT` broke every lookup on Naranjal (HTTP 500) while PAUTE, whose
    table got the model's name, kept working.
    """

    UNKNOWN_VALID_CEDULA = "0101644193"

    async def _rename_constraint_to_the_migration_name(self, db):
        await db.execute(text(
            "ALTER TABLE persons RENAME CONSTRAINT "
            "persons_id_type_id_number_key TO uq_persons_id_type_id_number"
        ))
        await db.commit()

    @staticmethod
    def _stub_person():
        async def _found(db, id_type, id_number):
            return PersonData(
                name="PERSONA DEL REGISTRO",
                id_type=id_type,
                id_number=id_number,
                address="DIRECCION",
                email="p@example.com",
                phone="0991112222",
            )

        return _found

    async def test_autosave_works_with_the_migration_constraint_name(
        self, client, db, auth_headers, monkeypatch
    ):
        await self._rename_constraint_to_the_migration_name(db)
        monkeypatch.setattr("app.api.persons.lookup_person", self._stub_person())

        r = await client.get(
            "/api/pos/persons/lookup",
            params={"id_type": "CED", "id_number": self.UNKNOWN_VALID_CEDULA},
            headers=auth_headers,
        )

        assert r.status_code == 200, r.text
        body = r.json()
        assert body["found"] is True
        assert body["source"] == "identity_api"
        assert body["data"]["name"] == "PERSONA DEL REGISTRO"
        assert body["data"]["person_id"] is not None

    async def test_autosave_is_idempotent(self, client, db, auth_headers, monkeypatch):
        await self._rename_constraint_to_the_migration_name(db)
        monkeypatch.setattr("app.api.persons.lookup_person", self._stub_person())

        for _ in range(2):
            r = await client.get(
                "/api/pos/persons/lookup",
                params={"id_type": "CED", "id_number": self.UNKNOWN_VALID_CEDULA},
                headers=auth_headers,
            )
            assert r.status_code == 200, r.text

        rows = (await db.execute(
            select(Person).where(Person.id_number == self.UNKNOWN_VALID_CEDULA)
        )).scalars().all()
        assert len(rows) == 1
