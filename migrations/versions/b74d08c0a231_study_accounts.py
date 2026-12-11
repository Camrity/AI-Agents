"""Web sign-in and connected study profiles."""

from alembic import op
import sqlalchemy as sa

revision = "b74d08c0a231"
down_revision = "a83d42c11b9e"
branch_labels = None
depends_on = None


def owner(primary=True):
    return sa.Column(
        "user_id",
        sa.Integer,
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=primary,
        nullable=False,
    )


def upgrade():
    op.create_table(
        "google_accounts",
        owner(),
        sa.Column("subject", sa.String, unique=True, nullable=False),
        sa.Column("files", sa.Text),
        sa.Column("mail", sa.Text),
    )
    op.create_table(
        "login_sessions",
        sa.Column("digest", sa.String, primary_key=True),
        owner(False),
        sa.Column("expires_at", sa.BigInteger, nullable=False),
    )
    op.create_table(
        "coding_profiles",
        owner(),
        sa.Column("platform", sa.String, primary_key=True),
        sa.Column("handle", sa.String, nullable=False),
        sa.Column("solved", sa.JSON, nullable=False),
        sa.Column("cursor", sa.BigInteger, nullable=False),
        sa.Column("has_more", sa.Integer, nullable=False),
        sa.Column("synced_at", sa.BigInteger, nullable=False),
    )
    op.create_table(
        "study_notes",
        owner(),
        sa.Column("topic", sa.String, primary_key=True),
        sa.Column("content", sa.Text, nullable=False),
    )


def downgrade():
    for name in ("study_notes", "coding_profiles", "login_sessions", "google_accounts"):
        op.drop_table(name)
