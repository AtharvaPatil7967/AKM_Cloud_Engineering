import asyncio

import pytest
from prometheus_client import generate_latest


pytestmark = pytest.mark.anyio


@pytest.mark.parametrize(
    ("route", "seconds"),
    [("/add", 1), ("/multiply", 60), ("/add", 23), ("/multiply", 31)],
)
async def test_awaits_selected_delay_once(client, controlled_delay, route, seconds):
    picker, sleeper = controlled_delay
    picker.return_value = seconds

    response = await client.get(route, params={"a": 2, "b": 3})

    assert response.status_code == 200
    picker.assert_called_once_with(1, 60)
    sleeper.assert_awaited_once_with(seconds)


async def test_failed_wait_leaves_metrics_unchanged(client, controlled_delay, operation_metrics):
    before = generate_latest(operation_metrics.registry)
    _, sleeper = controlled_delay
    sleeper.side_effect = RuntimeError("controlled failure")

    with pytest.raises(RuntimeError, match="controlled failure"):
        await client.get("/multiply?a=2&b=3")

    sleeper.assert_awaited_once_with(5)
    assert generate_latest(operation_metrics.registry) == before


async def test_cancelled_wait_leaves_metrics_unchanged(client, controlled_delay, operation_metrics):
    before = generate_latest(operation_metrics.registry)
    started = asyncio.Event()

    async def wait_for_cancellation(seconds):
        started.set()
        await asyncio.Future()

    _, sleeper = controlled_delay
    sleeper.side_effect = wait_for_cancellation
    task = asyncio.create_task(client.get("/add?a=2&b=3"))
    try:
        await asyncio.wait_for(started.wait(), timeout=3)
        assert not task.done()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, timeout=3)
    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    sleeper.assert_awaited_once_with(5)
    assert generate_latest(operation_metrics.registry) == before
