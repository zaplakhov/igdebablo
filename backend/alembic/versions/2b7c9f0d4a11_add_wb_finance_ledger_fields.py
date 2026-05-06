"""add wb finance ledger fields

Revision ID: 2b7c9f0d4a11
Revises: 1a2b3c4d5e6f
Create Date: 2026-05-05

"""
from alembic import op
import sqlalchemy as sa


revision = "2b7c9f0d4a11"
down_revision = "1a2b3c4d5e6f"
branch_labels = None
depends_on = None


def _has_column(columns, name: str) -> bool:
    return name in {column["name"] for column in columns}


def _has_index(indexes, name: str) -> bool:
    return name in {index["name"] for index in indexes}


def upgrade():
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    columns = inspector.get_columns("sales_data")
    indexes = inspector.get_indexes("sales_data")
    constraints = {constraint["name"] for constraint in inspector.get_unique_constraints("sales_data")}

    new_columns = [
        ("delivery_service", sa.Column("delivery_service", sa.Numeric(10, 2), server_default="0")),
        ("paid_acceptance", sa.Column("paid_acceptance", sa.Numeric(10, 2), server_default="0")),
        ("deduction", sa.Column("deduction", sa.Numeric(10, 2), server_default="0")),
        ("additional_payment", sa.Column("additional_payment", sa.Numeric(10, 2), server_default="0")),
        ("retail_amount", sa.Column("retail_amount", sa.Numeric(10, 2), server_default="0")),
        ("wb_rrd_id", sa.Column("wb_rrd_id", sa.String(), nullable=True)),
        ("raw_operation_name", sa.Column("raw_operation_name", sa.String(), nullable=True)),
        ("raw_doc_type", sa.Column("raw_doc_type", sa.String(), nullable=True)),
        ("source_api", sa.Column("source_api", sa.String(), nullable=True)),
        ("classification_confidence", sa.Column("classification_confidence", sa.Numeric(5, 2), server_default="0")),
        ("classification_reason", sa.Column("classification_reason", sa.String(), nullable=True)),
        ("is_pnl_included", sa.Column("is_pnl_included", sa.Boolean(), server_default=sa.true(), nullable=False)),
        ("needs_classification_review", sa.Column("needs_classification_review", sa.Boolean(), server_default=sa.false(), nullable=False)),
    ]

    for name, column in new_columns:
        if not _has_column(columns, name):
            op.add_column("sales_data", column)

    op.execute(
        """
        WITH numeric_srid AS (
            SELECT
                id,
                COUNT(*) OVER (PARTITION BY wb_account_id, srid) AS duplicate_count
            FROM sales_data
            WHERE wb_rrd_id IS NULL
              AND srid IS NOT NULL
              AND srid ~ '^[0-9]+$'
        )
        UPDATE sales_data AS sd
        SET wb_rrd_id = sd.srid
        FROM numeric_srid AS ns
        WHERE sd.id = ns.id
          AND ns.duplicate_count = 1
        """
    )
    op.execute(
        """
        UPDATE sales_data
        SET raw_operation_name = COALESCE(raw_operation_name, payment_reason),
            raw_doc_type = COALESCE(raw_doc_type, document_type),
            source_api = COALESCE(source_api, 'legacy_report_detail_by_period'),
            classification_confidence = CASE
                WHEN operation_type IS NULL OR operation_type IN ('', 'other') THEN 0
                ELSE 1
            END,
            classification_reason = COALESCE(classification_reason, 'legacy_backfill'),
            is_pnl_included = CASE
                WHEN operation_type IS NULL OR operation_type IN ('', 'other', 'unknown') THEN false
                ELSE true
            END,
            needs_classification_review = CASE
                WHEN operation_type IS NULL OR operation_type IN ('', 'other', 'unknown') THEN true
                ELSE false
            END
        """
    )

    if not _has_index(indexes, "idx_sales_account_wb_rrd_id"):
        op.create_index("idx_sales_account_wb_rrd_id", "sales_data", ["wb_account_id", "wb_rrd_id"])
    if not _has_index(indexes, "idx_sales_source_api"):
        op.create_index("idx_sales_source_api", "sales_data", ["source_api"])

    if "uq_sales_account_wb_rrd_id" not in constraints:
        op.create_unique_constraint("uq_sales_account_wb_rrd_id", "sales_data", ["wb_account_id", "wb_rrd_id"])


def downgrade():
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    indexes = inspector.get_indexes("sales_data")
    constraints = {constraint["name"] for constraint in inspector.get_unique_constraints("sales_data")}

    if "uq_sales_account_wb_rrd_id" in constraints:
        op.drop_constraint("uq_sales_account_wb_rrd_id", "sales_data", type_="unique")
    if _has_index(indexes, "idx_sales_source_api"):
        op.drop_index("idx_sales_source_api", table_name="sales_data")
    if _has_index(indexes, "idx_sales_account_wb_rrd_id"):
        op.drop_index("idx_sales_account_wb_rrd_id", table_name="sales_data")

    for column_name in [
        "needs_classification_review",
        "is_pnl_included",
        "classification_reason",
        "classification_confidence",
        "source_api",
        "raw_doc_type",
        "raw_operation_name",
        "wb_rrd_id",
        "retail_amount",
        "additional_payment",
        "deduction",
        "paid_acceptance",
        "delivery_service",
    ]:
        op.drop_column("sales_data", column_name)
