"""merge_heads

Revision ID: 492a506ec65f
Revises: 2c5e5627763c, add_wb_classification_fields, fix_sync_task_cascade
Create Date: 2025-12-26 19:11:31.289112

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '492a506ec65f'
down_revision = ('2c5e5627763c', 'add_wb_classification_fields', 'fix_sync_task_cascade')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass

