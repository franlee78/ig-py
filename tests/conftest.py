import os
from typing import AsyncGenerator
from unittest.mock import AsyncMock

import pytest

os.environ.setdefault("INSTAGRAM_VERIFY_TOKEN", "test_token")
os.environ.setdefault("INSTAGRAM_GRAPH_VERSION", "v21.0")
os.environ.setdefault("INSTAGRAM_PAGE_ACCESS_TOKEN", "test_access_token")
os.environ.setdefault("INSTAGRAM_IG_USER_ID", "17840000000000000")
os.environ.setdefault("INSTAGRAM_GRAPH_BASE_URL", "https://graph.facebook.com")
os.environ.setdefault("API_HOST", "0.0.0.0")
os.environ.setdefault("API_PORT", "8000")
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/inbox")
os.environ.setdefault("LOG_LEVEL", "INFO")

from src.instagram_service import app  # noqa: E402
from src.db import get_session  # noqa: E402


@pytest.fixture(autouse=True)
def override_session_dependency() -> AsyncGenerator[None, None]:
    async def _override() -> AsyncGenerator[AsyncMock, None]:
        session = AsyncMock()
        session.execute = AsyncMock()
        session.commit = AsyncMock()
        session.rollback = AsyncMock()
        session.flush = AsyncMock()
        yield session

    app.dependency_overrides[get_session] = _override
    yield
    app.dependency_overrides.pop(get_session, None)


@pytest.fixture
def test_app():
    return app
