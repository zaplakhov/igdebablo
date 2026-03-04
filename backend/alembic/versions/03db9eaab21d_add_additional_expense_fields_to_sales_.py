"""add_additional_expense_fields_to_sales_data

Revision ID: 03db9eaab21d
Revises: a27e1a9fec4a
Create Date: 2025-12-24 15:33:52.120453

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '03db9eaab21d'
down_revision = 'a27e1a9fec4a'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Добавляем новые поля для дополнительных расходов
    op.add_column('sales_data', sa.Column('storage_fee', sa.Numeric(precision=10, scale=2), nullable=False, server_default='0'))
    op.add_column('sales_data', sa.Column('penalty', sa.Numeric(precision=10, scale=2), nullable=False, server_default='0'))
    op.add_column('sales_data', sa.Column('acquiring_fee', sa.Numeric(precision=10, scale=2), nullable=False, server_default='0'))
    op.add_column('sales_data', sa.Column('advertising', sa.Numeric(precision=10, scale=2), nullable=False, server_default='0'))


def downgrade() -> None:
    # Удаляем добавленные поля
    op.drop_column('sales_data', 'advertising')
    op.drop_column('sales_data', 'acquiring_fee')
    op.drop_column('sales_data', 'penalty')
    op.drop_column('sales_data', 'storage_fee')

