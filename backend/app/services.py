"""Бизнес-логика поверх БД: сборка МП для расчётного ядра, утверждение, копирование, сид."""
from __future__ import annotations

from datetime import date, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from calc import engine as calc_engine
from calc.model import Block, Coef, Plan, Row, Split

from . import models as m
from . import seed_data

STATUS_NAMES = {"draft": "Черновик", "approved": "Утверждён", "archived": "Архив"}


# --- Справочники ------------------------------------------------------------------

def dict_names(s: Session) -> dict[int, str]:
    return {i.id: i.name for i in s.scalars(select(m.DictItem))}


def dict_id(s: Session, kind: str, name: str | None, parent_id: int | None = None) -> int | None:
    """id элемента справочника по имени; если нет — создаёт."""
    if not name:
        return None
    q = select(m.DictItem).where(m.DictItem.kind == kind, m.DictItem.name == name)
    item = s.scalars(q).first()
    if item is None:
        item = m.DictItem(kind=kind, name=name, parent_id=parent_id, sort=1000)
        s.add(item)
        s.flush()
    return item.id


# --- Коэффициенты ---------------------------------------------------------------

def active_coef_set(s: Session) -> m.CoefSet | None:
    """Действующий набор: самый поздний с датой вступления не позже сегодня (иначе — самый поздний)."""
    sets = s.scalars(select(m.CoefSet).order_by(m.CoefSet.valid_from, m.CoefSet.id)).all()
    if not sets:
        return None
    current = [x for x in sets if x.valid_from <= date.today()]
    return (current or sets)[-1]


def coefs_of(s: Session, coef_set: m.CoefSet | None) -> list[Coef]:
    if coef_set is None:
        return []
    n = dict_names(s)
    return [Coef(metric=c.metric, base=c.base, value=c.value, traffic=c.traffic,
                 channel=n.get(c.channel_id), format=n.get(c.format_id),
                 content_type=n.get(c.content_type_id), platform=n.get(c.platform_id), id=c.id)
            for c in coef_set.coefficients]


def version_coef_set(s: Session, v: m.PlanVersion) -> m.CoefSet | None:
    """Утверждённый/архивный МП считается по зафиксированному набору, черновик — по действующему."""
    if v.coef_set_id:
        return s.get(m.CoefSet, v.coef_set_id)
    return active_coef_set(s)


# --- Расчёт ---------------------------------------------------------------------

def to_calc_plan(s: Session, v: m.PlanVersion) -> Plan:
    n = dict_names(s)
    blocks = []
    for b in v.blocks:
        rows = [Row(
            id=r.id, scheme=r.scheme, channel=n.get(r.channel_id), platform=n.get(r.platform_id),
            format=n.get(r.format_id), content_type=n.get(r.content_type_id), title=r.title,
            units=r.units, budget=r.budget, cpm=r.cpm, reach=r.reach, cr_view=r.cr_view, cpv=r.cpv,
            views=r.views, subsidized=r.subsidized, active=r.active, views50=r.views50, depth=r.depth,
            media_index=r.media_index, org_pct=r.org_pct, org_per_unit=r.org_per_unit,
            exec_month=r.exec_month, start_date=r.start_date, pr_mode=r.pr_mode or "total",
            splits=[Split(n.get(x.audience_id), x.reach, x.media_index) for x in r.splits],
            manual=set(r.manual_fields or []), is_conditional=r.is_conditional,
            to_organic=r.to_organic if r.to_organic is not None else True,
        ) for r in b.rows]
        blocks.append(Block(id=b.id, section=b.section, title=b.title, audience=n.get(b.audience_id),
                            content_type=n.get(b.content_type_id), rows=rows))
    kpi: dict[str, dict[int, float]] = {}
    for k in v.kpi_manual:
        kpi.setdefault(k.kpi_code, {})[k.quarter] = k.value
    return Plan(grid_start=v.grid_start, shares=list(v.month_shares or []), blocks=blocks,
                budget_project=v.budget_project or 0, cash_shift=v.cash_shift,
                include_conditional=v.include_conditional, promo_start=v.promo_start, kpi_manual=kpi)


def calculate(s: Session, v: m.PlanVersion, coef_set_id: int | None = None) -> dict:
    cs = s.get(m.CoefSet, coef_set_id) if coef_set_id else version_coef_set(s, v)
    result = calc_engine.calc_plan(to_calc_plan(s, v), coefs_of(s, cs))
    result["coef_set"] = {"id": cs.id, "title": cs.title} if cs else None
    return result


def compare(s: Session, v: m.PlanVersion, coef_set_id: int) -> dict:
    base = calculate(s, v)
    other = calculate(s, v, coef_set_id)
    out = calc_engine.compare(base, other)
    out["base_set"] = base["coef_set"]
    out["other_set"] = other["coef_set"]
    return out


# --- Статусы и копирование ---------------------------------------------------------

def ensure_editable(v: m.PlanVersion):
    if v.status != "draft":
        raise HTTPException(409, f"Версия «{v.label}» в статусе «{STATUS_NAMES[v.status]}» — "
                                 "редактирование запрещено. Создайте копию.")


def approve(s: Session, v: m.PlanVersion):
    ensure_editable(v)
    result = calculate(s, v)
    if abs(result["share_sum"] - 100) > 1e-6:
        raise HTTPException(422, f"Нельзя утвердить: сумма % по месяцам = {result['share_sum']:g}, должна быть 100")
    if not result["blocks"]:
        raise HTTPException(422, "Нельзя утвердить пустой МП")
    cs = version_coef_set(s, v)
    v.coef_set_id = cs.id if cs else None
    v.snapshot = result
    v.status = "approved"
    v.approved_at = datetime.now()


def copy_version(s: Session, v: m.PlanVersion, project_id: int | None, label: str | None) -> m.PlanVersion:
    new = m.PlanVersion(
        project_id=project_id or v.project_id, label=label or f"{v.label} (копия)", status="draft",
        promo_start=v.promo_start, promo_end=v.promo_end, grid_start=v.grid_start,
        budget_project=v.budget_project, cash_shift=v.cash_shift,
        include_conditional=v.include_conditional, month_shares=list(v.month_shares or []),
        comment=v.comment,
    )
    s.add(new)
    for b in v.blocks:
        nb = m.PlanBlock(section=b.section, audience_id=b.audience_id, content_type_id=b.content_type_id,
                         title=b.title, sort=b.sort)
        new.blocks.append(nb)
        for r in b.rows:
            cols = {c.name: getattr(r, c.name) for c in m.PlanRow.__table__.columns
                    if c.name not in ("id", "block_id")}
            nr = m.PlanRow(**cols)
            nr.manual_fields = list(r.manual_fields or [])
            nr.splits = [m.RowAudienceSplit(audience_id=x.audience_id, reach=x.reach, media_index=x.media_index)
                         for x in r.splits]
            nb.rows.append(nr)
    for k in v.kpi_manual:
        new.kpi_manual.append(m.KpiManual(kpi_code=k.kpi_code, quarter=k.quarter, value=k.value))
    s.flush()
    return new


# --- Начальное наполнение ------------------------------------------------------------

def seed(s: Session, with_plans: bool = True):
    """Заполняет пустую БД справочниками, коэффициентами, бенчмарками и тестовыми МП."""
    if s.scalars(select(m.DictItem).limit(1)).first():
        return False
    for kind, names in seed_data.DICTIONARIES.items():
        for i, name in enumerate(names):
            s.add(m.DictItem(kind=kind, name=name, sort=i))
    s.flush()
    for i, (ch, pl) in enumerate(seed_data.PLATFORMS):
        s.add(m.DictItem(kind="platform", name=pl, parent_id=dict_id(s, "channel", ch), sort=i))
    for i, (code, name, comp) in enumerate(seed_data.KPI_DEFS):
        s.add(m.KpiDef(code=code, name=name, is_computed=comp, sort=i))
    cs = m.CoefSet(**seed_data.COEF_SET)
    s.add(cs)
    s.flush()
    for t, ch, f, ct, pl, metric, base, value, note in seed_data.COEFFICIENTS:
        cs.coefficients.append(m.Coefficient(
            traffic=t, channel_id=dict_id(s, "channel", ch), format_id=dict_id(s, "format", f),
            content_type_id=dict_id(s, "content_type", ct), platform_id=dict_id(s, "platform", pl),
            metric=metric, base=base, value=value, note=note or None))
    for name, year, kind, budget, reach, subs, active, depth in seed_data.BENCHMARKS:
        s.add(m.Benchmark(project_name=name, year=year, kind=kind, budget=budget, reach=reach,
                          subsidized=subs, active=active, depth=depth))
    if with_plans:
        for p in seed_data.PLANS:
            load_plan(s, p)
    s.commit()
    return True


def load_plan(s: Session, p: dict) -> m.PlanVersion:
    pd = dict(p["project"])
    pd["subsidy_source_id"] = dict_id(s, "subsidy_source", pd.pop("subsidy_source", None))
    project = m.Project(**pd)
    s.add(project)
    vd = dict(p["version"])
    vd["month_shares"] = vd.pop("shares")
    v = m.PlanVersion(status="draft", **vd)
    project.versions.append(v)
    for bi, b in enumerate(p["blocks"]):
        block = m.PlanBlock(section=b["section"], title=b["title"], sort=bi,
                            audience_id=dict_id(s, "audience", b.get("audience")),
                            content_type_id=dict_id(s, "content_type", b.get("content_type")))
        v.blocks.append(block)
        for ri, r in enumerate(b["rows"]):
            r = dict(r)
            row = m.PlanRow(
                scheme=r.pop("scheme"), sort=ri,
                channel_id=dict_id(s, "channel", r.pop("channel", None)),
                platform_id=dict_id(s, "platform", r.pop("platform", None)),
                format_id=dict_id(s, "format", r.pop("format", None)),
                content_type_id=dict_id(s, "content_type", r.pop("content_type", None)),
                manual_fields=r.pop("manual", []), **r)
            block.rows.append(row)
    s.flush()
    return v
