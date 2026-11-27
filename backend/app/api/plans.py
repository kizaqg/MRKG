"""Проекты, версии МП, блоки и строки, ручные КПЭ, расчёт и сравнение."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from calc.engine import find_coef
from calc.model import DEFAULT_SCHEME, ORG_PCT, ORG_UNIT, SECTIONS

from .. import models as m
from .. import services as sv
from ..config import settings
from ..db import get_session
from ..schemas import BlockIn, CopyIn, KpiManualIn, ProjectIn, RowIn, SplitIn, VersionIn
from .common import apply, get_or_404, to_dict, version_of_block, version_of_row

router = APIRouter(prefix="/api", tags=["Медиапланы"])


def _version_brief(s: Session, v: m.PlanVersion) -> dict:
    d = to_dict(v, exclude=("snapshot",))
    calc = v.snapshot if v.snapshot else sv.calculate(s, v)
    d["budget"] = calc["budget"]
    d["status_name"] = sv.STATUS_NAMES[v.status]
    return d


def _project(s: Session, p: m.Project, with_versions=True) -> dict:
    d = to_dict(p)
    names = sv.dict_names(s)
    d["subsidy_source"] = names.get(p.subsidy_source_id)
    if with_versions:
        d["versions"] = [_version_brief(s, v) for v in p.versions]
    return d


# --- Проекты ----------------------------------------------------------------------

@router.get("/projects")
def list_projects(s: Session = Depends(get_session)):
    return [_project(s, p) for p in s.scalars(select(m.Project).order_by(m.Project.id.desc()))]


@router.post("/projects")
def create_project(data: ProjectIn, s: Session = Depends(get_session)):
    p = m.Project(name=data.name or "Новый проект")
    apply(p, data)
    s.add(p)
    # у нового проекта сразу есть черновик МП
    start = data.project_start or date.today()
    grid = date(start.year, (start.month - 1) // 3 * 3 + 1, 1)
    p.versions.append(m.PlanVersion(label="Черновик", grid_start=grid, promo_start=data.project_start,
                                    cash_shift=settings.default_cash_shift, month_shares=[0.0] * 12))
    s.commit()
    return _project(s, p)


@router.get("/projects/{pid}")
def get_project(pid: int, s: Session = Depends(get_session)):
    return _project(s, get_or_404(s, m.Project, pid, "Проект"))


@router.patch("/projects/{pid}")
def edit_project(pid: int, data: ProjectIn, s: Session = Depends(get_session)):
    p = get_or_404(s, m.Project, pid, "Проект")
    apply(p, data)
    s.commit()
    return _project(s, p)


@router.delete("/projects/{pid}")
def delete_project(pid: int, s: Session = Depends(get_session)):
    p = get_or_404(s, m.Project, pid, "Проект")
    if any(v.status == "approved" for v in p.versions):
        raise HTTPException(409, "В проекте есть утверждённые версии. Сначала переведите их в архив.")
    s.delete(p)
    s.commit()
    return {"ok": True}


# --- Версии -----------------------------------------------------------------------

@router.post("/projects/{pid}/versions")
def create_version(pid: int, data: VersionIn, s: Session = Depends(get_session)):
    p = get_or_404(s, m.Project, pid, "Проект")
    start = data.promo_start or p.project_start or date.today()
    v = m.PlanVersion(project=p, label=data.label or "Новая версия",
                      grid_start=date(start.year, (start.month - 1) // 3 * 3 + 1, 1),
                      cash_shift=settings.default_cash_shift, month_shares=[0.0] * 12)
    apply(v, data)
    s.add(v)
    s.commit()
    return {"id": v.id}


@router.get("/versions/{vid}")
def get_version(vid: int, s: Session = Depends(get_session)):
    v = get_or_404(s, m.PlanVersion, vid, "Версия МП")
    d = to_dict(v, exclude=("snapshot",))
    d["status_name"] = sv.STATUS_NAMES[v.status]
    d["project"] = _project(s, v.project, with_versions=False)
    d["blocks"] = [
        {**to_dict(b), "rows": [{**to_dict(r), "splits": [to_dict(x) for x in r.splits]} for r in b.rows]}
        for b in v.blocks
    ]
    d["kpi_manual"] = [to_dict(k) for k in v.kpi_manual]
    d["calc"] = sv.calculate(s, v)
    return d


@router.patch("/versions/{vid}")
def edit_version(vid: int, data: VersionIn, s: Session = Depends(get_session)):
    v = get_or_404(s, m.PlanVersion, vid, "Версия МП")
    only_label = set(data.model_dump(exclude_unset=True)) <= {"label", "comment"}
    if not only_label:
        sv.ensure_editable(v)
    apply(v, data)
    s.commit()
    return {"ok": True}


@router.delete("/versions/{vid}")
def delete_version(vid: int, s: Session = Depends(get_session)):
    v = get_or_404(s, m.PlanVersion, vid, "Версия МП")
    if v.status == "approved":
        raise HTTPException(409, "Утверждённую версию удалить нельзя — переведите её в архив.")
    s.delete(v)
    s.commit()
    return {"ok": True}


@router.post("/versions/{vid}/approve")
def approve_version(vid: int, s: Session = Depends(get_session)):
    v = get_or_404(s, m.PlanVersion, vid, "Версия МП")
    sv.approve(s, v)
    s.commit()
    return {"ok": True}


@router.post("/versions/{vid}/archive")
def archive_version(vid: int, s: Session = Depends(get_session)):
    v = get_or_404(s, m.PlanVersion, vid, "Версия МП")
    if v.status == "draft":
        # черновик в архив: фиксируем расчёт, чтобы он не менялся
        cs = sv.version_coef_set(s, v)
        v.coef_set_id = cs.id if cs else None
        v.snapshot = sv.calculate(s, v)
    v.status = "archived"
    s.commit()
    return {"ok": True}


@router.post("/versions/{vid}/copy")
def copy_version(vid: int, data: CopyIn, s: Session = Depends(get_session)):
    v = get_or_404(s, m.PlanVersion, vid, "Версия МП")
    if data.project_id:
        get_or_404(s, m.Project, data.project_id, "Проект")
    new = sv.copy_version(s, v, data.project_id, data.label)
    s.commit()
    return {"id": new.id}


@router.get("/versions/{vid}/compare")
def compare_version(vid: int, coef_set_id: int, s: Session = Depends(get_session)):
    v = get_or_404(s, m.PlanVersion, vid, "Версия МП")
    get_or_404(s, m.CoefSet, coef_set_id, "Набор коэффициентов")
    return sv.compare(s, v, coef_set_id)


@router.put("/versions/{vid}/kpi")
def set_kpi(vid: int, items: list[KpiManualIn], s: Session = Depends(get_session)):
    v = get_or_404(s, m.PlanVersion, vid, "Версия МП")
    sv.ensure_editable(v)
    for it in items:
        get_or_404(s, m.KpiDef, it.kpi_code, "КПЭ")
        old = [k for k in v.kpi_manual if k.kpi_code == it.kpi_code and k.quarter == it.quarter]
        for k in old:
            v.kpi_manual.remove(k)
        if it.value is not None:
            v.kpi_manual.append(m.KpiManual(kpi_code=it.kpi_code, quarter=it.quarter, value=it.value))
    s.commit()
    return {"ok": True}


# --- Блоки и строки ---------------------------------------------------------------

@router.post("/versions/{vid}/blocks")
def add_block(vid: int, data: BlockIn, s: Session = Depends(get_session)):
    v = get_or_404(s, m.PlanVersion, vid, "Версия МП")
    sv.ensure_editable(v)
    section = data.section or "PAID"
    names = sv.dict_names(s)
    title = data.title or " — ".join(x for x in (names.get(data.audience_id), names.get(data.content_type_id)) if x) \
        or SECTIONS[section]
    b = m.PlanBlock(section=section, title=title, audience_id=data.audience_id,
                    content_type_id=data.content_type_id,
                    sort=data.sort if data.sort is not None else len(v.blocks))
    v.blocks.append(b)
    s.commit()
    return {"id": b.id}


@router.patch("/blocks/{bid}")
def edit_block(bid: int, data: BlockIn, s: Session = Depends(get_session)):
    b, v = version_of_block(s, bid)
    sv.ensure_editable(v)
    apply(b, data)
    s.commit()
    return {"ok": True}


@router.delete("/blocks/{bid}")
def delete_block(bid: int, s: Session = Depends(get_session)):
    b, v = version_of_block(s, bid)
    sv.ensure_editable(v)
    s.delete(b)
    s.commit()
    return {"ok": True}


def _fill_org_norm(s: Session, v: m.PlanVersion, b: m.PlanBlock, r: m.PlanRow):
    """Подставляет норматив органики из реестра, если он ещё не задан (ответ 14)."""
    if r.scheme not in (ORG_PCT, ORG_UNIT):
        return
    field = "org_pct" if r.scheme == ORG_PCT else "org_per_unit"
    if getattr(r, field) is not None:
        return
    names = sv.dict_names(s)
    ctx = {"traffic": b.section, "channel": names.get(r.channel_id), "format": names.get(r.format_id),
           "content_type": names.get(r.content_type_id), "platform": names.get(r.platform_id)}
    want_base = "paid_reach" if r.scheme == ORG_PCT else "units"
    coefs = [c for c in sv.coefs_of(s, sv.version_coef_set(s, v)) if c.base == want_base]
    c = find_coef(coefs, "org_norm", ctx)
    if c is not None:
        setattr(r, field, c.value)


@router.post("/blocks/{bid}/rows")
def add_row(bid: int, data: RowIn, s: Session = Depends(get_session)):
    b, v = version_of_block(s, bid)
    sv.ensure_editable(v)
    r = m.PlanRow(scheme=data.scheme or DEFAULT_SCHEME[b.section], sort=len(b.rows), manual_fields=[])
    apply(r, data)
    if r.content_type_id is None:
        r.content_type_id = b.content_type_id
    b.rows.append(r)
    _fill_org_norm(s, v, b, r)
    s.commit()
    return {"id": r.id}


@router.patch("/rows/{rid}")
def edit_row(rid: int, data: RowIn, s: Session = Depends(get_session)):
    r, v = version_of_row(s, rid)
    sv.ensure_editable(v)
    apply(r, data)
    _fill_org_norm(s, v, r.block, r)
    s.commit()
    return {"ok": True}


@router.delete("/rows/{rid}")
def delete_row(rid: int, s: Session = Depends(get_session)):
    r, v = version_of_row(s, rid)
    sv.ensure_editable(v)
    s.delete(r)
    s.commit()
    return {"ok": True}


@router.put("/rows/{rid}/splits")
def set_splits(rid: int, items: list[SplitIn], s: Session = Depends(get_session)):
    r, v = version_of_row(s, rid)
    sv.ensure_editable(v)
    r.splits = [m.RowAudienceSplit(**it.model_dump()) for it in items]
    s.commit()
    return {"ok": True}
