"""SQLAlchemy engines and FastAPI session dependencies."""

from __future__ import annotations

from collections.abc import AsyncGenerator, Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


settings = get_settings()


def _replace_driver(url: URL, drivername: str) -> str:
    return url.set(drivername=drivername).render_as_string(hide_password=False)


def to_sync_database_url(database_url: str) -> str:
    """Normalize standard or async URLs for SQLAlchemy's synchronous engine."""

    url = make_url(database_url)
    if url.drivername.startswith("postgres"):
        return _replace_driver(url, "postgresql+psycopg")
    if url.drivername == "sqlite+aiosqlite":
        return _replace_driver(url, "sqlite")
    return database_url


def to_async_database_url(database_url: str) -> str:
    """Normalize standard or sync URLs for SQLAlchemy's async engine."""

    url = make_url(database_url)
    if url.drivername.startswith("postgres"):
        return _replace_driver(url, "postgresql+asyncpg")
    if url.drivername == "sqlite":
        return _replace_driver(url, "sqlite+aiosqlite")
    return database_url


SYNC_DATABASE_URL = to_sync_database_url(settings.database_url)
ASYNC_DATABASE_URL = to_async_database_url(settings.database_url)


def _sync_engine_options(database_url: str) -> dict[str, object]:
    options: dict[str, object] = {"pool_pre_ping": True, "echo": settings.database_echo}
    if database_url.startswith("sqlite"):
        options["connect_args"] = {"check_same_thread": False}
    else:
        options.update({"pool_size": 10, "max_overflow": 20, "pool_recycle": 1800})
    return options


def _async_engine_options(database_url: str) -> dict[str, object]:
    options: dict[str, object] = {"pool_pre_ping": True, "echo": settings.database_echo}
    if not database_url.startswith("sqlite"):
        options.update({"pool_size": 10, "max_overflow": 20, "pool_recycle": 1800})
    return options


engine: Engine = create_engine(SYNC_DATABASE_URL, **_sync_engine_options(SYNC_DATABASE_URL))
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)

async_engine: AsyncEngine = create_async_engine(
    ASYNC_DATABASE_URL,
    **_async_engine_options(ASYNC_DATABASE_URL),
)
AsyncSessionLocal = async_sessionmaker(bind=async_engine, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield one transactional synchronous session per API request."""

    database_session = SessionLocal()
    try:
        yield database_session
    finally:
        database_session.close()


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async session for async routes and worker integrations."""

    async with AsyncSessionLocal() as database_session:
        yield database_session


async def check_database() -> None:
    """Verify the configured database is reachable without changing schema."""

    async with async_engine.connect() as connection:
        await connection.execute(text("SELECT 1"))
