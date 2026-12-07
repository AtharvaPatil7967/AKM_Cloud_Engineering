import pytest


pytestmark = pytest.mark.anyio


@pytest.mark.parametrize(
    ("route", "a", "b", "expected"),
    [
        ("/add", 10, 5, 15.0),
        ("/add", -3.25, 1.5, -1.75),
        ("/add", 0, 4, 4.0),
        ("/multiply", 10, 5, 50.0),
        ("/multiply", -3.5, 2, -7.0),
        ("/multiply", 0, 5, 0.0),
    ],
)
async def test_successful_response(client, route, a, b, expected):
    response = await client.get(route, params={"a": a, "b": b})

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"result": expected}
    assert type(response.json()["result"]) is float


async def test_openapi_describes_required_operands(client, controlled_delay):
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert set(paths) == {"/add", "/multiply", "/metrics"}
    for route in ("/add", "/multiply"):
        operation = paths[route]["get"]
        parameters = {parameter["name"]: parameter for parameter in operation["parameters"]}
        assert set(parameters) == {"a", "b"}
        for parameter in parameters.values():
            assert parameter["in"] == "query"
            assert parameter["required"]
            assert parameter["schema"]["type"] == "number"
        assert {"200", "422"} <= operation["responses"].keys()
    picker, sleeper = controlled_delay
    picker.assert_not_called()
    sleeper.assert_not_awaited()
