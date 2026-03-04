"""merge heads

Revision ID: 3fd84b259f15
Revises: 492a506ec65f, composite_indexes_001
Create Date: 2026-02-03 13:48:05.374196

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '3fd84b259f15'
down_revision = ('492a506ec65f', 'composite_indexes_001')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass

