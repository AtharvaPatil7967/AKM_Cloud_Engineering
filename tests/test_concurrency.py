import asyncio

import pytest
from prometheus_client.parser import text_string_to_metric_families


@pytest.mark.anyio
async def test_metrics_and_independent_requests_progress_during_await(client, controlled_delay):
    entered = {5: asyncio.Event(), 7: asyncio.Event()}
    release = {5: asyncio.Event(), 7: asyncio.Event()}

    async def controlled_sleep(seconds):
        entered[seconds].set()
        await release[seconds].wait()

    async def completion_counts():
        response = await asyncio.wait_for(client.get("/metrics"), timeout=3)
        assert response.status_code == 200
        return {
            (sample.name, sample.labels["operation"]): sample.value
            for family in text_string_to_metric_families(response.text)
            for sample in family.samples
            if sample.name in {
                "calculator_operations_count_total",
                "calculator_operations_processing_seconds_total_count",
            }
        }

    picker, sleeper = controlled_delay
    picker.side_effect = [5, 7]
    sleeper.side_effect = controlled_sleep
    baseline = await completion_counts()
    assert len(baseline) == 4 and set(baseline.values()) == {0}
    async with asyncio.timeout(10), asyncio.TaskGroup() as group:
        add = group.create_task(client.get("/add?a=2&b=3"))
        await entered[5].wait()
        multiply = group.create_task(client.get("/multiply?a=2&b=3"))
        await entered[7].wait()

        assert not add.done() and not multiply.done()
        assert await completion_counts() == baseline

        release[7].set()
        product = await multiply
        assert product.status_code == 200 and product.json() == {"result": 6.0}
        assert not add.done()
        assert await completion_counts() == {
            key: int(key[1] == "multiply") for key in baseline
        }

        release[5].set()
        total = await add
        assert total.status_code == 200 and total.json() == {"result": 5.0}

    assert await completion_counts() == dict.fromkeys(baseline, 1)
