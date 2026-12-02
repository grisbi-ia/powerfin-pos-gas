"""widen persons.id_number to 20 chars (passport / foreign documents)

Cédula (10) and RUC (13) fit in the old varchar(13). Passports (SRI type 06)
and foreign documents (SRI type 08) are accepted by Key49 up to 20 characters,
so the column must hold them.

Revision ID: b7c8d9e0f1a2
Revises: a1b2c3d4e5f6
Create Date: 2026-12-02
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b7c8d9e0f1a2"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "persons",
        "id_number",
        existing_type=sa.String(length=13),
        type_=sa.String(length=20),
        existing_nullable=True,
    )


def downgrade() -> None:
    # Refuse to truncate silently: a row with more than 13 chars would lose data.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM persons WHERE length(id_number) > 13) THEN
                RAISE EXCEPTION
                    'No se puede revertir: hay persons.id_number de más de 13 caracteres';
            END IF;
        END $$;
        """
    )
    op.alter_column(
        "persons",
        "id_number",
        existing_type=sa.String(length=20),
        type_=sa.String(length=13),
        existing_nullable=True,
    )
