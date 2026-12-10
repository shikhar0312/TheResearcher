"""Count research admissions per owner and UTC day."""
from alembic import op
import sqlalchemy as sa

revision = "0003_daily_usage"
down_revision = "0002_run_events"


def upgrade():
    op.create_table(
        "daily_research_usage",
        sa.Column("owner_id", sa.Uuid(), primary_key=True),
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("runs", sa.Integer(), nullable=False),
    )


def downgrade():
    op.drop_table("daily_research_usage")
