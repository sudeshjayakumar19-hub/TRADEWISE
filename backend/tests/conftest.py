from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.deps import get_db
from app.core.config import get_settings
from app.core.database import Base, build_async_engine
from app.core.rate_limit import rate_limiter
from app.main import create_app
from app.providers.engine import reset_market_data_engine
from app.services.email_service import dev_email_outbox


@pytest.fixture(autouse=True)
def reset_ephemeral_state() -> None:
    """Ensure rate limiter, quote engine cache, and local dev outbox start clean for every test."""
    rate_limiter.reset()
    reset_market_data_engine()
    dev_email_outbox.clear()


@pytest.fixture
async def test_engine(tmp_path: Path) -> AsyncIterator[AsyncEngine]:
    """Provide an isolated temporary SQLite async engine with schema initialized."""
    db_file = tmp_path / "test_tradewise.db"
    engine = build_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(test_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Direct async SQLAlchemy session for database-level test assertions."""
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with session_factory() as session:
        yield session


@pytest.fixture
async def client(test_engine: AsyncEngine) -> AsyncIterator[AsyncClient]:
    """Provide an async HTTP test client backed by the isolated test database."""
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    app = create_app()

    async def _override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://localhost:5173") as async_client:
        yield async_client


def csrf_headers(async_client: AsyncClient) -> dict[str, str]:
    """Extract the active CSRF cookie and return matching header for state-changing calls."""
    csrf_cookie_name = get_settings().CSRF_COOKIE_NAME
    token = async_client.cookies.get(csrf_cookie_name)
    assert token, "Expected CSRF cookie to be set before state-changing request"
    return {"X-CSRF-Token": token}
