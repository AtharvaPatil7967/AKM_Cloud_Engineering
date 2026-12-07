import pytest


@pytest.mark.parametrize(
    ("operation", "a", "b", "expected"),
    [
        ("add", 10, 5, 15),
        ("add", -10, -5, -15),
        ("add", -4, 5, 1),
        ("add", 0, 0, 0),
        ("add", 0.1, 0.2, 0.3),
        ("add", 1e307, 2e307, 3e307),
        ("multiply", 10, 5, 50),
        ("multiply", -2, -3, 6),
        ("multiply", -2, 3, -6),
        ("multiply", 0, -5, 0),
        ("multiply", 1.2, 0.3, 0.36),
        ("multiply", 1e150, 2e150, 2e300),
    ],
)
def test_calculator_arithmetic(calculator, operation, a, b, expected):
    assert getattr(calculator, operation)(a, b) == pytest.approx(expected)
