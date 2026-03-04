"""fix_sync_task_fk_cascade

Revision ID: fix_sync_task_cascade
Revises: 706644a8d37e
Create Date: 2025-12-25 14:00

"""
from alembic import op
import sqlalchemy as sa


revision = 'fix_sync_task_cascade'
down_revision = '706644a8d37e'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Удаляем старые внешние ключи
    op.drop_constraint('sync_tasks_wb_account_id_fkey', 'sync_tasks', type_='foreignkey')
    op.drop_constraint('fk_wb_accounts_first_sync_task', 'wb_accounts', type_='foreignkey')
    
    # Создаем внешние ключи с CASCADE для sync_tasks.wb_account_id_fkey
    op.create_foreign_key(
        'sync_tasks_wb_account_id_fkey', 'sync_tasks',
        'wb_accounts', ['wb_account_id'], ['id'],
        ondelete='CASCADE'
    )
    
    # Для fk_wb_accounts.first_sync_task_id используем referent_action='SET NULL'
    # чтобы не каскадно удалять WBAccount при удалении связанной задачи
    op.create_foreign_key(
        'fk_wb_accounts_first_sync_task', 'wb_accounts',
        'sync_tasks', ['first_sync_task_id'], ['id'],
        ondelete='SET NULL'
    )


def downgrade() -> None:
    # Удаляем новые внешние ключи
    op.drop_constraint('fk_wb_accounts_first_sync_task', 'wb_accounts', type_='foreignkey')
    op.drop_constraint('sync_tasks_wb_account_id_fkey', 'sync_tasks', type_='foreignkey')
    
    # Восстанавливаем старые внешние ключи
    op.create_foreign_key(
        'sync_tasks', ['wb_account_id'],
        'wb_accounts', ['id'],
        name='sync_tasks_wb_account_id_fkey'
    )
    
    op.create_foreign_key(
        'wb_accounts', ['first_sync_task_id'],
        'sync_tasks', ['id'],
        name='fk_wb_accounts_first_sync_task'
    )
