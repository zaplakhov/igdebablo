"""add_structured_notification_alerting

Revision ID: 7f3c2a1d9b10
Revises: b8f9e1c2d3a4
Create Date: 2026-03-11 12:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = "7f3c2a1d9b10"
down_revision = "b8f9e1c2d3a4"
branch_labels = None
depends_on = None


def _has_column(table_name: str, column_name: str) -> bool:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return column_name in {column["name"] for column in inspector.get_columns(table_name)}


def upgrade() -> None:
    notification_columns = {
        "settings_json": sa.Column("settings_json", sa.JSON(), nullable=True),
        "rules_json": sa.Column("rules_json", sa.JSON(), nullable=True),
        "last_check_at": sa.Column("last_check_at", sa.DateTime(timezone=True), nullable=True),
        "last_test_at": sa.Column("last_test_at", sa.DateTime(timezone=True), nullable=True),
        "last_digest_at": sa.Column("last_digest_at", sa.DateTime(timezone=True), nullable=True),
    }
    log_columns = {
        "rule_code": sa.Column("rule_code", sa.String(), nullable=True),
        "severity": sa.Column("severity", sa.String(), nullable=False, server_default="info"),
        "state": sa.Column("state", sa.String(), nullable=False, server_default="open"),
        "title": sa.Column("title", sa.String(), nullable=True),
        "summary": sa.Column("summary", sa.Text(), nullable=True),
        "fingerprint": sa.Column("fingerprint", sa.String(), nullable=True),
        "scope_type": sa.Column("scope_type", sa.String(), nullable=True),
        "scope_key": sa.Column("scope_key", sa.String(), nullable=True),
        "scope_label": sa.Column("scope_label", sa.String(), nullable=True),
        "delivery_mode": sa.Column("delivery_mode", sa.String(), nullable=False, server_default="instant"),
        "payload_json": sa.Column("payload_json", sa.JSON(), nullable=True),
        "channels_json": sa.Column("channels_json", sa.JSON(), nullable=True),
        "repeat_count": sa.Column("repeat_count", sa.Integer(), nullable=False, server_default="0"),
        "triggered_at": sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        "telegram_sent_at": sa.Column("telegram_sent_at", sa.DateTime(timezone=True), nullable=True),
        "read_at": sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        "cleared_at": sa.Column("cleared_at", sa.DateTime(timezone=True), nullable=True),
        "recovered_at": sa.Column("recovered_at", sa.DateTime(timezone=True), nullable=True),
        "cooldown_until": sa.Column("cooldown_until", sa.DateTime(timezone=True), nullable=True),
    }
    for name, column in notification_columns.items():
        if not _has_column("notifications", name):
            op.add_column("notifications", column)
    if _has_column("notifications", "telegram_chat_id"):
        op.execute("UPDATE users SET telegram_id = notifications.telegram_chat_id FROM notifications WHERE users.id = notifications.user_id AND users.telegram_id IS NULL AND notifications.telegram_chat_id IS NOT NULL")
        op.drop_column("notifications", "telegram_chat_id")
    for name, column in log_columns.items():
        if not _has_column("notification_log", name):
            op.add_column("notification_log", column)
    op.execute("UPDATE notification_log SET rule_code = type WHERE rule_code IS NULL")
    op.execute("UPDATE notification_log SET title = COALESCE(title, type) WHERE title IS NULL")
    op.execute("UPDATE notification_log SET summary = COALESCE(summary, message) WHERE summary IS NULL")
    op.execute("UPDATE notification_log SET triggered_at = sent_at WHERE triggered_at IS NULL")
    op.create_index("ix_notification_log_rule_code", "notification_log", ["rule_code"], unique=False)
    op.create_index("ix_notification_log_fingerprint", "notification_log", ["fingerprint"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_notification_log_fingerprint", table_name="notification_log")
    op.drop_index("ix_notification_log_rule_code", table_name="notification_log")
    for column_name in ["cooldown_until", "recovered_at", "cleared_at", "read_at", "telegram_sent_at", "triggered_at", "repeat_count", "channels_json", "payload_json", "delivery_mode", "scope_label", "scope_key", "scope_type", "fingerprint", "summary", "title", "state", "severity", "rule_code"]:
        if _has_column("notification_log", column_name):
            op.drop_column("notification_log", column_name)
    for column_name in ["last_digest_at", "last_test_at", "last_check_at", "rules_json", "settings_json"]:
        if _has_column("notifications", column_name):
            op.drop_column("notifications", column_name)
