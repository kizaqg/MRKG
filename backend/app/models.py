"""Модель данных MRKG (SQLAlchemy). Описание сущностей — docs/stage2-design.md, раздел 2.2."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

Num = Float  # плановые показатели храним как числа с плавающей точкой


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


# --- Справочники ------------------------------------------------------------------

class DictItem(Base):
    """Элемент справочника. kind: audience, channel, platform, format, content_type, subsidy_source."""
    __tablename__ = "dict_item"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    name: Mapped[str] = mapped_column(String(255))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("dict_item.id"))  # площадка → канал
    sort: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class KpiDef(Base):
    """КПЭ Карточки ПК. Расчётные считаются из МП, остальные вводятся вручную."""
    __tablename__ = "kpi_def"
    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    is_computed: Mapped[bool] = mapped_column(Boolean, default=False)
    sort: Mapped[int] = mapped_column(Integer, default=0)


# --- Коэффициенты ---------------------------------------------------------------

class CoefSet(Base, TimestampMixin):
    """Набор коэффициентов («Апдейт от …»). Старые наборы не удаляются — это журнал методик."""
    __tablename__ = "coef_set"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    valid_from: Mapped[date] = mapped_column(Date)
    comment: Mapped[str | None] = mapped_column(Text)
    coefficients: Mapped[list[Coefficient]] = relationship(back_populates="coef_set", cascade="all, delete-orphan")


class Coefficient(Base):
    __tablename__ = "coefficient"
    id: Mapped[int] = mapped_column(primary_key=True)
    coef_set_id: Mapped[int] = mapped_column(ForeignKey("coef_set.id", ondelete="CASCADE"), index=True)
    traffic: Mapped[str | None] = mapped_column(String(16))   # раздел: PAID, ORGANIC, TV… ; None = все
    channel_id: Mapped[int | None] = mapped_column(ForeignKey("dict_item.id"))
    format_id: Mapped[int | None] = mapped_column(ForeignKey("dict_item.id"))
    content_type_id: Mapped[int | None] = mapped_column(ForeignKey("dict_item.id"))
    platform_id: Mapped[int | None] = mapped_column(ForeignKey("dict_item.id"))
    metric: Mapped[str] = mapped_column(String(32))
    base: Mapped[str] = mapped_column(String(32))
    value: Mapped[float] = mapped_column(Num)
    note: Mapped[str | None] = mapped_column(Text)
    coef_set: Mapped[CoefSet] = relationship(back_populates="coefficients")


# --- Проекты и версии МП -----------------------------------------------------------

class Project(Base, TimestampMixin):
    __tablename__ = "project"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    customer: Mapped[str | None] = mapped_column(String(255))   # Заказчик: кто заказал МП
    description: Mapped[str | None] = mapped_column(Text)
    loms: Mapped[str | None] = mapped_column(Text)               # ЛОМы
    target_audience: Mapped[str | None] = mapped_column(Text)    # ЦА, текст
    subsidy_source_id: Mapped[int | None] = mapped_column(ForeignKey("dict_item.id"))
    project_start: Mapped[date | None] = mapped_column(Date)
    project_end: Mapped[date | None] = mapped_column(Date)
    versions: Mapped[list[PlanVersion]] = relationship(back_populates="project", cascade="all, delete-orphan",
                                                       order_by="PlanVersion.id")


class PlanVersion(Base, TimestampMixin):
    """Версия МП. status: draft → approved → archived. Утверждённая версия только для чтения."""
    __tablename__ = "plan_version"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(255), default="Черновик")
    status: Mapped[str] = mapped_column(String(16), default="draft")
    promo_start: Mapped[date | None] = mapped_column(Date)
    promo_end: Mapped[date | None] = mapped_column(Date)
    grid_start: Mapped[date] = mapped_column(Date)
    budget_project: Mapped[float] = mapped_column(Num, default=0)
    cash_shift: Mapped[int] = mapped_column(Integer, default=3)
    include_conditional: Mapped[bool] = mapped_column(Boolean, default=False)
    month_shares: Mapped[list] = mapped_column(JSON, default=lambda: [0.0] * 12)
    coef_set_id: Mapped[int | None] = mapped_column(ForeignKey("coef_set.id"))  # фиксируется при утверждении
    snapshot: Mapped[dict | None] = mapped_column(JSON)   # расчёт на момент утверждения
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    comment: Mapped[str | None] = mapped_column(Text)
    project: Mapped[Project] = relationship(back_populates="versions")
    blocks: Mapped[list[PlanBlock]] = relationship(back_populates="version", cascade="all, delete-orphan",
                                                   order_by="PlanBlock.sort, PlanBlock.id")
    kpi_manual: Mapped[list[KpiManual]] = relationship(back_populates="version", cascade="all, delete-orphan")


class PlanBlock(Base):
    __tablename__ = "plan_block"
    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("plan_version.id", ondelete="CASCADE"), index=True)
    section: Mapped[str] = mapped_column(String(16))
    audience_id: Mapped[int | None] = mapped_column(ForeignKey("dict_item.id"))
    content_type_id: Mapped[int | None] = mapped_column(ForeignKey("dict_item.id"))
    title: Mapped[str] = mapped_column(String(255))
    sort: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[PlanVersion] = relationship(back_populates="blocks")
    rows: Mapped[list[PlanRow]] = relationship(back_populates="block", cascade="all, delete-orphan",
                                               order_by="PlanRow.sort, PlanRow.id")


class PlanRow(Base):
    __tablename__ = "plan_row"
    id: Mapped[int] = mapped_column(primary_key=True)
    block_id: Mapped[int] = mapped_column(ForeignKey("plan_block.id", ondelete="CASCADE"), index=True)
    scheme: Mapped[str] = mapped_column(String(16))
    channel_id: Mapped[int | None] = mapped_column(ForeignKey("dict_item.id"))
    platform_id: Mapped[int | None] = mapped_column(ForeignKey("dict_item.id"))
    format_id: Mapped[int | None] = mapped_column(ForeignKey("dict_item.id"))
    content_type_id: Mapped[int | None] = mapped_column(ForeignKey("dict_item.id"))
    title: Mapped[str | None] = mapped_column(String(255))   # для кастомного канала, блогеров
    units: Mapped[float | None] = mapped_column(Num)
    budget: Mapped[float | None] = mapped_column(Num)
    cpm: Mapped[float | None] = mapped_column(Num)
    reach: Mapped[float | None] = mapped_column(Num)
    cr_view: Mapped[float | None] = mapped_column(Num)
    cpv: Mapped[float | None] = mapped_column(Num)
    views: Mapped[float | None] = mapped_column(Num)
    subsidized: Mapped[float | None] = mapped_column(Num)
    active: Mapped[float | None] = mapped_column(Num)
    views50: Mapped[float | None] = mapped_column(Num)
    depth: Mapped[float | None] = mapped_column(Num)
    media_index: Mapped[float | None] = mapped_column(Num)
    org_pct: Mapped[float | None] = mapped_column(Num)
    org_per_unit: Mapped[float | None] = mapped_column(Num)
    exec_month: Mapped[int | None] = mapped_column(Integer)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    pr_mode: Mapped[str] = mapped_column(String(8), default="total")
    manual_fields: Mapped[list] = mapped_column(JSON, default=list)
    is_conditional: Mapped[bool] = mapped_column(Boolean, default=False)
    # платная строка входит в базу органики (% от платного МО своего формата)
    to_organic: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    comment: Mapped[str | None] = mapped_column(Text)
    sort: Mapped[int] = mapped_column(Integer, default=0)
    block: Mapped[PlanBlock] = relationship(back_populates="rows")
    splits: Mapped[list[RowAudienceSplit]] = relationship(back_populates="row", cascade="all, delete-orphan")


class RowAudienceSplit(Base):
    """PR по аудиториям."""
    __tablename__ = "row_audience_split"
    id: Mapped[int] = mapped_column(primary_key=True)
    row_id: Mapped[int] = mapped_column(ForeignKey("plan_row.id", ondelete="CASCADE"), index=True)
    audience_id: Mapped[int | None] = mapped_column(ForeignKey("dict_item.id"))
    reach: Mapped[float | None] = mapped_column(Num)
    media_index: Mapped[float | None] = mapped_column(Num)
    row: Mapped[PlanRow] = relationship(back_populates="splits")


class KpiManual(Base):
    """Ручное значение КПЭ: quarter 1..4 — квартал сетки, 0 — одним числом за год."""
    __tablename__ = "kpi_manual"
    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("plan_version.id", ondelete="CASCADE"), index=True)
    kpi_code: Mapped[str] = mapped_column(ForeignKey("kpi_def.code"))
    quarter: Mapped[int] = mapped_column(Integer)
    value: Mapped[float] = mapped_column(Num)
    version: Mapped[PlanVersion] = relationship(back_populates="kpi_manual")


class Benchmark(Base):
    __tablename__ = "benchmark"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_name: Mapped[str] = mapped_column(String(255))
    year: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(16))  # план | факт
    budget: Mapped[float | None] = mapped_column(Num)
    reach: Mapped[float | None] = mapped_column(Num)
    subsidized: Mapped[float | None] = mapped_column(Num)
    active: Mapped[float | None] = mapped_column(Num)
    depth: Mapped[float | None] = mapped_column(Num)
    comment: Mapped[str | None] = mapped_column(Text)


# --- Импорт ---------------------------------------------------------------------

class ImportTemplate(Base, TimestampMixin):
    """Шаблон сопоставления: заголовок колонки файла → поле МП (и выбранный лист)."""
    __tablename__ = "import_template"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    config: Mapped[dict] = mapped_column(JSON, default=dict)


class ImportJob(Base, TimestampMixin):
    """Один импорт файла: настройки мастера, результат и отчёт."""
    __tablename__ = "import_job"
    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(1024))
    status: Mapped[str] = mapped_column(String(16), default="draft")   # draft | done
    template_id: Mapped[int | None] = mapped_column(ForeignKey("import_template.id", ondelete="SET NULL"))
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    report: Mapped[dict | None] = mapped_column(JSON)
    version_id: Mapped[int | None] = mapped_column(ForeignKey("plan_version.id", ondelete="SET NULL"))
