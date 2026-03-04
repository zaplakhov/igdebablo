"""add_cashback_commission_change_and_indexes

Revision ID: add_cashback_001
Revises: 69d2a380c89e
Create Date: 2025-12-26 11:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_cashback_001'
down_revision = '69d2a380c89e'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Добавляем поле cashback_commission_change в таблицу sales_data
    op.add_column('sales_data', sa.Column('cashback_commission_change', sa.Numeric(10, 2), nullable=False, server_default='0'))

    # Создаем индексы для оптимизации запросов
    op.create_index('idx_sales_cashback_commission_change', 'sales_data', ['cashback_commission_change'])
    op.create_index('idx_sales_user_srid', 'sales_data', ['user_id', 'srid'])
    op.create_index('idx_sales_user_date_type', 'sales_data', ['user_id', 'sale_dt', 'operation_type'])


def downgrade() -> None:
    # Удаляем индексы
    op.drop_index('idx_sales_user_date_type', 'sales_data')
    op.drop_index('idx_sales_user_srid', 'sales_data')
    op.drop_index('idx_sales_cashback_commission_change', 'sales_data')

    # Удаляем поле cashback_commission_change
    op.drop_column('sales_data', 'cashback_commission_change')
