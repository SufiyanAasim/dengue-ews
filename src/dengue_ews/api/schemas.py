"""Pydantic v2 request and response schemas for /api/v1."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


def _validate_step_divides_week(v: float) -> float:
    if v <= 0.0 or v > 1.0:
        raise ValueError("step_h must be in (0, 1]")
    n = round(1.0 / v)
    if n < 1 or abs(n * v - 1.0) > 1e-9:
        raise ValueError(f"step_h={v} must evenly divide 1 week (e.g. 1.0, 0.5, 0.25, 0.125)")
    return v


class SimulateRequest(BaseModel):
    method: Literal["euler", "rk4"] = "rk4"
    step_h: float = 0.25
    horizon_weeks: int = Field(default=12, ge=1, le=12)
    origin: str | None = None
    beta0: float | None = Field(default=None, gt=0.0, le=20.0)
    temp_delta_c: float = Field(default=0.0, ge=-10.0, le=10.0)
    rain_scale: float = Field(default=1.0, ge=0.0, le=5.0)

    @field_validator("step_h")
    @classmethod
    def check_step_h(cls, v: float) -> float:
        return _validate_step_divides_week(v)


class ThresholdsRequest(BaseModel):
    beta0: float | None = Field(default=None, gt=0.0, le=20.0)
    tol: float = Field(default=1e-6, gt=0.0, le=1e-2)
    rain_mm_week: float = Field(default=0.0, ge=0.0, le=1500.0)


class PeakRequest(BaseModel):
    origin: str | None = None
    horizon_weeks: int = Field(default=12, ge=1, le=12)
    step_h: float = 0.25
    beta0: float | None = Field(default=None, gt=0.0, le=20.0)

    @field_validator("step_h")
    @classmethod
    def check_step_h(cls, v: float) -> float:
        return _validate_step_divides_week(v)


class BurdenRequest(BaseModel):
    origin: str | None = None
    horizon_weeks: int = Field(default=12, ge=1, le=12)
    step_h: float = 0.25
    capacity_per_week: float = Field(default=500.0, ge=0.0, le=1_000_000.0)
    beta0: float | None = Field(default=None, gt=0.0, le=20.0)

    @field_validator("step_h")
    @classmethod
    def check_step_h(cls, v: float) -> float:
        return _validate_step_divides_week(v)


class ForecastRequest(BaseModel):
    origin: str | None = None
    horizon_weeks: int = Field(default=12, ge=4, le=12)
    weather_mode: Literal["climatology", "persistence", "observed"] = "climatology"
    step_h: float = 0.25
    capacity_per_week: float = Field(default=500.0, ge=0.0, le=1_000_000.0)

    @field_validator("step_h")
    @classmethod
    def check_step_h(cls, v: float) -> float:
        return _validate_step_divides_week(v)


class ScenarioRequest(BaseModel):
    origin: str | None = None
    horizon_weeks: int = Field(default=12, ge=1, le=12)
    step_h: float = 0.25
    capacity_per_week: float = Field(default=500.0, ge=0.0, le=1_000_000.0)
    temp_delta_c: float = Field(default=2.0, ge=-10.0, le=10.0)
    rain_scale: float = Field(default=1.5, ge=0.0, le=5.0)

    @field_validator("step_h")
    @classmethod
    def check_step_h(cls, v: float) -> float:
        return _validate_step_divides_week(v)


class GoldenSectionRequest(BaseModel):
    function_name: Literal["quadratic", "r0_like"] = "quadratic"
    a: float = 0.0
    b: float = 6.0
    tol: float = Field(default=1e-5, gt=0.0, le=1e-1)
    mode: Literal["min", "max"] = "min"

    @model_validator(mode="after")
    def check_bounds(self) -> GoldenSectionRequest:
        if self.a >= self.b:
            raise ValueError("a must be strictly less than b")
        return self


class BisectionMethodRequest(BaseModel):
    function_name: Literal["cubic_root", "cos_minus_x"] = "cubic_root"
    a: float = 1.0
    b: float = 2.0
    tol: float = Field(default=1e-6, gt=0.0, le=1e-1)

    @model_validator(mode="after")
    def check_bounds(self) -> BisectionMethodRequest:
        if self.a >= self.b:
            raise ValueError("a must be strictly less than b")
        return self


class NewtonMethodRequest(BaseModel):
    function_name: Literal["cubic_root", "cos_minus_x"] = "cubic_root"
    x0: float = 1.5
    tol: float = Field(default=1e-8, gt=0.0, le=1e-1)
    max_iter: int = Field(default=50, ge=1, le=200)


class InterpolationMethodRequest(BaseModel):
    x: list[float] = Field(min_length=2, max_length=50)
    y: list[float] = Field(min_length=2, max_length=50)
    xq: list[float] = Field(min_length=1, max_length=100)
    method: Literal["linear", "newton"] = "linear"

    @model_validator(mode="after")
    def check_lengths(self) -> InterpolationMethodRequest:
        if len(self.x) != len(self.y):
            raise ValueError("x and y must have equal length")
        return self


class IntegrationMethodRequest(BaseModel):
    x: list[float] = Field(min_length=2, max_length=200)
    y: list[float] = Field(min_length=2, max_length=200)
    rule: Literal["trapezoid", "simpson_composite"] = "simpson_composite"

    @model_validator(mode="after")
    def check_lengths(self) -> IntegrationMethodRequest:
        if len(self.x) != len(self.y):
            raise ValueError("x and y must have equal length")
        return self


class InterpolationDengueRequest(BaseModel):
    runge_degree: int = Field(default=10, ge=4, le=18)


class OdeCompareRequest(BaseModel):
    origin: str | None = "2013-06-03"
    horizon_weeks: int = Field(default=12, ge=4, le=26)
    beta0: float | None = Field(default=None, gt=0.0, le=20.0)


class GoldenDengueRequest(BaseModel):
    train_end: str = "2013-12-23"
    tol: float = Field(default=1e-4, gt=1e-7, le=1e-1)


class ThresholdsDemoRequest(BaseModel):
    beta0: float | None = Field(default=None, gt=0.0, le=20.0)
    tol: float = Field(default=1e-6, gt=1e-10, le=1e-1)


class PeakBisectionRequest(BaseModel):
    origin: str | None = "2013-06-03"
    horizon_weeks: int = Field(default=20, ge=6, le=30)
    tol: float = Field(default=1e-5, gt=1e-9, le=1e-1)


class IntegrationDengueRequest(BaseModel):
    origin: str | None = "2013-06-03"
    horizon_weeks: int = Field(default=12, ge=4, le=26)
    capacity_per_week: float = Field(default=500.0, ge=0.0, le=1_000_000.0)
