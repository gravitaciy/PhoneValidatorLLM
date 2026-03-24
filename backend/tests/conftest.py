import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.schemas import LeadRequest

MOCK_DATA_PATH = Path(__file__).parent / "mock.json"


@pytest.fixture(scope="session")
def all_mock_leads() -> list[dict]:
    with open(MOCK_DATA_PATH, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="session")
def lead_by_id(all_mock_leads) -> dict[str, dict]:
    return {item["ID"]: item for item in all_mock_leads}


def make_lead(overrides: dict | None = None) -> LeadRequest:
    base: dict = {
        "ID": "TEST-1",
        "TITLE": "Test deal",
        "CURRENCY_ID": "USD",
        "CONTACT_NAME": "Test User",
        "CONTACT_EMAIL": "test@example.com",
        "CONTACT_PHONE": "+12025551234",
    }
    if overrides:
        base.update(overrides)
    return LeadRequest(**base)


@pytest.fixture
def mock_conn():
    conn = AsyncMock()
    conn.fetchrow = AsyncMock(return_value=None)
    conn.execute = AsyncMock()
    return conn


@pytest.fixture
def mock_pool(mock_conn):
    pool = MagicMock()
    acquire_ctx = MagicMock()
    acquire_ctx.__aenter__ = AsyncMock(return_value=mock_conn)
    acquire_ctx.__aexit__ = AsyncMock(return_value=False)
    pool.acquire.return_value = acquire_ctx
    return pool
