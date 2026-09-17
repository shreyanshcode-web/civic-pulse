"""Alembic environment for CivicPulse's synchronous migration connection."""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlalchemy.engine import URL, make_url

from app.core.config import get_settings
from app.db.base import Base
import app.models  # noqa: F401 - register all mapped tables on Base.metadata


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


target_metadata = Base.metadata


def _to_sync_database_url(database_url: str) -> str:
    """Use drivers supported by Alembic for either app database URL form."""

    url: URL = make_url(database_url)
    if url.drivername.startswith("postgres"):
        return url.set(drivername="postgresql+psycopg").render_as_string(hide_password=False)
    if url.drivername == "sqlite+aiosqlite":
        return url.set(drivername="sqlite").render_as_string(hide_password=False)
    return database_url


def _database_url() -> str:
    """Load the same DATABASE_URL used by the API and workers."""

    return _to_sync_database_url(get_settings().database_url)


def _configure_context(connection: object | None = None) -> None:
    """Apply shared schema comparison options in offline and online runs."""

    configuration: dict[str, object] = {
        "target_metadata": target_metadata,
        "compare_type": True,
        "compare_server_default": False,
        "render_as_batch": _database_url().startswith("sqlite"),
    }
    if connection is not None:
        configuration["connection"] = connection
    else:
        configuration.update(
            {
                "url": _database_url(),
                "literal_binds": True,
                "dialect_opts": {"paramstyle": "named"},
            }
        )
    context.configure(**configuration)


def run_migrations_offline() -> None:
    """Generate SQL without creating a database connection."""

    _configure_context()
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations using a short-lived synchronous SQLAlchemy engine."""

    configuration = config.get_section(config.config_ini_section, {})
    database_url = _database_url()
    configuration["sqlalchemy.url"] = database_url.replace("%", "%%")

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        _configure_context(connection)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
