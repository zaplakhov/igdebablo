"""drop legacy unique srid index

Revision ID: 4d9b2c7a1e55
Revises: 3c8a1d2e9f04
Create Date: 2026-05-06

"""
from alembic import op
import sqlalchemy as sa


revision = "4d9b2c7a1e55"
down_revision = "3c8a1d2e9f04"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    indexes = {index["name"] for index in inspector.get_indexes("sales_data")}
    if "idx_sales_account_srid_unique" in indexes:
        op.drop_index("idx_sales_account_srid_unique", table_name="sales_data")


def downgrade():
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    indexes = {index["name"] for index in inspector.get_indexes("sales_data")}
    if "idx_sales_account_srid_unique" not in indexes:
        op.create_index(
            "idx_sales_account_srid_unique",
            "sales_data",
            ["wb_account_id", "srid"],
            unique=True,
            postgresql_where=sa.text("srid IS NOT NULL"),
        )
