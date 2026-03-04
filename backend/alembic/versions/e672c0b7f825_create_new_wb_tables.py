"""create_new_wb_tables

Revision ID: e672c0b7f825
Revises: ce0c8a7b3c33
Create Date: 2025-12-24 08:33:18.503599

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e672c0b7f825'
down_revision = 'ce0c8a7b3c33'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Создание таблицы shops (магазины пользователей)
    op.create_table(
        'shops',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('api_key', sa.String(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('last_sync_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_shops_id'), 'shops', ['id'], unique=False)
    op.create_index('ix_shops_user_id', 'shops', ['user_id'], unique=False)
    
    # Создание таблицы wb_sales_report (детализация продаж)
    op.create_table(
        'wb_sales_report',
        sa.Column('rrd_id', sa.String(), nullable=False),
        sa.Column('shop_id', sa.Integer(), nullable=False),
        sa.Column('realizationreport_id', sa.String(), nullable=True),
        sa.Column('date_from', sa.Date(), nullable=False),
        sa.Column('date_to', sa.Date(), nullable=False),
        sa.Column('nm_id', sa.String(), nullable=False),
        sa.Column('sa_name', sa.String(), nullable=True),
        sa.Column('barcode', sa.String(), nullable=True),
        sa.Column('doc_type_name', sa.String(), nullable=True),
        sa.Column('retail_amount', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('ppvz_for_pay', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('delivery_rub', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('penalty', sa.Numeric(precision=10, scale=2), nullable=False, server_default='0'),
        sa.Column('commission_percent', sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['shop_id'], ['shops.id'], ),
        sa.PrimaryKeyConstraint('rrd_id', 'shop_id')
    )
    # Создаем индексы только если они не существуют
    try:
        op.create_index('idx_shop_date_sales', 'wb_sales_report', ['shop_id', 'date_from', 'date_to'], unique=False)
    except Exception:
        pass  # Индекс уже существует
    try:
        op.create_index('idx_shop_nm_id_sales', 'wb_sales_report', ['shop_id', 'nm_id'], unique=False)
    except Exception:
        pass  # Индекс уже существует
    try:
        op.create_index('idx_doc_type', 'wb_sales_report', ['shop_id', 'doc_type_name'], unique=False)
    except Exception:
        pass  # Индекс уже существует
    op.create_index(op.f('ix_wb_sales_report_shop_id'), 'wb_sales_report', ['shop_id'], unique=False)
    op.create_index(op.f('ix_wb_sales_report_realizationreport_id'), 'wb_sales_report', ['realizationreport_id'], unique=False)
    op.create_index(op.f('ix_wb_sales_report_date_from'), 'wb_sales_report', ['date_from'], unique=False)
    op.create_index(op.f('ix_wb_sales_report_date_to'), 'wb_sales_report', ['date_to'], unique=False)
    op.create_index(op.f('ix_wb_sales_report_nm_id'), 'wb_sales_report', ['nm_id'], unique=False)
    op.create_index(op.f('ix_wb_sales_report_sa_name'), 'wb_sales_report', ['sa_name'], unique=False)
    op.create_index(op.f('ix_wb_sales_report_doc_type_name'), 'wb_sales_report', ['doc_type_name'], unique=False)
    
    # Создание таблицы wb_storage (хранение)
    op.create_table(
        'wb_storage',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('shop_id', sa.Integer(), nullable=False),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('nm_id', sa.String(), nullable=False),
        sa.Column('warehouse_name', sa.String(), nullable=False),
        sa.Column('amount', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['shop_id'], ['shops.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('date', 'nm_id', 'warehouse_name', 'shop_id', name='uq_storage_date_nm_warehouse_shop')
    )
    # Создаем индексы только если они не существуют
    try:
        op.create_index('idx_shop_date_storage', 'wb_storage', ['shop_id', 'date'], unique=False)
    except Exception:
        pass  # Индекс уже существует
    try:
        op.create_index('idx_shop_nm_id_storage', 'wb_storage', ['shop_id', 'nm_id'], unique=False)
    except Exception:
        pass  # Индекс уже существует
    op.create_index(op.f('ix_wb_storage_id'), 'wb_storage', ['id'], unique=False)
    op.create_index(op.f('ix_wb_storage_shop_id'), 'wb_storage', ['shop_id'], unique=False)
    op.create_index(op.f('ix_wb_storage_date'), 'wb_storage', ['date'], unique=False)
    op.create_index(op.f('ix_wb_storage_nm_id'), 'wb_storage', ['nm_id'], unique=False)


def downgrade() -> None:
    # Удаление таблиц в обратном порядке
    op.drop_index(op.f('ix_wb_storage_nm_id'), table_name='wb_storage')
    op.drop_index(op.f('ix_wb_storage_date'), table_name='wb_storage')
    op.drop_index(op.f('ix_wb_storage_shop_id'), table_name='wb_storage')
    op.drop_index(op.f('ix_wb_storage_id'), table_name='wb_storage')
    op.drop_index('idx_shop_nm_id', table_name='wb_storage')
    op.drop_index('idx_shop_date', table_name='wb_storage')
    op.drop_table('wb_storage')
    
    op.drop_index(op.f('ix_wb_sales_report_doc_type_name'), table_name='wb_sales_report')
    op.drop_index(op.f('ix_wb_sales_report_sa_name'), table_name='wb_sales_report')
    op.drop_index(op.f('ix_wb_sales_report_nm_id'), table_name='wb_sales_report')
    op.drop_index(op.f('ix_wb_sales_report_date_to'), table_name='wb_sales_report')
    op.drop_index(op.f('ix_wb_sales_report_date_from'), table_name='wb_sales_report')
    op.drop_index(op.f('ix_wb_sales_report_realizationreport_id'), table_name='wb_sales_report')
    op.drop_index(op.f('ix_wb_sales_report_shop_id'), table_name='wb_sales_report')
    op.drop_index('idx_doc_type', table_name='wb_sales_report')
    op.drop_index('idx_shop_nm_id', table_name='wb_sales_report')
    op.drop_index('idx_shop_date', table_name='wb_sales_report')
    op.drop_table('wb_sales_report')
    
    op.drop_index('ix_shops_user_id', table_name='shops')
    op.drop_index(op.f('ix_shops_id'), table_name='shops')
    op.drop_table('shops')

