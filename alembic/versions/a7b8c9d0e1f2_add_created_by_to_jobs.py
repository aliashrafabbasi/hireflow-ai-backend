"""add created_by_id to jobs

Revision ID: a7b8c9d0e1f2
Revises: f6a7b8c9d0e1
Create Date: 2026-08-25 12:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a7b8c9d0e1f2"
down_revision: Union[str, Sequence[str], None] = "f6a7b8c9d0e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "jobs",
        sa.Column("created_by_id", sa.UUID(), nullable=True),
    )
    op.create_foreign_key(
        "fk_jobs_created_by_users",
        "jobs",
        "users",
        ["created_by_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_jobs_created_by_id",
        "jobs",
        ["created_by_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_jobs_created_by_id", table_name="jobs")
    op.drop_constraint("fk_jobs_created_by_users", "jobs", type_="foreignkey")
    op.drop_column("jobs", "created_by_id")
