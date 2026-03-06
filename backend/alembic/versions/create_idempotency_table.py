"""Создание таблицы idempotency_records для идемпотентности sync операций

Revision ID: create_idempotency_table
Revises:
Create Date: 2026-03-06

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'create_idempotency_table'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    """
    Создание таблицы idempotency_records

    Таблица хранит записи о выполненных операциях синхронизации
    для предотвращения дублирования при повторных запусках.
    """
    op.create_table(
        'idempotency_records',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('idempotency_key', sa.String(length=255), nullable=False),
        sa.Column('task_type', sa.String(length=50), nullable=False),
        sa.Column('wb_account_id', sa.Integer(), nullable=False),
        sa.Column('date_from', sa.Date(), nullable=False),
        sa.Column('date_to', sa.Date(), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False),
        sa.Column('result', sa.JSON(), nullable=True),
        sa.Column('records_processed', sa.Integer(), server_default='0', nullable=False),
        sa.Column('records_imported', sa.Integer(), server_default='0', nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('expires_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), onupdate=sa.func.now(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )

    # Создание индексов
    op.create_index(op.f('ix_idempotency_records_id'), 'idempotency_records', ['id'], unique=False)
    op.create_index(op.f('ix_idempotency_records_idempotency_key'), 'idempotency_records', ['idempotency_key'], unique=True)
    op.create_index(op.f('ix_idempotency_records_task_type'), 'idempotency_records', ['task_type'], unique=False)
    op.create_index(op.f('ix_idempotency_records_wb_account_id'), 'idempotency_records', ['wb_account_id'], unique=False)
    op.create_index(op.f('ix_idempotency_records_date_from'), 'idempotency_records', ['date_from'], unique=False)
    op.create_index(op.f('ix_idempotency_records_date_to'), 'idempotency_records', ['date_to'], unique=False)
    op.create_index(op.f('ix_idempotency_records_status'), 'idempotency_records', ['status'], unique=False)
    op.create_index(op.f('ix_idempotency_records_started_at'), 'idempotency_records', ['started_at'], unique=False)
    op.create_index(op.f('ix_idempotency_records_completed_at'), 'idempotency_records', ['completed_at'], unique=False)
    op.create_index(op.f('ix_idempotency_records_expires_at'), 'idempotency_records', ['expires_at'], unique=False)

    # Создание уникального ограничения для предотвращения дублей
    op.create_unique_constraint(
        'uq_idempotency_operation',
        'idempotency_records',
        ['task_type', 'wb_account_id', 'date_from', 'date_to']
    )


def downgrade():
    """Удаление таблицы idempotency_records"""
    op.drop_constraint('uq_idempotency_operation', 'idempotency_records', type_='unique')
    op.drop_index(op.f('ix_idempotency_records_expires_at'), table_name='idempotency_records')
    op.drop_index(op.f('ix_idempotency_records_completed_at'), table_name='idempotency_records')
    op.drop_index(op.f('ix_idempotency_records_started_at'), table_name='idempotency_records')
    op.drop_index(op.f('ix_idempotency_records_status'), table_name='idempotency_records')
    op.drop_index(op.f('ix_idempotency_records_date_to'), table_name='idempotency_records')
    op.drop_index(op.f('ix_idempotency_records_date_from'), table_name='idempotency_records')
    op.drop_index(op.f('ix_idempotency_records_wb_account_id'), table_name='idempotency_records')
    op.drop_index(op.f('ix_idempotency_records_task_type'), table_name='idempotency_records')
    op.drop_index(op.f('ix_idempotency_records_idempotency_key'), table_name='idempotency_records')
    op.drop_index(op.f('ix_idempotency_records_id'), table_name='idempotency_records')
    op.drop_table('idempotency_records')
