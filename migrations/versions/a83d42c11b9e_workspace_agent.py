"""Store Google workspace preferences, mail deduplication and reply intent."""

from alembic import op
import sqlalchemy as sa

revision = "a83d42c11b9e"
down_revision = "6e2b9a840fd1"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "workspace_agents",
        sa.Column(
            "user_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("mail_enabled", sa.Boolean, nullable=False),
        sa.Column("ack_sender", sa.String, nullable=False),
        sa.Column("ack_since", sa.BigInteger),
        sa.Column("spreadsheet_id", sa.String, nullable=False),
        sa.Column("auto_sync", sa.Boolean, nullable=False),
        sa.Column("sync_requested", sa.Boolean, nullable=False),
        sa.Column("mail_cursor", sa.BigInteger),
        sa.Column("sheet_synced_at", sa.BigInteger),
        sa.Column("sheet_error", sa.String),
        sa.Column("mail_error", sa.String),
    )
    op.create_table(
        "mail_updates",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer,
            sa.ForeignKey("workspace_agents.user_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "application_id",
            sa.Integer,
            sa.ForeignKey("applications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("message_id", sa.String, nullable=False),
        sa.Column("thread_id", sa.String, nullable=False),
        sa.Column("internet_id", sa.String, nullable=False),
        sa.Column("recipient", sa.String, nullable=False),
        sa.Column("subject", sa.String, nullable=False),
        sa.Column("kind", sa.String, nullable=False),
        sa.Column("received_at", sa.BigInteger, nullable=False),
        sa.Column("seen", sa.Boolean, nullable=False),
        sa.Column("reply_state", sa.String, nullable=False),
        sa.Column("reply_text", sa.String, nullable=False),
        sa.UniqueConstraint("user_id", "message_id"),
    )


def downgrade():
    op.drop_table("mail_updates")
    op.drop_table("workspace_agents")
