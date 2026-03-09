"""set admin email as primary superadmin

Revision ID: b8f9e1c2d3a4
Revises: 9a6f3c1b8d2e
Create Date: 2026-03-09 18:30:00.000000

"""
from alembic import op


revision = "b8f9e1c2d3a4"
down_revision = "9a6f3c1b8d2e"
branch_labels = None
depends_on = None


PRIMARY_SUPERADMIN_EMAIL = "admin@igdebablo.ru"


def upgrade() -> None:
    op.execute(
        """
        UPDATE users
        SET is_superadmin = FALSE
        WHERE email <> '{primary_email}'
          AND is_superadmin = TRUE
          AND EXISTS (
              SELECT 1
              FROM users
              WHERE email = '{primary_email}'
          )
        """.format(primary_email=PRIMARY_SUPERADMIN_EMAIL)
    )

    op.execute(
        """
        UPDATE users
        SET is_admin = TRUE,
            is_active = TRUE,
            user_group = 'admin',
            is_superadmin = TRUE
        WHERE email = '{primary_email}'
        """.format(primary_email=PRIMARY_SUPERADMIN_EMAIL)
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE users
        SET is_superadmin = FALSE
        WHERE email = '{primary_email}'
        """.format(primary_email=PRIMARY_SUPERADMIN_EMAIL)
    )
