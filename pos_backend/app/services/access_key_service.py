"""SRI access key generator (49-digit Clave de Acceso).

Structure (49 digits):
    01-08: Fecha DDMMAAAA
    09-10: Tipo de Comprobante (01=Factura, 04=NotaCrédito, etc.)
    11-23: RUC del emisor (13 dígitos)
    24:    Tipo de Ambiente (1=Pruebas, 2=Producción) — 1 dígito
    25-27: Establecimiento (3 dígitos)
    28-30: Punto de Emisión (3 dígitos)
    31-39: Secuencial (9 dígitos, relleno con ceros a la izquierda)
    40-47: Código Numérico (8 dígitos)
    48:    Tipo de Emisión (1=Normal) — 1 dígito
    49:    Dígito Verificador (Módulo 11)

Rules verified against 263 keys issued in production by Key49 (2026-12-08):

* **Módulo 11**: multiply the first 48 digits from right to left by the weights
  2,3,4,5,6,7 (cycling), sum, and take ``11 - (sum % 11)``. ``11`` maps to ``0``
  and ``10`` maps to **``1``**. The previous implementation returned ``0`` for
  both, which produced an invalid check digit in ~9 % of the keys (every time
  ``11 - (sum % 11) == 10``).
* **Código numérico**: neither the SRI nor Key49 validates this block — it only
  has to be constant for a given document. It used to be ``random``, so a retry
  or a reprint generated a *different* key for the same invoice. It is now
  derived deterministically from the document identity (see ``numeric_code``).
* **The key carries the emission date**, so the invoice date sent to Key49 must
  be read back from the key (``access_key_issue_date``) instead of "today":
  otherwise a document re-sent later is rejected with ``DATE_MISMATCH``.
"""

import hashlib
from datetime import date, datetime

# Mapping from doc_type string to SRI numeric code
DOC_TYPE_CODES = {
    "FACTURA": "01",
    "NOTA_CREDITO": "04",
    "NOTA_DEBITO": "05",
    "GUIA_REMISION": "06",
    "COMPROBANTE_RETENCION": "07",
}

# Namespace for the deterministic numeric code. NEVER change it: it is part of
# the identity of every key already printed (changing it would silently produce
# different keys for the same document).
NUMERIC_CODE_NAMESPACE = "powerfin-pos/sri/codigo-numerico/v1"

ACCESS_KEY_LENGTH = 49
_MODULO_11_WEIGHTS = (2, 3, 4, 5, 6, 7)


def _pad(value, width: int) -> str:
    """Zero-pad a component to the width required by the SRI layout."""
    return str(value).strip().zfill(width)


def _modulo_11(digits: str) -> int:
    """Compute the Módulo 11 check digit for the first 48 digits.

    ``11 - (sum % 11)`` with the SRI rule: ``11`` becomes ``0`` and ``10``
    becomes ``1`` (never ``0``). Verified against every key issued by Key49 in
    production for this company.
    """
    total = 0
    for index, char in enumerate(reversed(digits)):
        if not char.isdigit():
            raise ValueError(f"access key base contains a non-digit: {char!r}")
        total += int(char) * _MODULO_11_WEIGHTS[index % len(_MODULO_11_WEIGHTS)]

    result = 11 - (total % 11)
    if result == 11:
        return 0
    if result == 10:
        return 1
    return result


def numeric_code(establishment: str, emission_point: str, sequential: int | str) -> int:
    """Stable 8-digit numeric code for a document.

    Derived from ``establecimiento | punto de emisión | secuencial`` so the same
    document always produces the same access key. Deterministic on purpose:
    retries and reprints must reproduce the key that was already printed.
    """
    seed = "|".join(
        (
            NUMERIC_CODE_NAMESPACE,
            _pad(establishment, 3),
            _pad(emission_point, 3),
            _pad(sequential, 9),
        )
    )
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    return int(digest[:15], 16) % 100_000_000


def generate_access_key(
    emission_date: date,
    doc_type: str,
    ruc: str,
    sri_environment: int,
    establishment: str,
    emission_point: str,
    sequential: int,
    emission_type: int = 1,
    codigo_numerico: int | None = None,
) -> str:
    """Generate the 49-digit SRI access key.

    Args:
        emission_date: Date of emission (local date).
        doc_type: Document type code (e.g. "FACTURA", "NOTA_CREDITO").
        ruc: 13-digit RUC of the issuer.
        sri_environment: 1=PRUEBAS, 2=PRODUCCION.
        establishment: 3-digit establishment code (e.g. "001").
        emission_point: 3-digit emission point code (e.g. "004").
        sequential: Sequential number (integer, will be zero-padded to 9 digits).
        emission_type: 1=Normal (default).
        codigo_numerico: 8-digit numeric code. Defaults to the deterministic
            value for this document (see ``numeric_code``).

    Returns:
        49-digit access key string.
    """
    # 1. Fecha (8 digits: DDMMAAAA)
    fecha = emission_date.strftime("%d%m%Y")

    # 2. Tipo de Comprobante (2 digits)
    tipo = DOC_TYPE_CODES.get(doc_type.upper(), "01")

    # 3. RUC (13 digits)
    ruc_str = _pad(ruc, 13)

    # 4. Ambiente (1 digit: 1=Pruebas, 2=Producción)
    ambiente = str(sri_environment)

    # 5. Establecimiento (3 digits)
    estab = _pad(establishment, 3)

    # 6. Punto de Emisión (3 digits)
    pto_emision = _pad(emission_point, 3)

    # 7. Secuencial (9 digits, zero-padded)
    secuencial = _pad(sequential, 9)

    # 8. Código Numérico (8 digits) — deterministic per document, never random
    if codigo_numerico is None:
        codigo_numerico = numeric_code(estab, pto_emision, secuencial)
    codigo = _pad(codigo_numerico, 8)

    # 9. Tipo de Emisión (1 digit)
    tipo_emision = str(emission_type)

    # Build first 48 digits
    first_48 = (
        fecha + tipo + ruc_str + ambiente + estab
        + pto_emision + secuencial + codigo + tipo_emision
    )

    # 10. Dígito Verificador (Módulo 11)
    verificador = _modulo_11(first_48)

    return first_48 + str(verificador)


def access_key_parts(access_key: str | None) -> dict | None:
    """Split a 49-digit access key into its components.

    Returns ``None`` when the key is missing, has the wrong length or contains
    non-digits.
    """
    if not access_key:
        return None
    key = str(access_key).strip()
    if len(key) != ACCESS_KEY_LENGTH or not key.isdigit():
        return None
    return {
        "issue_date": key[0:8],
        "doc_type": key[8:10],
        "ruc": key[10:23],
        "environment": key[23],
        "establishment": key[24:27],
        "emission_point": key[27:30],
        "sequential": key[30:39],
        "numeric_code": key[39:47],
        "emission_type": key[47],
        "check_digit": key[48],
    }


def access_key_issue_date(access_key: str | None) -> date | None:
    """Emission date embedded in the key (the date the invoice was printed)."""
    parts = access_key_parts(access_key)
    if not parts:
        return None
    try:
        return datetime.strptime(parts["issue_date"], "%d%m%Y").date()
    except ValueError:
        return None


def is_valid_access_key(access_key: str | None) -> bool:
    """True when the key has the SRI shape and a correct Módulo 11 digit."""
    parts = access_key_parts(access_key)
    if not parts:
        return False
    key = str(access_key).strip()
    try:
        return _modulo_11(key[:48]) == int(parts["check_digit"])
    except ValueError:
        return False


def _normalized_date(value) -> str | None:
    """``date``/``datetime``/``YYYY-MM-DD`` → the DDMMAAAA block of the key."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime("%d%m%Y")
    if isinstance(value, date):
        return value.strftime("%d%m%Y")
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d%m%Y"):
        try:
            return datetime.strptime(text, fmt).strftime("%d%m%Y")
        except ValueError:
            continue
    return None


def access_key_mismatches(
    access_key: str | None,
    *,
    issue_date=None,
    establishment=None,
    emission_point=None,
    sequential=None,
    ruc=None,
    environment=None,
    doc_type_code=None,
    emission_type=None,
) -> list[str]:
    """Compare an access key against the data we are about to send to Key49.

    Mirrors the validations Key49 applies to a client-supplied key
    (``DV_INVALID``, ``DATE_MISMATCH``, ``DOCTYPE_MISMATCH``, ``RUC_MISMATCH``,
    ``ENV_MISMATCH``, ``SERIES_MISMATCH``, ``SEQUENCE_MISMATCH``,
    ``EMISSION_TYPE_INVALID``) so a mismatch can be reported with our own
    wording before it becomes a rejection.

    Returns an empty list when everything matches. Only the components that are
    provided are checked (``None`` skips the comparison).
    """
    parts = access_key_parts(access_key)
    if not parts:
        return ["MALFORMED: la clave no tiene 49 dígitos numéricos"]

    problems: list[str] = []

    if not is_valid_access_key(access_key):
        problems.append(
            f"DV_INVALID: dígito verificador {parts['check_digit']} "
            f"(esperado {_modulo_11(str(access_key).strip()[:48])})"
        )

    expected_date = _normalized_date(issue_date)
    if expected_date and expected_date != parts["issue_date"]:
        problems.append(
            f"DATE_MISMATCH: fecha de la clave {parts['issue_date']} ≠ {expected_date}"
        )

    if establishment and _pad(establishment, 3) != parts["establishment"]:
        problems.append(
            f"SERIES_MISMATCH: establecimiento {parts['establishment']} "
            f"≠ {_pad(establishment, 3)}"
        )

    if emission_point and _pad(emission_point, 3) != parts["emission_point"]:
        problems.append(
            f"SERIES_MISMATCH: punto de emisión {parts['emission_point']} "
            f"≠ {_pad(emission_point, 3)}"
        )

    if sequential is not None and _pad(sequential, 9) != parts["sequential"]:
        problems.append(
            f"SEQUENCE_MISMATCH: secuencial {parts['sequential']} "
            f"≠ {_pad(sequential, 9)}"
        )

    if ruc and _pad(ruc, 13) != parts["ruc"]:
        problems.append(
            f"RUC_MISMATCH: RUC de la clave {parts['ruc']} ≠ {_pad(ruc, 13)}"
        )

    if environment is not None and str(environment) != parts["environment"]:
        problems.append(
            f"ENV_MISMATCH: ambiente {parts['environment']} ≠ {environment}"
        )

    if doc_type_code and str(doc_type_code) != parts["doc_type"]:
        problems.append(
            f"DOCTYPE_MISMATCH: tipo {parts['doc_type']} ≠ {doc_type_code}"
        )

    if emission_type is not None and str(emission_type) != parts["emission_type"]:
        problems.append(
            f"EMISSION_TYPE_INVALID: tipo de emisión {parts['emission_type']} "
            f"≠ {emission_type}"
        )

    return problems
