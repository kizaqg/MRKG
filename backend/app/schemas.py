"""Схемы запросов API (Pydantic) с валидацией ввода."""
from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

from calc.model import NUMERIC_FIELDS, SCHEMES, SECTIONS

NonNeg = Field(default=None, ge=0)


class Patch(BaseModel):
    """Частичное обновление: применяются только переданные поля."""
    model_config = ConfigDict(extra="forbid")


class DictItemIn(Patch):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    parent_id: int | None = None
    sort: int | None = None
    is_active: bool | None = None


class ProjectIn(Patch):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    customer: str | None = None
    description: str | None = None
    loms: str | None = None
    target_audience: str | None = None
    subsidy_source_id: int | None = None
    project_start: date | None = None
    project_end: date | None = None


class VersionIn(Patch):
    label: str | None = Field(default=None, min_length=1, max_length=255)
    promo_start: date | None = None
    promo_end: date | None = None
    grid_start: date | None = None
    budget_project: float | None = NonNeg
    cash_shift: int | None = Field(default=None, ge=0, le=24)
    include_conditional: bool | None = None
    month_shares: list[float] | None = None
    comment: str | None = None

    @field_validator("month_shares")
    @classmethod
    def _shares(cls, v):
        if v is None:
            return v
        if len(v) != 12:
            raise ValueError("Нужно 12 значений % по месяцам")
        if any(x < 0 or x > 100 for x in v):
            raise ValueError("% месяца должен быть от 0 до 100")
        return v

    @field_validator("grid_start")
    @classmethod
    def _first_day(cls, v):
        return v.replace(day=1) if v else v


class BlockIn(Patch):
    section: str | None = None
    title: str | None = Field(default=None, max_length=255)
    audience_id: int | None = None
    content_type_id: int | None = None
    sort: int | None = None

    @field_validator("section")
    @classmethod
    def _section(cls, v):
        if v is not None and v not in SECTIONS:
            raise ValueError(f"Неизвестный раздел: {v}")
        return v


class RowIn(Patch):
    scheme: str | None = None
    channel_id: int | None = None
    platform_id: int | None = None
    format_id: int | None = None
    content_type_id: int | None = None
    title: str | None = None
    units: float | None = NonNeg
    budget: float | None = NonNeg
    cpm: float | None = NonNeg
    reach: float | None = NonNeg
    cr_view: float | None = NonNeg
    cpv: float | None = NonNeg
    views: float | None = NonNeg
    subsidized: float | None = NonNeg
    active: float | None = NonNeg
    views50: float | None = NonNeg
    depth: float | None = Field(default=None, ge=0, le=1)
    media_index: float | None = NonNeg
    org_pct: float | None = Field(default=None, ge=0, le=100)
    org_per_unit: float | None = NonNeg
    exec_month: int | None = Field(default=None, ge=0, le=11)
    start_date: date | None = None
    end_date: date | None = None
    pr_mode: str | None = None
    manual_fields: list[str] | None = None
    is_conditional: bool | None = None
    to_organic: bool | None = None
    comment: str | None = None
    sort: int | None = None

    @field_validator("scheme")
    @classmethod
    def _scheme(cls, v):
        if v is not None and v not in SCHEMES:
            raise ValueError(f"Неизвестная схема расчёта: {v}")
        return v

    @field_validator("pr_mode")
    @classmethod
    def _pr_mode(cls, v):
        if v is not None and v not in ("total", "split"):
            raise ValueError("Режим PR: total или split")
        return v

    @field_validator("manual_fields")
    @classmethod
    def _manual(cls, v):
        if v is not None and any(f not in NUMERIC_FIELDS for f in v):
            raise ValueError("Неизвестное поле в manual_fields")
        return v


class SplitIn(BaseModel):
    audience_id: int | None = None
    reach: float | None = NonNeg
    media_index: float | None = NonNeg


class KpiManualIn(BaseModel):
    kpi_code: str
    quarter: int = Field(ge=0, le=4)   # 0 — год одним числом
    value: float | None = None          # None — удалить значение


class CopyIn(BaseModel):
    project_id: int | None = None
    label: str | None = None


class CoefSetIn(Patch):
    title: str | None = Field(default=None, min_length=1)
    valid_from: date | None = None
    comment: str | None = None
    copy_from_id: int | None = None


class CoefficientIn(Patch):
    traffic: str | None = None
    channel_id: int | None = None
    format_id: int | None = None
    content_type_id: int | None = None
    platform_id: int | None = None
    metric: str | None = None
    base: str | None = None
    value: float | None = None
    note: str | None = None


class BenchmarkIn(Patch):
    project_name: str | None = None
    year: int | None = Field(default=None, ge=2000, le=2100)
    kind: str | None = None
    budget: float | None = NonNeg
    reach: float | None = NonNeg
    subsidized: float | None = NonNeg
    active: float | None = NonNeg
    depth: float | None = Field(default=None, ge=0, le=1)
    comment: str | None = None
