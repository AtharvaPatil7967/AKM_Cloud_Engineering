import pytest
from prometheus_client import generate_latest


pytestmark = pytest.mark.anyio


@pytest.mark.parametrize(
    ("target", "expected_locations"),
    [
        ("/add?b=2", {("query", "a")}),
        ("/multiply?a=2", {("query", "b")}),
        ("/add", {("query", "a"), ("query", "b")}),
        ("/add?a=word&b=2", {("query", "a")}),
        ("/multiply?a=&b=2", {("query", "a")}),
        ("/add?a=1&b=", {("query", "b")}),
        ("/add?a=1&a=2&b=3", {("query", "a")}),
        ("/multiply?a=1&b=2&b=3", {("query", "b")}),
        ("/add?a=1&b=2&extra=3", {("query", "extra")}),
        ("/add?a=nan&b=2", {("query", "a")}),
        ("/multiply?a=2&b=inf", {("query", "b")}),
        ("/add?a=-inf&b=2", {("query", "a")}),
        ("/multiply?a=1e400&b=1", {("query", "a")}),
        ("/add?a=1e308&b=1e308", {("result",)}),
        ("/multiply?a=1e308&b=2", {("result",)}),
    ],
)
async def test_rejection_preserves_delay_and_metrics(
    client, controlled_delay, operation_metrics, target, expected_locations
):
    before = generate_latest(operation_metrics.registry)
    response = await client.get(target)

    assert response.status_code == 422
    assert {tuple(error["loc"]) for error in response.json()["detail"]} == expected_locations
    picker, sleeper = controlled_delay
    picker.assert_not_called()
    sleeper.assert_not_awaited()
    assert generate_latest(operation_metrics.registry) == before
