"""External identity lookup service — Sercobaco (CED) and SRI (RUC) via DATAGO.

Configuration lives in `system_config` (one row per key), never in the code:

| key                       | example                       | meaning                                              |
|---------------------------|-------------------------------|------------------------------------------------------|
| `datago_enabled`          | `true` / `false`              | master switch; when off, no HTTP call is made at all |
| `datago_api_key`          | `dgo_...`                     | secret sent as `X-API-Key`                           |
| `datago_base_url`         | `http://131.161.221.131:2356` | provider base URL                                    |
| `datago_endpoint_profile` | `BASIC` (default) / `ALL`     | report profile in the path                           |
| `datago_timeout_seconds`  | `5`                           | HTTP timeout                                         |

Endpoint shape: `{base_url}/v1/info/{profile}/{broker}/{id_number}`
(`broker` = `sercobaco` for CED, `sri` for RUC).

Switched off (`datago_enabled` false or missing) means: **no request to the
provider at all**. The caller gets `IdentityDisabledError`, which is a
configuration state, not a provider outage.
"""

from typing import Optional

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# Fallbacks for the non-secret values only. The API key has NO fallback:
# a missing key must fail visibly, never silently reuse a value baked into code.
DEFAULT_BASE_URL = "http://131.161.221.131:2356"
DEFAULT_PROFILE = "BASIC"
DEFAULT_TIMEOUT_SECONDS = 5.0

CONFIG_KEYS = (
    "datago_enabled",
    "datago_api_key",
    "datago_base_url",
    "datago_endpoint_profile",
    "datago_timeout_seconds",
)

_TRUTHY = {"true", "1", "yes", "si", "sí", "on"}


class IdentityLookupError(Exception):
    """Raised when the identity API fails or returns no data."""


class IdentityDisabledError(IdentityLookupError):
    """DATAGO is switched off for this station (`datago_enabled` false/missing).

    Not a failure: it is a configuration decision. Callers must not present it
    as a provider outage, and must never call the provider in this case.
    """


class IdentityNotFoundError(IdentityLookupError):
    """The registry answered: this identification does NOT exist.

    Key49 rejects these documents ("Invalid identification for type 04/05"), so
    the numbers must never be accepted — the dispatcher has to ask again.
    """


class IdentityProviderError(IdentityLookupError):
    """The provider itself is unavailable (network, contract, timeout).

    It says nothing about the identification: it must not be treated as
    "does not exist", and the failure has to stay visible to the user.
    """


class PersonData:
    """Normalized person data from identity APIs."""

    def __init__(
        self,
        name: str,
        id_type: str,
        id_number: str,
        address: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
    ):
        self.name = name
        self.id_type = id_type
        self.id_number = id_number
        self.address = address
        self.email = email
        self.phone = phone

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "id_type": self.id_type,
            "id_number": self.id_number,
            "address": self.address,
            "email": self.email,
            "phone": self.phone,
        }


async def _get_datago_config(db: AsyncSession) -> dict:
    """Read the DATAGO configuration from `system_config`.

    Read on every call (same pattern as Key49): one primary-key lookup is
    cheaper than a cache that goes stale when an operator flips the switch.
    """
    from app.models.company import SystemConfig

    result = await db.execute(
        select(SystemConfig).where(SystemConfig.key.in_(CONFIG_KEYS))
    )
    raw = {c.key: (c.value or "").strip() for c in result.scalars().all()}

    try:
        timeout = float(raw.get("datago_timeout_seconds") or DEFAULT_TIMEOUT_SECONDS)
    except ValueError:
        timeout = DEFAULT_TIMEOUT_SECONDS

    return {
        "enabled": raw.get("datago_enabled", "").lower() in _TRUTHY,
        "api_key": raw.get("datago_api_key", ""),
        "base_url": (raw.get("datago_base_url") or DEFAULT_BASE_URL).rstrip("/"),
        "profile": (raw.get("datago_endpoint_profile") or DEFAULT_PROFILE).upper(),
        "timeout": timeout,
    }


async def lookup_person(
    db: AsyncSession, id_type: str, id_number: str
) -> PersonData:
    """
    Look up a person by ID type and number using the external DATAGO API.

    Args:
        db: session used to read the configuration (`system_config`)
        id_type: "CED" (Sercobaco) or "RUC" (SRI)
        id_number: The identification number

    Returns:
        PersonData with name, address, etc.

    Raises:
        IdentityDisabledError: DATAGO is off for this station — nothing was sent
        IdentityNotFoundError: the registry says the number does not exist
        IdentityProviderError: provider unreachable / not configured / error
    """
    if id_type not in ("CED", "RUC"):
        raise IdentityLookupError(f"Tipo de documento no soportado: {id_type}")

    cfg = await _get_datago_config(db)

    # Switch off = no network activity, no timeout, no billed query.
    if not cfg["enabled"]:
        raise IdentityDisabledError(
            "Consulta automática deshabilitada (datago_enabled=false)"
        )

    if not cfg["api_key"]:
        raise IdentityProviderError(
            "DATAGO está habilitado pero falta 'datago_api_key' en system_config"
        )

    broker = "sercobaco" if id_type == "CED" else "sri"
    url = (
        f"{cfg['base_url']}/v1/info/{cfg['profile']}/{broker}/{id_number}"
    )

    async with httpx.AsyncClient(timeout=cfg["timeout"]) as client:
        try:
            response = await client.get(
                url,
                headers={"X-API-Key": cfg["api_key"]},
            )
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPStatusError as e:
            # 404 = the identity API answers "not in the registry". Any other
            # status is a provider problem, not a verdict on the number.
            if e.response.status_code == 404:
                raise IdentityNotFoundError(
                    f"No existe en el registro: {id_number}"
                ) from e
            if e.response.status_code in (401, 403):
                raise IdentityProviderError(
                    f"DATAGO rechazó la credencial (HTTP {e.response.status_code}). "
                    "Revisar 'datago_api_key' en system_config."
                ) from e
            raise IdentityProviderError(
                f"Servicio de identidad no disponible (HTTP {e.response.status_code})"
            ) from e
        except httpx.HTTPError as e:
            raise IdentityProviderError(
                f"Error de conexión al servicio de identidad: {e}"
            ) from e
        except Exception as e:
            raise IdentityProviderError(f"Error inesperado: {e}") from e

    if not data.get("successful"):
        msg = data.get("message", "Error desconocido")
        # "no encontrado" is a verdict; anything else (contract expired, token,
        # 5xx, malformed upstream body) is a provider failure — never a verdict.
        if "no encontrado" in msg.lower() or "not found" in msg.lower():
            raise IdentityNotFoundError(f"No existe en el registro: {msg}")
        raise IdentityProviderError(f"Consulta fallida: {msg}")

    if id_type == "CED":
        return _parse_ced_data(data, id_number)
    else:
        return _parse_ruc_data(data, id_number)


def _parse_ced_data(data: dict, cedula: str) -> PersonData:
    """Extract person data from Sercobaco CED response."""
    inner = data.get("data", {})

    # Find the matching person data (d_datos = the searched person)
    datos = inner.get("d_datos") or inner.get("c_datos") or {}

    name = datos.get("d_nombre") or datos.get("c_nombre") or datos.get("d_razon", "")
    domicilio = datos.get("d_domicilio") or datos.get("c_domicilio", "")

    if not name:
        name = datos.get("d_razon", "")

    if not name:
        # Cannot distinguish "unknown cédula" from a provider hiccup here:
        # Sercobaco answers empty for both. Treat it as a provider failure so a
        # locally valid cédula is never blocked (module-10 already validated it).
        raise IdentityProviderError("No se encontraron datos para esta cédula")

    # Extract email — format: "email1||email2" → take first
    email = None
    emails_list = inner.get("d_emails") or []
    if emails_list:
        raw = emails_list[0].get("email", "")
        if raw:
            email = raw.split("||")[0].strip()

    # Extract phone — format: "0993832368||072587794" → take first
    phone = None
    phones_list = inner.get("d_telefonos") or []
    if phones_list:
        raw = phones_list[0].get("telefono", "")
        if raw:
            phone = raw.split("||")[0].strip()

    address = domicilio if domicilio else None

    return PersonData(
        name=name.strip(),
        id_type="CED",
        id_number=cedula,
        address=address,
        email=email,
        phone=phone,
    )


def _parse_ruc_data(data: dict, ruc: str) -> PersonData:
    """Extract person data from SRI RUC response."""
    inner = data.get("data", {})
    contrib = inner.get("contribuyente", {})

    name = contrib.get("razonSocial", "")
    if not name:
        raise IdentityNotFoundError("El SRI no devolvió datos para este RUC")

    # Get first establishment address (prefer MATRIZ)
    establecimientos = inner.get("establecimientos", [])
    address = None
    for est in establecimientos:
        direccion = est.get("direccionCompleta", "")
        if direccion:
            address = direccion
            # Prefer the MATRIZ if available
            if est.get("matriz") == "SI":
                break

    return PersonData(
        name=name.strip(),
        id_type="RUC",
        id_number=ruc,
        address=address,
        email=None,
        phone=None,
    )
