"""payment_methods: split semantics from visibility

`is_active` was answering two different questions and the collision caused real
damage (see docs/FORMAS_DE_PAGO.md):

  · CREDITO SERCOP appeared as a manual button in the POS payment screen, so a
    cash sale could be stamped as "credit" — and a credit payment never reaches
    the cash drawer (`payment_method_id == 1`), which breaks the shift count.
  · In PAUTE, 35 public-sector invoices were recorded as TARJETA and 1 as
    EFECTIVO because the credit method was inactive and the POS had no way to
    resolve it.

Two columns make the two questions explicit:

  is_counter_payment       can the cashier pick it by hand?
  credit_contract_type     which contract type does it belong to?

Seed: CREDITPU -> NO_INDEFINIDO, CREDITPR -> INDEFINIDO. Both stay is_active
(true) so the credit flow can resolve them, but neither is offered manually.

Revision ID: c9d0e1f2a3b4
Revises: b7c8d9e0f1a2
Create Date: 2026-12-06
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c9d0e1f2a3b4"
down_revision: Union[str, None] = "b7c8d9e0f1a2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "payment_methods"


def upgrade() -> None:
    op.add_column(
        TABLE,
        sa.Column(
            "is_counter_payment",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
            comment="True = offered to the cashier in the POS payment screen",
        ),
    )
    op.add_column(
        TABLE,
        sa.Column(
            "credit_contract_type",
            sa.String(length=20),
            nullable=True,
            comment="Credit-only method for this contract type (NULL = normal method)",
        ),
    )
    op.create_check_constraint(
        "ck_payment_methods_credit_contract_type",
        TABLE,
        "credit_contract_type IS NULL "
        "OR credit_contract_type IN ('INDEFINIDO', 'NO_INDEFINIDO')",
    )

    # Seed the two credit methods. Matched by code (immutable in the admin CRUD)
    # and also by name as a fallback, because a station may have created the
    # method with a different `CAJxxxxxx` code coming from the ERP.
    op.execute(
        f"""
        UPDATE {TABLE}
           SET credit_contract_type = 'NO_INDEFINIDO',
               is_counter_payment = false
         WHERE code = 'CREDITPU' OR upper(name) LIKE '%SERCOP%'
        """
    )
    op.execute(
        f"""
        UPDATE {TABLE}
           SET credit_contract_type = 'INDEFINIDO',
               is_counter_payment = false
         WHERE code = 'CREDITPR'
        """
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_payment_methods_credit_contract_type", TABLE, type_="check"
    )
    op.drop_column(TABLE, "credit_contract_type")
    op.drop_column(TABLE, "is_counter_payment")
