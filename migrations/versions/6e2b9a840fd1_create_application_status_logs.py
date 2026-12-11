"""Create the audit table used by StatusLogger."""

from alembic import op

revision = "6e2b9a840fd1"
down_revision = "9d713af258be"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Some installations created the ORM table directly. Keep their existing audit history.
    op.execute("""
        CREATE TABLE IF NOT EXISTS application_status_logs (
            id SERIAL PRIMARY KEY,
            application_id INTEGER NOT NULL REFERENCES applications(id),
            status VARCHAR NOT NULL,
            reason VARCHAR,
            created_at TIMESTAMP WITHOUT TIME ZONE
        )
    """)


def downgrade() -> None:
    op.drop_table("application_status_logs")
