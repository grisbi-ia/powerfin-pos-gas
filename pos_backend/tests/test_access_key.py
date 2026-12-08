"""Tests for SRI access key generation."""

import pytest
from datetime import date
from app.services.access_key_service import (
    DOC_TYPE_CODES,
    _modulo_11,
    access_key_issue_date,
    access_key_mismatches,
    access_key_parts,
    generate_access_key,
    is_valid_access_key,
    numeric_code,
)


class TestAccessKey:
    """Test the 49-digit SRI access key generator."""

    def test_generates_49_digits(self):
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )
        assert len(key) == 49
        assert key.isdigit()

    def test_date_format_ddmmaaaa(self):
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )
        assert key[:8] == "08062026"

    def test_tipo_comprobante_factura(self):
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )
        assert key[8:10] == "01"

    def test_ruc_13_digits(self):
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )
        assert key[10:23] == "0190379760001"

    def test_ambiente_1_digit_produccion(self):
        """Ambiente is 1 digit: 1=Pruebas, 2=Produccion."""
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )
        # Position 23 (0-indexed) = ambiente, 1 digit
        assert key[23] == "2"

    def test_ambiente_1_digit_pruebas(self):
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=1,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )
        assert key[23] == "1"

    def test_establecimiento(self):
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )
        # Positions 24-27 (0-indexed: 24:27)
        assert key[24:27] == "001"

    def test_punto_emision(self):
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )
        # Positions 27-30 (0-indexed: 27:30)
        assert key[27:30] == "004"

    def test_secuencial_9_digits(self):
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )
        # Positions 30-39 (0-indexed: 30:39)
        assert key[30:39] == "000000018"

    def test_codigo_numerico_8_digits_deterministic(self):
        """Código numérico must be 8 digits, derived from the document (not the sequential)."""
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )
        # Positions 39-47 (0-indexed: 39:47), 8 digits
        codigo = key[39:47]
        assert len(codigo) == 8
        assert codigo.isdigit()
        # Must NOT equal sequential (the bug: was "00000018" = sequential)
        assert codigo != "00000018"
        # Deterministic: the same document always yields the same key, so a
        # retry or a reprint can never change an already printed key.
        assert key == generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )

    def test_tipo_emision_at_position_47(self):
        """Tipo de Emision is at position 47 (0-indexed), 1 digit."""
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )
        assert key[47] == "1"

    def test_verificador_at_position_48(self):
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )
        verificador = int(key[48])
        assert 0 <= verificador <= 9

    def test_full_structure(self):
        """Verify the complete structure matches SRI spec."""
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
        )
        assert len(key) == 49
        # Verify each segment
        assert key[0:8] == "08062026"        # fecha
        assert key[8:10] == "01"             # tipo comprobante
        assert key[10:23] == "0190379760001" # ruc
        assert key[23] == "2"                # ambiente (1 digit)
        assert key[24:27] == "001"           # establecimiento
        assert key[27:30] == "004"           # punto emisión
        assert key[30:39] == "000000018"     # secuencial
        assert len(key[39:47]) == 8          # código numérico (8 random digits)
        assert key[39:47].isdigit()
        assert key[47] == "1"                # tipo emisión (1 digit)
        # key[48] = dígito verificador

    def test_all_doc_types(self):
        for doc_type, code in DOC_TYPE_CODES.items():
            key = generate_access_key(
                emission_date=date(2026, 6, 8),
                doc_type=doc_type,
                ruc="0190379760001",
                sri_environment=2,
                establishment="001",
                emission_point="004",
                sequential=1,
                emission_type=1,
            )
            assert key[8:10] == code

    def test_ruc_pads_to_13(self):
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="123",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=1,
            emission_type=1,
        )
        assert key[10:23] == "0000000000123"

    def test_modulo_11_known_case(self):
        result = _modulo_11("412615330000000000000000000000000000000000000000")
        assert 0 <= result <= 9

    def test_custom_codigo_numerico(self):
        key = generate_access_key(
            emission_date=date(2026, 6, 8),
            doc_type="FACTURA",
            ruc="0190379760001",
            sri_environment=2,
            establishment="001",
            emission_point="004",
            sequential=18,
            emission_type=1,
            codigo_numerico=99999999,
        )
        assert key[39:47] == "99999999"


# ── Módulo 11: regla 11 → 0, 10 → 1 (v0.47.0) ───────────────────────
#
# Vectores tomados de claves REALES emitidas y aceptadas en producción por
# Key49 (2026-12-08). La implementación anterior devolvía 0 cuando
# `11 - (suma % 11) == 10`, y eso invalidaba ~9 % de nuestras claves.

PRODUCTION_KEYS = [
    # (clave, 11 - (suma % 11), dígito verificador esperado)
    ("0712202601099323083900120022020000000536305008811", 1, 1),
    ("0712202601099323083900120022020000000102878056012", 2, 2),
    ("0712202601099323083900120022020000000203778436013", 3, 3),
    ("0712202601099323083900120022030000000119781087914", 4, 4),
    ("0712202601099323083900120022020000000559252716215", 5, 5),
    ("0712202601099323083900120022020000000507776070916", 6, 6),
    ("0712202601099323083900120022030000000036214701617", 7, 7),
    ("0712202601099323083900120022020000000145860253318", 8, 8),
    ("0712202601099323083900120022020000000321332722619", 9, 9),
    ("0712202601099323083900120022020000000823892957511", 10, 1),   # 10 → 1
    ("0712202601099323083900120022020000000449192737110", 11, 0),   # 11 → 0
]


class TestModulo11Rule:
    """The SRI check digit rule, pinned with production vectors."""

    @pytest.mark.parametrize("key,remainder,expected", PRODUCTION_KEYS)
    def test_check_digit_matches_production(self, key, remainder, expected):
        assert len(key) == 49
        assert _modulo_11(key[:48]) == expected
        assert int(key[48]) == expected

    def test_remainder_10_maps_to_1_not_0(self):
        """The old bug: `11 - (suma % 11) == 10` returned 0 instead of 1."""
        key = "0712202601099323083900120022020000000823892957511"
        assert key[48] == "1"
        assert _modulo_11(key[:48]) == 1

    def test_remainder_11_maps_to_0(self):
        key = "0712202601099323083900120022020000000449192737110"
        assert key[48] == "0"
        assert _modulo_11(key[:48]) == 0

    def test_generated_key_is_always_valid(self):
        """No emission date/sequence may produce an invalid check digit."""
        for day in (1, 9, 10, 11, 19, 28, 29, 30, 31):
            for sequential in range(1, 120):
                key = generate_access_key(
                    emission_date=date(2026, 12, day),
                    doc_type="FACTURA",
                    ruc="0993230839001",
                    sri_environment=2,
                    establishment="002",
                    emission_point="202",
                    sequential=sequential,
                    emission_type=1,
                )
                assert is_valid_access_key(key), key


class TestDeterministicKey:
    """Reproducibility: the same document must always give the same key."""

    def _key(self, sequential=32, establishment="002", emission_point="202"):
        return generate_access_key(
            emission_date=date(2026, 12, 7),
            doc_type="FACTURA",
            ruc="0993230839001",
            sri_environment=2,
            establishment=establishment,
            emission_point=emission_point,
            sequential=sequential,
            emission_type=1,
        )

    def test_same_document_same_key(self):
        assert self._key() == self._key()

    def test_different_sequential_different_key(self):
        assert self._key(sequential=32) != self._key(sequential=33)

    def test_different_emission_point_different_key(self):
        assert self._key(emission_point="202") != self._key(emission_point="203")

    def test_numeric_code_is_stable_and_padded(self):
        code = numeric_code("2", "202", 32)  # components are zero-padded
        assert code == numeric_code("002", "202", "000000032")
        assert 0 <= code <= 99_999_999
        assert f"{code:08d}" in self._key()

    def test_explicit_numeric_code_still_wins(self):
        key = generate_access_key(
            emission_date=date(2026, 12, 7),
            doc_type="FACTURA",
            ruc="0993230839001",
            sri_environment=2,
            establishment="002",
            emission_point="202",
            sequential=32,
            emission_type=1,
            codigo_numerico=12345678,
        )
        assert key[39:47] == "12345678"
        assert is_valid_access_key(key)


class TestKeyParsing:
    """Read back what the key says: the invoice date lives inside it."""

    KEY = "0712202601099323083900120022020000000321332722619"

    def test_parts(self):
        parts = access_key_parts(self.KEY)
        assert parts == {
            "issue_date": "07122026",
            "doc_type": "01",
            "ruc": "0993230839001",
            "environment": "2",
            "establishment": "002",
            "emission_point": "202",
            "sequential": "000000032",
            "numeric_code": "13327226",
            "emission_type": "1",
            "check_digit": "9",
        }

    def test_issue_date(self):
        assert access_key_issue_date(self.KEY) == date(2026, 12, 7)
        assert access_key_issue_date(None) is None
        assert access_key_issue_date("") is None
        assert access_key_issue_date("no-es-una-clave") is None
        # Impossible date inside a well-formed key
        assert access_key_issue_date("99132026" + "0" * 41) is None

    def test_roundtrip(self):
        key = generate_access_key(
            emission_date=date(2026, 12, 8),
            doc_type="FACTURA",
            ruc="0993230839001",
            sri_environment=2,
            establishment="002",
            emission_point="202",
            sequential=223,
            emission_type=1,
        )
        assert access_key_issue_date(key) == date(2026, 12, 8)

    def test_valid_production_keys(self):
        for key, _, _ in PRODUCTION_KEYS:
            assert is_valid_access_key(key), key

    def test_rejects_bad_keys(self):
        assert not is_valid_access_key(None)
        assert not is_valid_access_key("")
        assert not is_valid_access_key(self.KEY[:48])                  # too short
        assert not is_valid_access_key(self.KEY + "0")                 # too long
        assert not is_valid_access_key(self.KEY[:-1] + "X")            # non-digit
        # Wrong check digit (the 10 → 0 bug)
        assert not is_valid_access_key(self.KEY[:-1] + "0")


class TestMismatches:
    """Local pre-flight: mirror the validations Key49 applies to our key."""

    KEY = "0712202601099323083900120022020000000321332722619"

    def _check(self, **overrides):
        args = dict(
            issue_date="2026-12-07",
            establishment="002",
            emission_point="202",
            sequential=32,
            ruc="0993230839001",
            environment=2,
            doc_type_code="01",
            emission_type=1,
        )
        args.update(overrides)
        return access_key_mismatches(self.KEY, **args)

    def test_matching_key_has_no_problems(self):
        assert self._check() == []
        # Accepts date objects and the DDMMAAAA form too
        assert self._check(issue_date=date(2026, 12, 7)) == []
        assert self._check(issue_date="07122026") == []

    def test_unpadded_components_are_normalized(self):
        assert self._check(establishment="2", emission_point="202", sequential="32") == []

    @pytest.mark.parametrize("override,expected", [
        ({"issue_date": "2026-12-08"}, "DATE_MISMATCH"),
        ({"establishment": "003"}, "SERIES_MISMATCH"),
        ({"emission_point": "501"}, "SERIES_MISMATCH"),
        ({"sequential": 33}, "SEQUENCE_MISMATCH"),
        ({"ruc": "1790012345001"}, "RUC_MISMATCH"),
        ({"environment": 1}, "ENV_MISMATCH"),
        ({"doc_type_code": "04"}, "DOCTYPE_MISMATCH"),
        ({"emission_type": 2}, "EMISSION_TYPE_INVALID"),
    ])
    def test_each_component_is_checked(self, override, expected):
        problems = self._check(**override)
        assert any(p.startswith(expected) for p in problems), problems

    def test_wrong_check_digit_is_reported(self):
        bad = self.KEY[:-1] + "0"
        problems = access_key_mismatches(bad, issue_date="2026-12-07")
        assert any(p.startswith("DV_INVALID") for p in problems)

    def test_malformed_key(self):
        assert access_key_mismatches(None) == [
            "MALFORMED: la clave no tiene 49 dígitos numéricos"
        ]
        assert access_key_mismatches("123") == [
            "MALFORMED: la clave no tiene 49 dígitos numéricos"
        ]
