"""create_wb_advert_stats_table

Revision ID: 2c5e5627763c
Revises: add_cashback_001
Create Date: 2025-12-26 19:08:16.528450

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '2c5e5627763c'
down_revision = 'add_cashback_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Создаем таблицу wb_advert_stats для хранения рекламной статистики
    op.create_table(
        'wb_advert_stats',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('wb_account_id', sa.Integer(), nullable=False),
        sa.Column('advert_id', sa.BigInteger(), nullable=True),
        sa.Column('campaign_name', sa.String(length=255), nullable=True),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('nm_id', sa.BigInteger(), nullable=True),
        sa.Column('views', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('clicks', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('ctr', sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column('spend', sa.Numeric(precision=10, scale=2), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.ForeignKeyConstraint(['wb_account_id'], ['wb_accounts.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Создаем индексы
    op.create_index(op.f('ix_wb_advert_stats_id'), 'wb_advert_stats', ['id'], unique=False)
    op.create_index('idx_adv_nm_date', 'wb_advert_stats', ['nm_id', 'date'], unique=False)
    op.create_index('idx_adv_user_date', 'wb_advert_stats', ['user_id', 'date'], unique=False)
    op.create_index('idx_adv_wb_account_date', 'wb_advert_stats', ['wb_account_id', 'date'], unique=False)
    op.create_index(op.f('ix_wb_advert_stats_advert_id'), 'wb_advert_stats', ['advert_id'], unique=False)
    op.create_index(op.f('ix_wb_advert_stats_date'), 'wb_advert_stats', ['date'], unique=False)
    op.create_index(op.f('ix_wb_advert_stats_nm_id'), 'wb_advert_stats', ['nm_id'], unique=False)
    op.create_index(op.f('ix_wb_advert_stats_user_id'), 'wb_advert_stats', ['user_id'], unique=False)
    op.create_index(op.f('ix_wb_advert_stats_wb_account_id'), 'wb_advert_stats', ['wb_account_id'], unique=False)
    
    # Уникальный индекс для предотвращения дублей
    op.create_index('idx_adv_unique', 'wb_advert_stats', 
                    ['advert_id', 'date', 'nm_id', 'user_id', 'wb_account_id'], 
                    unique=True)


def downgrade() -> None:
    # Удаляем индексы
    op.drop_index('idx_adv_unique', table_name='wb_advert_stats')
    op.drop_index(op.f('ix_wb_advert_stats_wb_account_id'), table_name='wb_advert_stats')
    op.drop_index(op.f('ix_wb_advert_stats_user_id'), table_name='wb_advert_stats')
    op.drop_index(op.f('ix_wb_advert_stats_nm_id'), table_name='wb_advert_stats')
    op.drop_index(op.f('ix_wb_advert_stats_date'), table_name='wb_advert_stats')
    op.drop_index(op.f('ix_wb_advert_stats_advert_id'), table_name='wb_advert_stats')
    op.drop_index('idx_adv_wb_account_date', table_name='wb_advert_stats')
    op.drop_index('idx_adv_user_date', table_name='wb_advert_stats')
    op.drop_index('idx_adv_nm_date', table_name='wb_advert_stats')
    op.drop_index(op.f('ix_wb_advert_stats_id'), table_name='wb_advert_stats')
    
    # Удаляем таблицу
    op.drop_table('wb_advert_stats')

