import logging
from asyncio import sleep
from collections.abc import Callable
from math import isfinite
from random import randint
from time import perf_counter
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from .calculator import Calculator
from .metrics import OperationMetrics
from .schemas import CalculationResult, Operands


app = FastAPI(title="AKM Calculator")
operation_metrics = OperationMetrics()
logger = logging.getLogger(__name__)


async def get_operands(
    request: Request, operands: Annotated[Operands, Query()]
) -> Operands:
    for name in ("a", "b"):
        if len(request.query_params.getlist(name)) > 1:
            raise RequestValidationError(
                [
                    {
                        "type": "duplicate_operand",
                        "loc": ("query", name),
                        "msg": "Provide exactly one value for this operand",
                    }
                ]
            )
    return operands


CalculatorDependency = Annotated[Calculator, Depends(Calculator)]
OperandsDependency = Annotated[Operands, Depends(get_operands)]


async def calculate(
    operation: Callable[[float, float], float], operands: Operands
) -> CalculationResult:
    started_at = perf_counter()
    result = operation(operands.a, operands.b)
    if not isfinite(result):
        raise HTTPException(
            status_code=422,
            detail=[
                {
                    "type": "non_finite_result",
                    "loc": ["result"],
                    "msg": "The calculation must return a finite number",
                }
            ],
        )

    delay = randint(1, 60)
    logger.debug("operation=%s selected_delay_seconds=%d", operation.__name__, delay)
    await sleep(delay)
    response = CalculationResult(result=result)
    operation_metrics.record_success(operation.__name__, perf_counter() - started_at)
    return response


@app.get("/add")
async def add(
    operands: OperandsDependency, calculator: CalculatorDependency
) -> CalculationResult:
    """Return the sum of two finite numbers."""
    return await calculate(calculator.add, operands)


@app.get("/multiply")
async def multiply(
    operands: OperandsDependency, calculator: CalculatorDependency
) -> CalculationResult:
    """Return the product of two finite numbers."""
    return await calculate(calculator.multiply, operands)


@app.get("/metrics", response_class=Response)
async def metrics() -> Response:
    """Expose the Calculator metrics in Prometheus text format."""
    return Response(
        content=generate_latest(operation_metrics.registry),
        media_type=CONTENT_TYPE_LATEST,
    )
