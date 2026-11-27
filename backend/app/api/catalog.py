"""Справочники, КПЭ, бенчмарки и служебные списки (разделы, схемы, метрики)."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from calc.model import BASES, DEFAULT_SCHEME, METRICS, SCHEME_INPUTS, SCHEMES, SECTION_ORDER, SECTIONS

from .. import models as m
from ..db import get_session
from ..schemas import BenchmarkIn, DictItemIn
from ..services import STATUS_NAMES
from .common import apply, get_or_404, to_dict

router = APIRouter(prefix="/api", tags=["Справочники"])

DICT_KINDS = {
    "audience": "Аудитории",
    "channel": "Каналы продвижения",
    "platform": "Площадки",
    "format": "Форматы",
    "content_type": "Типы контента",
    "subsidy_source": "Источники субсидии",
}

FIELD_NAMES = {
    "units": "Ед. контента", "budget": "Бюджет", "cpm": "CPM", "reach": "Медиаохват",
    "cr_view": "CR показ→просмотр", "cpv": "CPV", "views": "Просмотры", "subsidized": "Субсидийные",
    "active": "Активные", "views50": "Просмотры 50%+", "depth": "Глубина", "media_index": "МИ",
    "org_pct": "Норматив, % от платного МО", "org_per_unit": "Норматив, МО на единицу",
}


@router.get("/meta")
def meta():
    """Списки для интерфейса: разделы, схемы расчёта, какие поля вводятся в схеме."""
    return {
        "sections": [{"code": k, "name": SECTIONS[k], "default_scheme": DEFAULT_SCHEME[k]} for k in SECTION_ORDER],
        "schemes": [{"code": k, "name": v, "inputs": SCHEME_INPUTS[k]} for k, v in SCHEMES.items()],
        "fields": FIELD_NAMES,
        "metrics": METRICS,
        "bases": BASES,
        "statuses": STATUS_NAMES,
        "dict_kinds": DICT_KINDS,
    }


@router.get("/dict")
def list_dict(s: Session = Depends(get_session)):
    items = s.scalars(select(m.DictItem).order_by(m.DictItem.kind, m.DictItem.sort, m.DictItem.name)).all()
    out = {k: [] for k in DICT_KINDS}
    for i in items:
        out.setdefault(i.kind, []).append(to_dict(i))
    return out


@router.post("/dict/{kind}")
def add_dict(kind: str, data: DictItemIn, s: Session = Depends(get_session)):
    if kind not in DICT_KINDS:
        from fastapi import HTTPException
        raise HTTPException(404, "Неизвестный справочник")
    item = m.DictItem(kind=kind, name=(data.name or "").strip(), parent_id=data.parent_id,
                      sort=data.sort if data.sort is not None else 1000)
    s.add(item)
    s.commit()
    return to_dict(item)


@router.patch("/dict/items/{item_id}")
def edit_dict(item_id: int, data: DictItemIn, s: Session = Depends(get_session)):
    item = get_or_404(s, m.DictItem, item_id, "Элемент справочника")
    apply(item, data)
    s.commit()
    return to_dict(item)


@router.get("/kpi-defs")
def kpi_defs(s: Session = Depends(get_session)):
    return [to_dict(k) for k in s.scalars(select(m.KpiDef).order_by(m.KpiDef.sort))]


def _bench(b: m.Benchmark) -> dict:
    d = to_dict(b)

    def div(a, c):
        return a / c if a is not None and c else None
    d["per_reach"] = div(b.budget, b.reach)
    d["per_subsidized"] = div(b.budget, b.subsidized)
    d["per_active"] = div(b.budget, b.active)
    return d


@router.get("/benchmarks")
def list_benchmarks(s: Session = Depends(get_session)):
    q = select(m.Benchmark).order_by(m.Benchmark.project_name, m.Benchmark.year, m.Benchmark.kind)
    return [_bench(b) for b in s.scalars(q)]


@router.post("/benchmarks")
def add_benchmark(data: BenchmarkIn, s: Session = Depends(get_session)):
    b = m.Benchmark(project_name=data.project_name or "Новый", year=data.year or 2027, kind=data.kind or "план")
    apply(b, data)
    s.add(b)
    s.commit()
    return _bench(b)


@router.patch("/benchmarks/{bid}")
def edit_benchmark(bid: int, data: BenchmarkIn, s: Session = Depends(get_session)):
    b = get_or_404(s, m.Benchmark, bid, "Бенчмарк")
    apply(b, data)
    s.commit()
    return _bench(b)


@router.delete("/benchmarks/{bid}")
def del_benchmark(bid: int, s: Session = Depends(get_session)):
    s.delete(get_or_404(s, m.Benchmark, bid, "Бенчмарк"))
    s.commit()
    return {"ok": True}
