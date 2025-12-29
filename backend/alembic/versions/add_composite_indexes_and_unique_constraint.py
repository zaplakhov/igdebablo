"""add composite indexes and unique constraint

Revision ID: composite_indexes_001
Revises: ce0c8a7b3c33
Create Date: 2025-01-XX XX:XX:XX.XXXXXX

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'composite_indexes_001'
down_revision = '2c5e5627763c'  # Последняя миграция (create_wb_advert_stats_table)
branch_labels = None
depends_on = None


def upgrade():
    # Создаем составные индексы для оптимизации частых запросов
    op.create_index(
        'idx_sales_user_date_composite',
        'sales_data',
        ['user_id', 'sale_dt'],
        unique=False
    )
    
    op.create_index(
        'idx_sales_account_date_composite',
        'sales_data',
        ['wb_account_id', 'sale_dt'],
        unique=False
    )
    
    op.create_index(
        'idx_sales_user_category_date_composite',
        'sales_data',
        ['user_id', 'category', 'sale_dt'],
        unique=False
    )
    
    # Создаем уникальный индекс на (wb_account_id, srid) для предотвращения дубликатов
    # Используем частичный индекс, так как srid может быть NULL
    op.create_index(
        'idx_sales_account_srid_unique',
        'sales_data',
        ['wb_account_id', 'srid'],
        unique=True,
        postgresql_where=sa.text('srid IS NOT NULL')
    )


def downgrade():
    # Удаляем индексы в обратном порядке
    op.drop_index('idx_sales_account_srid_unique', table_name='sales_data')
    op.drop_index('idx_sales_user_category_date_composite', table_name='sales_data')
    op.drop_index('idx_sales_account_date_composite', table_name='sales_data')
    op.drop_index('idx_sales_user_date_composite', table_name='sales_data')

