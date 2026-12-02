"""Money helpers — floats in cents, never a negative zero.

Why this exists: the cash summary computes a balance by adding and subtracting
floats (income, sales, expenses, deposits, transfers). When the true result is
zero the arithmetic can land on a tiny negative value (e.g. -1e-16) and
`round(-1e-16, 2)` is **`-0.0`**, which:

  · prints as "-0.00" on the shift-close receipt,
  · serializes as the string "-0.0" (Pydantic Decimal) if it reaches a Decimal
    field, and the POS then calls `.toFixed()` on a string and the page breaks.

`-0.0 == 0` is True in Python, so normalizing is a no-op arithmetically: it only
removes the sign bit.
"""

from decimal import Decimal
from typing import Any


def money(value: Any) -> float:
    """Round to 2 decimals and turn -0.0 into 0.0.

    >>> money(-1e-16)
    0.0
    >>> money("-0.0")
    0.0
    >>> money(1234.565)
    1234.56
    """
    if isinstance(value, Decimal):
        value = float(value)
    try:
        rounded = round(float(value or 0), 2)
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if rounded == 0 else rounded
