"""Initial schema — mirrors migrations/V001__init_schema.sql.

This migration runs the legacy SQL bulk-schema file as-is via op.execute() so
the Alembic baseline matches what was previously hand-rolled.

Revision ID: 0001
Revises:
Create Date: 2026-05-21
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# PostgreSQL-flavoured baseline — the SQL is shipped at
# backend/migrations/V001__init_schema.sql. We read it here at upgrade time so
# the canonical schema lives in one place (the .sql file) and Alembic just
# wraps the execution.
_SQL_PATH = Path(__file__).resolve().parents[2] / "migrations" / "V001__init_schema.sql"


def upgrade() -> None:
    sql = _SQL_PATH.read_text(encoding="utf-8")
    # Split on top-level semicolons; CREATE INDEX statements are individually
    # executable. Empty fragments are ignored.
    for stmt in sql.split(";"):
        stripped = stmt.strip()
        if not stripped or stripped.startswith("--"):
            continue
        op.execute(stripped)


def downgrade() -> None:
    # Drop in reverse dependency order. Kept minimal — this is the baseline.
    for table in (
        "permit_packages",
        "annotations",
        "compliance_items",
        "compliance_reviews",
        "drawings",
        "drawing_sets",
        "building_projects",
        "users",
    ):
        op.execute(f"DROP TABLE IF EXISTS {table}")
