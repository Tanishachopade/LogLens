"""Baseline: empty starting point for the migration history.

Phase 2 adds the real tables on top of this revision. Having an empty
baseline proves the migration tooling works end to end (locally, in Docker
and in CI) before any schema exists.

Revision ID: 0001
Revises:
Create Date: 2026-12-04
"""

from collections.abc import Sequence

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
