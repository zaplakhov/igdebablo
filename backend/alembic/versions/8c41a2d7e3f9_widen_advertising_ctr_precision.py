"""widen_advertising_ctr_precision

Revision ID: 8c41a2d7e3f9
Revises: 4d9b2c7a1e55
Create Date: 2026-05-06 15:05:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = "8c41a2d7e3f9"
down_revision: Union[str, None] = "4d9b2c7a1e55"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "wb_advert_stats",
        "ctr",
        existing_type=sa.Numeric(precision=5, scale=2),
        type_=sa.Numeric(precision=10, scale=4),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "wb_advert_stats",
        "ctr",
        existing_type=sa.Numeric(precision=10, scale=4),
        type_=sa.Numeric(precision=5, scale=2),
        existing_nullable=True,
    )
