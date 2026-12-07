from pydantic import BaseModel, ConfigDict, FiniteFloat


class Operands(BaseModel):
    model_config = ConfigDict(extra="forbid")

    a: FiniteFloat
    b: FiniteFloat


class CalculationResult(BaseModel):
    result: FiniteFloat
