"""Входные структуры расчётного ядра.

Ядро не знает ни про БД, ни про API: на вход получает простые объекты,
на выход отдаёт словари с результатами. Так его легко проверять тестами.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

# --- Разделы МП -------------------------------------------------------------
PAID = "PAID"          # Платный
ORGANIC = "ORGANIC"    # Органика
TV = "TV"              # ТВ
PR = "PR"              # PR
OUTDOOR = "OUTDOOR"    # Наружка
BLOGGERS = "BLOGGERS"  # Блогеры
CUSTOM = "CUSTOM"      # Кастомный канал

SECTIONS = {
    PAID: "Платный",
    ORGANIC: "Органика",
    TV: "ТВ",
    PR: "PR",
    OUTDOOR: "Наружка",
    BLOGGERS: "Блогеры",
    CUSTOM: "Кастомный канал",
}
SECTION_ORDER = [PAID, ORGANIC, BLOGGERS, CUSTOM, TV, PR, OUTDOOR]

# Группы для итогов
DIGITAL_SECTIONS = {PAID, ORGANIC, BLOGGERS, CUSTOM}
OTHER_SECTIONS = {TV, PR, OUTDOOR}
# Разделы, которые делятся по месяцам раскладкой %; остальные — в месяц исполнения
SPLIT_BY_SHARES = {PAID, ORGANIC}

# --- Схемы расчёта строки -------------------------------------------------------
CPM = "CPM"            # вводим МО, CPM, CR → бюджет, просмотры, CPV
CPV = "CPV"            # вводим бюджет, CPV → просмотры
ORG_PCT = "ORG_PCT"    # органика: МО = % от платного МО того же формата
ORG_UNIT = "ORG_UNIT"  # органика: МО = единицы × норматив
VIEWS = "VIEWS"        # вводим просмотры (ТВ и т. п.) → остальное по коэффициентам
PR_SCHEME = "PR"       # PR: МО и МИ целиком или по аудиториям
MANUAL = "MANUAL"      # всё вручную

SCHEMES = {
    CPM: "CPM (покупка показов)",
    CPV: "CPV (покупка просмотров)",
    ORG_PCT: "Органика: % от платного МО",
    ORG_UNIT: "Органика: МО на единицу контента",
    VIEWS: "Ввод просмотров (ТВ)",
    PR_SCHEME: "PR (МО и МИ)",
    MANUAL: "Ручной ввод",
}

# Поля, которые вводятся в каждой схеме. Остальные — расчётные.
NUMERIC_FIELDS = [
    "units", "budget", "cpm", "reach", "cr_view", "cpv", "views",
    "subsidized", "active", "views50", "depth", "media_index",
    "org_pct", "org_per_unit",
]
SCHEME_INPUTS = {
    CPM: ["units", "cpm", "reach", "cr_view", "depth"],
    CPV: ["units", "budget", "cpv", "reach", "depth"],
    ORG_PCT: ["units", "budget", "org_pct", "depth"],
    ORG_UNIT: ["units", "budget", "org_per_unit", "depth"],
    VIEWS: ["units", "budget", "views", "depth"],
    PR_SCHEME: ["budget", "reach", "media_index"],
    MANUAL: ["units", "budget", "cpm", "reach", "cr_view", "cpv", "views",
             "subsidized", "active", "views50", "depth", "media_index"],
}
DEFAULT_SCHEME = {
    PAID: CPM, ORGANIC: ORG_PCT, TV: VIEWS, PR: PR_SCHEME,
    OUTDOOR: MANUAL, BLOGGERS: MANUAL, CUSTOM: MANUAL,
}

# --- Метрики и базы коэффициентов ---------------------------------------------
METRICS = {
    "active": "Активные",
    "subsidized": "Субсидийные",
    "views50": "Просмотры 50%+",
    "reach": "Медиаохват",
    "org_norm": "Норматив органики",
}
BASES = {
    "reach": "Медиаохват",
    "views": "Просмотры",
    "active": "Активные",
    "units": "Единицы контента",
    "paid_reach": "% от платного МО (норматив)",
}


@dataclass
class Coef:
    """Одна строка реестра коэффициентов. None в ключе = «для всех»."""
    metric: str
    base: str
    value: float
    traffic: str | None = None
    channel: str | None = None
    format: str | None = None
    content_type: str | None = None
    platform: str | None = None
    id: int = 0


@dataclass
class Split:
    """PR по аудиториям."""
    audience: str | None
    reach: float | None = None
    media_index: float | None = None


@dataclass
class Row:
    id: int
    scheme: str
    channel: str | None = None
    platform: str | None = None
    format: str | None = None
    content_type: str | None = None
    units: float | None = None
    budget: float | None = None
    cpm: float | None = None
    reach: float | None = None
    cr_view: float | None = None
    cpv: float | None = None
    views: float | None = None
    subsidized: float | None = None
    active: float | None = None
    views50: float | None = None
    depth: float | None = None
    media_index: float | None = None
    org_pct: float | None = None       # в процентах: 3 = 3%
    org_per_unit: float | None = None
    exec_month: int | None = None      # индекс месяца сетки 0..11 (ТВ, PR, блогеры, кастом)
    start_date: date | None = None     # наружка
    pr_mode: str = "total"             # total | split
    splits: list[Split] = field(default_factory=list)
    manual: set[str] = field(default_factory=set)  # расчётные поля, перезаписанные вручную
    is_conditional: bool = False
    to_organic: bool = True            # платная строка входит в базу органики
    title: str | None = None


@dataclass
class Block:
    id: int
    section: str
    title: str
    audience: str | None = None
    content_type: str | None = None
    rows: list[Row] = field(default_factory=list)


@dataclass
class Plan:
    grid_start: date                     # первый месяц сетки (1-е число)
    shares: list[float]                  # 12 значений, % месяца
    blocks: list[Block]
    budget_project: float = 0.0
    cash_shift: int = 3
    include_conditional: bool = False
    promo_start: date | None = None
    kpi_manual: dict[str, dict[int, float]] = field(default_factory=dict)  # код → {0: год, 1..4: квартал}
