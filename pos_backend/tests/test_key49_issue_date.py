"""The invoice date sent to Key49 must come from the access key.

Key49 rejects a request whose ``issue_date`` disagrees with the access key
(``DATE_MISMATCH``). The key is what the customer already has printed, so it is
the single source of truth: a document created yesterday and re-sent today must
travel with yesterday's date.
"""

from datetime import datetime

from app.config import ECUADOR_TZ
from app.services.access_key_service import generate_access_key
from app.services.key49_service import _issue_date_from_key


def _key(emission_date):
    return generate_access_key(
        emission_date=emission_date,
        doc_type="FACTURA",
        ruc="0993230839001",
        sri_environment=2,
        establishment="002",
        emission_point="202",
        sequential=32,
        emission_type=1,
    )


def test_issue_date_comes_from_the_key():
    assert _issue_date_from_key(_key(datetime(2026, 12, 7).date())) == "2026-12-07"


def test_issue_date_survives_a_retry_days_later():
    """A retried document keeps the date that is printed on its key."""
    key = _key(datetime(2026, 12, 1).date())
    assert _issue_date_from_key(key) == "2026-12-01"


def test_missing_key_falls_back_to_today():
    today = datetime.now(ECUADOR_TZ).strftime("%Y-%m-%d")
    assert _issue_date_from_key(None) == today
    assert _issue_date_from_key("") == today


def test_malformed_key_falls_back_to_today():
    today = datetime.now(ECUADOR_TZ).strftime("%Y-%m-%d")
    assert _issue_date_from_key("no-es-una-clave") == today
    assert _issue_date_from_key("0" * 49) == today  # 00/00/0000 does not exist
