from math import inf
from unittest.mock import Mock

import pytest
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from prometheus_client.parser import text_string_to_metric_families

from app import main
from app.metrics import OperationMetrics


COUNTER = "calculator_operations_count"
HISTOGRAM = "calculator_operations_processing_seconds_total"
OPERATIONS = ("add", "multiply")
BUCKETS = (1, 5, 10, 15, 20, 30, 45, 60, 65, inf)


def test_independent_registries():
    first, second = OperationMetrics(), OperationMetrics()
    before = generate_latest(second.registry)

    first.record_success("add", 1)

    assert generate_latest(second.registry) == before
    assert first.registry.get_sample_value(COUNTER + "_total", {"operation": "add"}) == 1
    assert second.registry.get_sample_value(COUNTER + "_total", {"operation": "add"}) == 0


@pytest.mark.anyio
async def test_exposition_baseline(client, controlled_delay):
    response = await client.get("/metrics")

    assert response.status_code == 200
    assert not response.history
    assert response.headers["content-type"] == CONTENT_TYPE_LATEST
    families = {family.name: family for family in text_string_to_metric_families(response.text)}
    assert families[COUNTER].type == "counter"
    assert families[HISTOGRAM].type == "histogram"
    assert {
        (sample.name, sample.labels["operation"], sample.value)
        for sample in families[COUNTER].samples
    } == {(COUNTER + "_total", op, 0) for op in OPERATIONS}
    histogram_samples = families[HISTOGRAM].samples
    for suffix in ("_count", "_sum"):
        assert {
            (sample.labels["operation"], sample.value)
            for sample in histogram_samples if sample.name == HISTOGRAM + suffix
        } == {(op, 0) for op in OPERATIONS}
    assert {
        (sample.labels["operation"], float(sample.labels["le"]), sample.value)
        for sample in histogram_samples if sample.name == HISTOGRAM + "_bucket"
    } == {(op, bound, 0) for op in OPERATIONS for bound in BUCKETS}
    for family in families.values():
        for sample in family.samples:
            expected_labels = {"operation", "le"} if sample.name.endswith("_bucket") else {"operation"}
            assert set(sample.labels) == expected_labels
    assert (await client.get("/metrics")).content == response.content
    picker, sleeper = controlled_delay
    picker.assert_not_called()
    sleeper.assert_not_awaited()


@pytest.mark.anyio
async def test_success_accumulates_independently_and_uses_inclusive_buckets(
    client, operation_metrics, monkeypatch
):
    monkeypatch.setattr(
        main, "perf_counter", Mock(side_effect=(100, 105, 200, 205.25, 300, 365.25))
    )

    def sample(name, operation):
        return operation_metrics.registry.get_sample_value(name, {"operation": operation})

    for route, add_count, multiply_count in [("add", 1, 0), ("add", 2, 0), ("multiply", 2, 1)]:
        response = await client.get(f"/{route}?a=2&b=3")
        assert response.status_code == 200
        for op, count in zip(OPERATIONS, (add_count, multiply_count), strict=True):
            assert sample(COUNTER + "_total", op) == count
            assert sample(HISTOGRAM + "_count", op) == count

    assert sample(HISTOGRAM + "_sum", "add") == pytest.approx(10.25)
    assert sample(HISTOGRAM + "_sum", "multiply") == pytest.approx(65.25)
    response = await client.get("/metrics")
    family = next(
        family for family in text_string_to_metric_families(response.text)
        if family.name == HISTOGRAM
    )
    for op, expected in (("add", [0, 1, 2, 2, 2, 2, 2, 2, 2, 2]), ("multiply", [0] * 9 + [1])):
        buckets = {
            float(sample.labels["le"]): sample.value
            for sample in family.samples
            if sample.name == HISTOGRAM + "_bucket" and sample.labels["operation"] == op
        }
        assert [buckets[bound] for bound in BUCKETS] == expected
        assert buckets[inf] == sample(HISTOGRAM + "_count", op)
