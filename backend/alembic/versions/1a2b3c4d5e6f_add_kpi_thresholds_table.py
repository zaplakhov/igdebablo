"""add kpi thresholds table

Revision ID: 1a2b3c4d5e6f
Revises: 7f3c2a1d9b10
Create Date: 2026-04-29 18:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "1a2b3c4d5e6f"
down_revision: Union[str, None] = "7f3c2a1d9b10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "kpi_thresholds",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("margin_warn", sa.Numeric(precision=6, scale=2), nullable=False, server_default="20"),
        sa.Column("margin_critical", sa.Numeric(precision=6, scale=2), nullable=False, server_default="10"),
        sa.Column("drr_warn", sa.Numeric(precision=6, scale=2), nullable=False, server_default="30"),
        sa.Column("drr_critical", sa.Numeric(precision=6, scale=2), nullable=False, server_default="40"),
        sa.Column("returns_warn", sa.Numeric(precision=6, scale=2), nullable=False, server_default="8"),
        sa.Column("returns_critical", sa.Numeric(precision=6, scale=2), nullable=False, server_default="12"),
        sa.Column("logistics_warn", sa.Numeric(precision=6, scale=2), nullable=False, server_default="20"),
        sa.Column("logistics_critical", sa.Numeric(precision=6, scale=2), nullable=False, server_default="28"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_kpi_thresholds_user_id"),
    )
    op.create_index(op.f("ix_kpi_thresholds_id"), "kpi_thresholds", ["id"], unique=False)
    op.create_index(op.f("ix_kpi_thresholds_user_id"), "kpi_thresholds", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_kpi_thresholds_user_id"), table_name="kpi_thresholds")
    op.drop_index(op.f("ix_kpi_thresholds_id"), table_name="kpi_thresholds")
    op.drop_table("kpi_thresholds")
