"""merge heads after idempotency

Revision ID: 5f8d2f0c1a77
Revises: add_onboarding_completed_001, create_idempotency_table
Create Date: 2026-03-07 07:18:00.000000

"""


# revision identifiers, used by Alembic.
revision = '5f8d2f0c1a77'
down_revision = ('add_onboarding_completed_001', 'create_idempotency_table')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
