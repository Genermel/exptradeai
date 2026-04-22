import pytest
from httpx import ASGITransport, AsyncClient

from exptradeai.ui.dashboard_api import app


@pytest.fixture
async def client() -> AsyncClient:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
