"""add onboarding_completed to user

Revision ID: add_onboarding_completed_001
Revises: 492a506ec65f
Create Date: 2026-02-05

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_onboarding_completed_001'
down_revision = '45899b2086d6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Добавляем поле onboarding_completed с значением False по умолчанию
    op.add_column('users', sa.Column('onboarding_completed', sa.Boolean(), nullable=False, server_default=sa.text('FALSE')))
    
    # Для существующих пользователей с подключенным WB аккаунтом устанавливаем onboarding_completed = True
    op.execute("""
        UPDATE users 
        SET onboarding_completed = TRUE 
        WHERE id IN (
            SELECT DISTINCT user_id FROM wb_accounts WHERE is_active = TRUE
        )
    """)


def downgrade() -> None:
    op.drop_column('users', 'onboarding_completed')
