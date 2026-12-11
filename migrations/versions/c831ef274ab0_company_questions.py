"""Company-wise interview question catalog."""

from alembic import op
import sqlalchemy as sa

revision = "c831ef274ab0"
down_revision = "b74d08c0a231"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "interview_questions",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("slug", sa.String, nullable=False, unique=True),
        sa.Column("title", sa.String, nullable=False),
        sa.Column("difficulty", sa.String, nullable=False),
    )
    op.create_table(
        "company_questions",
        sa.Column("company", sa.String, primary_key=True),
        sa.Column("period", sa.String, primary_key=True),
        sa.Column(
            "question_id",
            sa.Integer,
            sa.ForeignKey("interview_questions.id"),
            primary_key=True,
        ),
        sa.Column("acceptance", sa.Numeric(5, 2), nullable=False),
        sa.Column("frequency", sa.Numeric(5, 2), nullable=False),
    )


def downgrade():
    op.drop_table("company_questions")
    op.drop_table("interview_questions")
