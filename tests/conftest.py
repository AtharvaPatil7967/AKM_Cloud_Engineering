from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from app import main
from app.calculator import Calculator
from app.metrics import OperationMetrics


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def calculator():
    return Calculator()


@pytest.fixture
def operation_metrics(monkeypatch):
    metrics = OperationMetrics()
    monkeypatch.setattr(main, "operation_metrics", metrics)
    return metrics


@pytest.fixture
def controlled_delay(monkeypatch):
    picker = Mock(return_value=5)
    sleeper = AsyncMock()
    monkeypatch.setattr(main, "randint", picker)
    monkeypatch.setattr(main, "sleep", sleeper)
    return picker, sleeper


@pytest.fixture
async def client(operation_metrics, controlled_delay):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=main.app),
        base_url="http://calculator.test",
        follow_redirects=False,
    ) as client:
        yield client
