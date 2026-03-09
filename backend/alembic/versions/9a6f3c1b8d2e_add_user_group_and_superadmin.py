"""add user group and superadmin

Revision ID: 9a6f3c1b8d2e
Revises: 5f8d2f0c1a77
Create Date: 2026-03-09 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = "9a6f3c1b8d2e"
down_revision = "5f8d2f0c1a77"
branch_labels = None
depends_on = None


PRIMARY_SUPERADMIN_EMAIL = "admin@igdebablo.ru"


user_group_enum = sa.Enum(
    "admin",
    "moderator",
    "subscription",
    "free",
    name="user_group_enum",
    native_enum=False,
)


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("user_group", user_group_enum, nullable=False, server_default="free"),
    )
    op.add_column(
        "users",
        sa.Column("is_superadmin", sa.Boolean(), nullable=False, server_default=sa.text("FALSE")),
    )

    op.execute("UPDATE users SET user_group = 'admin' WHERE is_admin = TRUE")
    op.execute(
        """
        UPDATE users
        SET user_group = 'subscription'
        WHERE is_admin = FALSE
          AND id IN (
              SELECT DISTINCT user_id
              FROM subscriptions
              WHERE status = 'ACTIVE' AND plan <> 'FREE'
          )
        """
    )

    op.execute(
        """
        UPDATE users
        SET user_group = 'admin', is_admin = TRUE, is_superadmin = TRUE
        WHERE id = COALESCE(
            (SELECT id FROM users WHERE email = '{primary_email}' LIMIT 1),
            (SELECT id FROM users WHERE is_admin = TRUE ORDER BY id ASC LIMIT 1),
            (SELECT id FROM users ORDER BY id ASC LIMIT 1)
        )
        """
        .format(primary_email=PRIMARY_SUPERADMIN_EMAIL)
    )

    op.alter_column("users", "user_group", server_default=None)
    op.alter_column("users", "is_superadmin", server_default=None)


def downgrade() -> None:
    op.drop_column("users", "is_superadmin")
    op.drop_column("users", "user_group")
