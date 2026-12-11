"""Store ordered interview practice questions and candidate self-ratings."""

from alembic import op
import sqlalchemy as sa

revision = "9d713af258be"
down_revision = "4c5d6e7f8g9h"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "practice_questions",
        sa.Column(
            "application_id",
            sa.Integer(),
            sa.ForeignKey("applications.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("round_number", sa.Integer(), primary_key=True),
        sa.Column("position", sa.Integer(), primary_key=True),
        sa.Column("question", sa.String(), nullable=False),
        sa.Column("category", sa.String(), nullable=False),
        sa.Column("rating", sa.String(), nullable=True),
    )


def downgrade():
    op.drop_table("practice_questions")
