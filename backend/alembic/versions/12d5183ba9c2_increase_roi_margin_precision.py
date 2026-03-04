"""increase_roi_margin_precision

Revision ID: 12d5183ba9c2
Revises: e672c0b7f825
Create Date: 2025-12-24 09:48:00.026138

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '12d5183ba9c2'
down_revision = 'e672c0b7f825'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Увеличиваем precision для roi и margin с Numeric(5,2) до Numeric(10,2)
    # Это позволит хранить значения больше 999.99 (например, ROI может быть -1838.40%)
    op.alter_column('sales_data', 'roi',
                    existing_type=sa.Numeric(precision=5, scale=2),
                    type_=sa.Numeric(precision=10, scale=2),
                    existing_nullable=True)
    op.alter_column('sales_data', 'margin',
                    existing_type=sa.Numeric(precision=5, scale=2),
                    type_=sa.Numeric(precision=10, scale=2),
                    existing_nullable=True)


def downgrade() -> None:
    # Возвращаем обратно к Numeric(5,2)
    # ВНИМАНИЕ: это может привести к ошибкам, если есть значения больше 999.99
    op.alter_column('sales_data', 'roi',
                    existing_type=sa.Numeric(precision=10, scale=2),
                    type_=sa.Numeric(precision=5, scale=2),
                    existing_nullable=True)
    op.alter_column('sales_data', 'margin',
                    existing_type=sa.Numeric(precision=10, scale=2),
                    type_=sa.Numeric(precision=5, scale=2),
                    existing_nullable=True)

