"""add wb classification fields and clear problem period

Revision ID: add_wb_classification_fields
Revises: 
Create Date: 2024-12-25

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_wb_classification_fields'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Проверяем существующие колонки
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    columns = [c['name'] for c in inspector.get_columns('sales_data')]
    indexes = [i['name'] for i in inspector.get_indexes('sales_data')]

    # Добавление новых полей только если они не существуют
    if 'payment_reason' not in columns:
        op.add_column('sales_data', sa.Column('payment_reason', sa.String(), nullable=True))
    if 'document_type' not in columns:
        op.add_column('sales_data', sa.Column('document_type', sa.String(), nullable=True))
    if 'return_quantity' not in columns:
        op.add_column('sales_data', sa.Column('return_quantity', sa.Integer(), server_default='0'))
    if 'srid' not in columns:
        op.add_column('sales_data', sa.Column('srid', sa.String(), nullable=True))
    if 'supply_number' not in columns:
        op.add_column('sales_data', sa.Column('supply_number', sa.String(), nullable=True))
    if 'for_pay_amount' not in columns:
        op.add_column('sales_data', sa.Column('for_pay_amount', sa.Numeric(10, 2), server_default='0'))
    if 'expense_types' not in columns:
        op.add_column('sales_data', sa.Column('expense_types', sa.String(), nullable=True))
    if 'operation_type' not in columns:
        op.add_column('sales_data', sa.Column('operation_type', sa.String(), nullable=True))

    # Создание индексов только если они не существуют
    if 'idx_sales_srid' not in indexes:
        op.create_index('idx_sales_srid', 'sales_data', ['srid'])
    if 'idx_sales_payment_reason' not in indexes:
        op.create_index('idx_sales_payment_reason', 'sales_data', ['payment_reason'])
    if 'idx_sales_operation_type' not in indexes:
        op.create_index('idx_sales_operation_type', 'sales_data', ['operation_type'])

    # Удаляем ТОЛЬКО данные за проблемный период (08.12-14.12.2025)
    op.execute("DELETE FROM sales_data WHERE sale_dt BETWEEN '2025-12-08' AND '2025-12-14'")


def downgrade():
    # Удаление индексов
    op.drop_index('idx_sales_operation_type', table_name='sales_data')
    op.drop_index('idx_sales_payment_reason', table_name='sales_data')
    op.drop_index('idx_sales_srid', table_name='sales_data')

    # Удаление полей
    op.drop_column('sales_data', 'operation_type')
    op.drop_column('sales_data', 'expense_types')
    op.drop_column('sales_data', 'for_pay_amount')
    op.drop_column('sales_data', 'supply_number')
    op.drop_column('sales_data', 'srid')
    op.drop_column('sales_data', 'return_quantity')
    op.drop_column('sales_data', 'document_type')
    op.drop_column('sales_data', 'payment_reason')
