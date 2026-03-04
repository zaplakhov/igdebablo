"""Add sync_log table for API call tracking

Revision ID: 45899b2086d6
Revises: 3fd84b259f15
Create Date: 2026-02-04 11:24:37.515616

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '45899b2086d6'
down_revision = '3fd84b259f15'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create sync_logs table
    op.create_table('sync_logs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('wb_account_id', sa.Integer(), nullable=False),
    sa.Column('endpoint', sa.String(length=50), nullable=False),
    sa.Column('date_from', sa.Date(), nullable=True),
    sa.Column('date_to', sa.Date(), nullable=True),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('records_fetched', sa.Integer(), nullable=True),
    sa.Column('records_created', sa.Integer(), nullable=True),
    sa.Column('records_updated', sa.Integer(), nullable=True),
    sa.Column('records_skipped', sa.Integer(), nullable=True),
    sa.Column('error_message', sa.Text(), nullable=True),
    sa.Column('error_code', sa.String(length=50), nullable=True),
    sa.Column('api_response_time_ms', sa.Integer(), nullable=True),
    sa.Column('rate_limit_remaining', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=True),
    sa.Column('started_at', sa.DateTime(), nullable=True),
    sa.Column('completed_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['wb_account_id'], ['wb_accounts.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_sync_log_account_endpoint', 'sync_logs', ['wb_account_id', 'endpoint'], unique=False)
    op.create_index('idx_sync_log_created', 'sync_logs', ['created_at'], unique=False)
    op.create_index('idx_sync_log_status', 'sync_logs', ['status'], unique=False)
    op.create_index(op.f('ix_sync_logs_id'), 'sync_logs', ['id'], unique=False)
    op.create_index(op.f('ix_sync_logs_wb_account_id'), 'sync_logs', ['wb_account_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_sync_logs_wb_account_id'), table_name='sync_logs')
    op.drop_index(op.f('ix_sync_logs_id'), table_name='sync_logs')
    op.drop_index('idx_sync_log_status', table_name='sync_logs')
    op.drop_index('idx_sync_log_created', table_name='sync_logs')
    op.drop_index('idx_sync_log_account_endpoint', table_name='sync_logs')
    op.drop_table('sync_logs')
