"""add source and importance to job_skills

Revision ID: b8c9d0e1f2a3
Revises: 9f1a2b3c4d5e
Create Date: 2026-12-21 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "b8c9d0e1f2a3"
down_revision: Union[str, Sequence[str], None] = "9f1a2b3c4d5e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Existing rows keep working: they were all taken from the JD and required.
    op.add_column(
        "job_skills",
        sa.Column("source", sa.String(length=20), nullable=False, server_default="stated"),
    )
    op.add_column(
        "job_skills",
        sa.Column("importance", sa.String(length=20), nullable=False, server_default="required"),
    )


def downgrade() -> None:
    op.drop_column("job_skills", "importance")
    op.drop_column("job_skills", "source")
