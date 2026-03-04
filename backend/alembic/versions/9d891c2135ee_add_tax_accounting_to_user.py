"""add_tax_accounting_to_user

Revision ID: 9d891c2135ee
Revises: 03db9eaab21d
Create Date: 2025-12-24 19:06:46.744286

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '9d891c2135ee'
down_revision = '03db9eaab21d'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Добавляем поле налогового учета
    op.add_column('users', sa.Column('tax_accounting', sa.String(), nullable=True))


def downgrade() -> None:
    # Удаляем поле налогового учета
    op.drop_column('users', 'tax_accounting')

