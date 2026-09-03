"""remove unique match constraint

Revision ID: 9f1a2b3c4d5e
Revises: f6a7b8c9d0e1
Create Date: 2026-09-02 00:00:00.000000

"""

from typing import Sequence, Union

from alembic import op


revision: str = "9f1a2b3c4d5e"
down_revision: Union[str, Sequence[str], None] = "a7b8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Allow repeated checks for the same resume/job pair to keep historical records."""
    op.execute('DROP INDEX IF EXISTS "uq_match_results_resume_job";')
    op.create_index(
        "ix_match_results_resume_job",
        "match_results",
        ["resume_id", "job_id"],
        unique=False,
    )


def downgrade() -> None:
    """Restore the old unique constraint for resume/job pairs."""
    op.drop_index("ix_match_results_resume_job", table_name="match_results")
    op.create_index(
        "uq_match_results_resume_job",
        "match_results",
        ["resume_id", "job_id"],
        unique=True,
    )
