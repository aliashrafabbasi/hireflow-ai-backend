"""add explanation and recommendations to match_results

These columns exist in the MatchResult model but no earlier migration created
them, so a database built only from migrations failed on every match request.
IF NOT EXISTS keeps this safe for databases where they were added by hand.

Revision ID: c0d1e2f3a4b5
Revises: b8c9d0e1f2a3
Create Date: 2026-12-21 00:00:00.000000

"""

from typing import Sequence, Union

from alembic import op


revision: str = "c0d1e2f3a4b5"
down_revision: Union[str, Sequence[str], None] = "b8c9d0e1f2a3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE match_results ADD COLUMN IF NOT EXISTS explanation TEXT")
    op.execute("ALTER TABLE match_results ADD COLUMN IF NOT EXISTS recommendations JSON")


def downgrade() -> None:
    op.execute("ALTER TABLE match_results DROP COLUMN IF EXISTS recommendations")
    op.execute("ALTER TABLE match_results DROP COLUMN IF EXISTS explanation")
