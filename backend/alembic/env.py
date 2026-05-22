"""Alembic environment for DrawMark AI — async-aware (SQLAlchemy 2.0).

Supports both offline (--sql) and online migrations. Reads the database URL
from the env var DATABASE_URL if present, else falls back to alembic.ini.
"""
from __future__ import annotations

import asyncio
import os
import sys
from logging.config import fileConfig
from pathlib import Path

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# Make the project root importable so we can pull in app.models for autogenerate
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Alembic Config object
config = context.config

# Override sqlalchemy.url from env if provided
_env_db_url = os.environ.get("DATABASE_URL")
if _env_db_url:
    config.set_main_option("sqlalchemy.url", _env_db_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Import metadata for autogenerate support
try:
    from app.database import Base  # type: ignore
    from app import models  # noqa: F401  (registers all mapped classes)
    target_metadata = Base.metadata
except Exception:  # pragma: no cover - allow alembic to run without app importable
    target_metadata = None


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode — emits SQL to stdout."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations against an async engine."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        future=True,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
