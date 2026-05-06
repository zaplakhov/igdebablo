"""classify legacy wb money rows

Revision ID: 3c8a1d2e9f04
Revises: 2b7c9f0d4a11
Create Date: 2026-05-05

"""
from alembic import op


revision = "3c8a1d2e9f04"
down_revision = "2b7c9f0d4a11"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        UPDATE sales_data
        SET operation_type = 'sale_inferred',
            retail_amount = CASE
                WHEN COALESCE(retail_amount, 0) = 0 THEN COALESCE(price, 0) * ABS(COALESCE(quantity, 1))
                ELSE retail_amount
            END,
            classification_confidence = 0.70,
            classification_reason = 'legacy_sale_like_blank_wb_operation',
            is_pnl_included = true,
            needs_classification_review = true
        WHERE source_api = 'legacy_report_detail_by_period'
          AND COALESCE(operation_type, '') IN ('', 'other', 'unknown')
          AND COALESCE(raw_operation_name, payment_reason, '') = ''
          AND COALESCE(raw_doc_type, document_type, '') = ''
          AND COALESCE(nm_id, '') <> ''
          AND COALESCE(sku, '') <> ''
          AND COALESCE(quantity, 0) > 0
          AND COALESCE(price, 0) > 0
          AND COALESCE(for_pay_amount, 0) > 0
        """
    )

    op.execute(
        """
        UPDATE sales_data
        SET operation_type = 'unclassified_money_flow',
            classification_confidence = 0,
            classification_reason = 'legacy_money_without_known_wb_operation',
            is_pnl_included = false,
            needs_classification_review = true
        WHERE source_api = 'legacy_report_detail_by_period'
          AND COALESCE(operation_type, '') IN ('', 'other', 'unknown')
          AND (
            COALESCE(price, 0) <> 0
            OR COALESCE(retail_amount, 0) <> 0
            OR COALESCE(for_pay_amount, 0) <> 0
            OR COALESCE(commission, 0) <> 0
            OR COALESCE(logistics, 0) <> 0
            OR COALESCE(delivery_service, 0) <> 0
            OR COALESCE(paid_acceptance, 0) <> 0
            OR COALESCE(storage_fee, 0) <> 0
            OR COALESCE(deduction, 0) <> 0
            OR COALESCE(penalty, 0) <> 0
            OR COALESCE(acquiring_fee, 0) <> 0
            OR COALESCE(additional_payment, 0) <> 0
            OR COALESCE(cashback_commission_change, 0) <> 0
          )
        """
    )


def downgrade():
    op.execute(
        """
        UPDATE sales_data
        SET operation_type = 'other',
            classification_confidence = 0,
            classification_reason = 'legacy_backfill',
            is_pnl_included = false,
            needs_classification_review = true
        WHERE source_api = 'legacy_report_detail_by_period'
          AND classification_reason IN (
            'legacy_sale_like_blank_wb_operation',
            'legacy_money_without_known_wb_operation'
          )
        """
    )
