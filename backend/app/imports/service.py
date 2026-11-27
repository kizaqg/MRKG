"""Мастер импорта: разбор файла → предпросмотр с расчётом → сохранение в МП → отчёт.

Принцип «не исправлять цифры»: если расчёт программы для строки отличается от файла,
по умолчанию значение файла сохраняется как ручная правка (жёлтая ячейка), и это
перечисляется в отчёте.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from calc import engine as calc_engine
from calc.model import Block, Plan, Row

from .. import models as m
from .. import services as sv
from ..config import ROOT_DIR
from .detect import FIELD_NAMES, classify
from .readers import ReadError, read_file

UPLOAD_DIR = ROOT_DIR / "data" / "uploads"
COMPARE_FIELDS = ["budget", "reach", "views", "subsidized", "active", "views50"]
SECTION_NAMES = {"PAID": "Платный", "ORGANIC": "Органика", "TV": "ТВ", "PR": "PR",
                 "OUTDOOR": "Наружка", "BLOGGERS": "Блогеры", "CUSTOM": "Кастомный канал"}


def store_upload(filename: str, data: bytes) -> Path:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    safe = "".join(ch for ch in Path(filename).name if ch not in '/\\:*?"<>|') or "file"
    path = UPLOAD_DIR / f"{datetime.now():%Y%m%d-%H%M%S}-{safe}"
    path.write_bytes(data)
    return path


def _platform_names(s: Session) -> set[str]:
    return {i.name for i in s.scalars(select(m.DictItem).where(m.DictItem.kind == "platform"))}


def _differs(file_v, prog_v) -> bool:
    if file_v is None:
        return False
    p = prog_v or 0.0
    return abs(file_v - p) > max(0.5, abs(file_v) * 0.0005)


def _included_rows(analysis: dict) -> list[dict]:
    return [r for r in analysis.get("rows", []) if r["kind"] == "data" and r.get("include", True)]


def _section_of(row: dict, overrides: dict) -> str:
    return (overrides.get(str(row["row"])) or {}).get("section") or row["section"]


def _to_plan(analysis: dict, overrides: dict) -> Plan:
    """Предпросмотр: МП из разобранных строк, без записи в БД."""
    blocks: dict[str, Block] = {}
    meta = {b["key"]: b for b in analysis["blocks"]}
    for r in _included_rows(analysis):
        sec = _section_of(r, overrides)
        key = r["block"] if sec == r["section"] else f"{r['block']}:{sec}"
        b = meta[r["block"]]
        blk = blocks.setdefault(key, Block(id=len(blocks) + 1, section=sec, title=b["title"],
                                           audience=b["audience"], content_type=b["content_type"]))
        v = r["values"]
        manual = {f for f in ("subsidized", "active", "views50") if r["scheme"] == "MANUAL" and v.get(f) is not None}
        blk.rows.append(Row(id=r["row"], scheme=r["scheme"], channel=r["channel"], platform=r["platform"],
                            format=r["format"], content_type=r["content_type"], manual=manual,
                            to_organic=r.get("to_organic", True),
                            **{k: v.get(k) for k in ("units", "budget", "cpm", "reach", "cr_view", "cpv", "views",
                                                     "depth", "media_index", "org_pct", "org_per_unit",
                                                     "subsidized", "active", "views50")}))
    mo = analysis.get("months") or {}
    grid = mo.get("grid_start") or date.today().replace(day=1)
    if isinstance(grid, str):
        grid = date.fromisoformat(grid)
    promo = mo.get("promo_start")
    if isinstance(promo, str):
        promo = date.fromisoformat(promo)
    return Plan(grid_start=grid, shares=mo.get("shares") or [0.0] * 12, blocks=list(blocks.values()),
                budget_project=(analysis.get("header") or {}).get("budget_project") or 0, promo_start=promo)


def _row_diffs(analysis: dict, calc: dict) -> list[dict]:
    by_id = {r["id"]: r for b in calc["blocks"] for r in b["rows"]}
    out = []
    for r in _included_rows(analysis):
        pr = by_id.get(r["row"])
        if not pr:
            continue
        for f in COMPARE_FIELDS:
            if _differs(r["file"].get(f), pr.get(f)):
                out.append({"row": r["row"], "field": f, "field_name": FIELD_NAMES[f],
                            "file": r["file"].get(f), "program": pr.get(f)})
    return out


def _totals_compare(file_total: dict | None, calc: dict, analysis: dict | None = None) -> list[dict]:
    if not file_total:
        return []
    prog = calc["totals"]["all"]
    rows = _included_rows(analysis) if analysis else []

    def rows_sum(f):
        vals = [r["file"].get(f) for r in rows]
        return sum(v for v in vals if v is not None) if rows else None
    return [{"field": f, "field_name": FIELD_NAMES[f], "file": file_total.get(f), "file_rows": rows_sum(f),
             "program": prog.get(f),
             # для итогов сверка строгая: расхождение больше 0,5 — уже «отличается»
             "match": abs((file_total.get(f) or 0) - (prog.get(f) or 0)) <= 0.5}
            for f in ("budget", "reach", "subsidized", "active", "views50") if file_total.get(f) is not None]


def analyze(s: Session, job: m.ImportJob) -> dict:
    """Разбор файла с текущими настройками задания + предпросмотр расчёта."""
    try:
        sheets = read_file(job.filename, Path(job.stored_path).read_bytes())
    except ReadError as e:
        raise HTTPException(422, str(e)) from e
    cfg = dict(job.config or {})
    if job.template_id:
        tpl = s.get(m.ImportTemplate, job.template_id)
        if tpl:
            merged = dict(tpl.config.get("header_map") or {})
            merged.update(cfg.get("header_map") or {})
            cfg["header_map"] = merged
            cfg.setdefault("sheet", tpl.config.get("sheet"))
    platforms = _platform_names(s)
    # лист: выбранный пользователем, иначе первый, где нашлась таблица размещений
    names = [x["name"] for x in sheets]
    chosen = next((x for x in sheets if x["name"] == cfg.get("sheet")), None)
    analysis = None
    if chosen:
        analysis = classify(chosen, platforms, cfg)
    else:
        for sh in sheets:
            a = classify(sh, platforms, cfg)
            if "error" not in a:
                analysis = a
                break
        analysis = analysis or classify(sheets[0], platforms, cfg)
    analysis["sheets"] = names
    if "error" in analysis:
        return analysis
    # правки шапки из мастера
    for k, v in (cfg.get("header") or {}).items():
        analysis["header"][k] = v
    if cfg.get("months"):
        analysis["months"].update(cfg["months"])
    overrides = cfg.get("rows") or {}
    for r in analysis["rows"]:
        if r["kind"] == "data":
            ov = overrides.get(str(r["row"])) or {}
            r["include"] = ov.get("include", True)
            r["section_override"] = ov.get("section")
    cs = sv.active_coef_set(s)
    calc = calc_engine.calc_plan(_to_plan(analysis, overrides), sv.coefs_of(s, cs))
    analysis["preview"] = {
        "coef_set": cs.title if cs else None,
        "budget": calc["budget"],
        "totals": _totals_compare(analysis.get("file_total"), calc, analysis),
        "row_diffs": _row_diffs(analysis, calc),
        "issues": calc["issues"],
        "rows_included": len(_included_rows(analysis)),
    }
    analysis["field_names"] = FIELD_NAMES
    return _jsonable(analysis)


def _jsonable(x):
    if isinstance(x, dict):
        return {k: _jsonable(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_jsonable(v) for v in x]
    if isinstance(x, (date, datetime)):
        return x.isoformat()[:10]
    return x


def _date(v):
    if not v:
        return None
    return v if isinstance(v, date) else date.fromisoformat(str(v)[:10])


def commit(s: Session, job: m.ImportJob, opts: dict) -> dict:
    """Сохраняет разобранный МП как черновик версии и формирует отчёт."""
    analysis = analyze(s, job)
    if "error" in analysis:
        raise HTTPException(422, analysis["error"])
    overrides = (job.config or {}).get("rows") or {}
    rows = _included_rows(analysis)
    if not rows:
        raise HTTPException(422, "Нет строк для импорта")
    h = analysis["header"]
    created_dicts: list[str] = []

    def did(kind, name, parent=None):
        if not name:
            return None
        exists = s.scalars(select(m.DictItem).where(m.DictItem.kind == kind, m.DictItem.name == name)).first()
        if exists:
            return exists.id
        created_dicts.append(f"{kind}: {name}")
        return sv.dict_id(s, kind, name, parent)

    # проект: новый или существующий
    if opts.get("project_id"):
        project = s.get(m.Project, opts["project_id"])
        if project is None:
            raise HTTPException(404, "Проект не найден")
    else:
        project = m.Project(
            name=opts.get("project_name") or h.get("name") or Path(job.filename).stem,
            customer=h.get("customer"), description=h.get("description"), loms=h.get("loms"),
            target_audience=h.get("target_audience"), subsidy_source_id=did("subsidy_source", h.get("subsidy_source")),
            project_start=_date(h.get("project_start")), project_end=_date(h.get("project_end")))
        s.add(project)
    mo = analysis.get("months") or {}
    v = m.PlanVersion(
        label=opts.get("version_label") or "Импорт", status="draft",
        grid_start=_date(mo.get("grid_start")) or date.today().replace(day=1),
        promo_start=_date(mo.get("promo_start")), promo_end=_date(mo.get("promo_end")),
        budget_project=h.get("budget_project") or 0, cash_shift=3,
        month_shares=mo.get("shares") or [0.0] * 12,
        comment=f"Импорт из файла «{job.filename}», лист «{analysis['sheet']}», {datetime.now():%d.%m.%Y %H:%M}")
    project.versions.append(v)
    s.flush()

    meta = {b["key"]: b for b in analysis["blocks"]}
    blocks: dict[str, m.PlanBlock] = {}
    row_objs: dict[int, m.PlanRow] = {}
    for r in rows:
        sec = _section_of(r, overrides)
        key = r["block"] if sec == r["section"] else f"{r['block']}:{sec}"
        if key not in blocks:
            b = meta[r["block"]]
            blk = m.PlanBlock(section=sec, title=b["title"], sort=len(blocks),
                              audience_id=did("audience", b["audience"]),
                              content_type_id=did("content_type", b["content_type"]))
            v.blocks.append(blk)
            blocks[key] = blk
        val = r["values"]
        ch_id = did("channel", r["channel"])
        row = m.PlanRow(
            scheme=r["scheme"], sort=len(blocks[key].rows), channel_id=ch_id,
            platform_id=did("platform", r["platform"], ch_id), format_id=did("format", r["format"]),
            content_type_id=did("content_type", r["content_type"]), comment=r.get("comment"),
            to_organic=r.get("to_organic", True),
            manual_fields=[f for f in ("subsidized", "active", "views50") if r["scheme"] == "MANUAL" and val.get(f) is not None],
            **{k: val.get(k) for k in ("units", "budget", "cpm", "reach", "cr_view", "cpv", "views", "depth",
                                       "media_index", "org_pct", "org_per_unit", "subsidized", "active", "views50")})
        blocks[key].rows.append(row)
        row_objs[r["row"]] = row
    s.flush()

    # сверка и фиксация значений файла
    calc = sv.calculate(s, v)
    by_db = {x["id"]: x for b in calc["blocks"] for x in b["rows"]}
    fixed = []
    fix = opts.get("fix_file_values", True)
    for r in rows:
        obj = row_objs[r["row"]]
        pr = by_db[obj.id]
        for f in COMPARE_FIELDS:
            fv = r["file"].get(f)
            if _differs(fv, pr.get(f)):
                fixed.append({"row": r["row"], "field": f, "field_name": FIELD_NAMES[f], "file": fv,
                              "program": pr.get(f), "fixed": fix})
                if fix:
                    setattr(obj, f, fv)
                    obj.manual_fields = sorted(set(obj.manual_fields or []) | {f})
    s.flush()
    calc = sv.calculate(s, v)

    skipped = [{"row": r["row"], "label": r.get("label"), "reason": r["reason"]}
               for r in analysis["rows"] if r["kind"] in ("empty", "total", "title")]
    excluded = [{"row": r["row"], "label": r.get("label") or r.get("channel"), "reason": "исключена вручную в мастере"}
                for r in analysis["rows"] if r["kind"] == "data" and not r.get("include", True)]
    report = {
        "file": job.filename, "sheet": analysis["sheet"], "date": datetime.now().isoformat(timespec="minutes"),
        "project": project.name, "project_id": project.id, "version_id": v.id, "version_label": v.label,
        "loaded": [{"row": r["row"], "section": SECTION_NAMES[_section_of(r, overrides)],
                    "text": " / ".join(x for x in (r.get("audience"), r.get("channel"), r.get("platform") or r.get("format")) if x),
                    "scheme": r["scheme"]} for r in rows],
        "skipped": excluded + skipped,
        "header_found": {k: (str(vv) if vv is not None else None) for k, vv in h.items()},
        "months_found": bool(mo.get("labels")),
        "fixed_values": fixed, "fix_file_values": fix,
        "created_dicts": created_dicts,
        "totals": _totals_compare(analysis.get("file_total"), calc, analysis),
        "issues": calc["issues"],
    }
    if opts.get("save_template_name"):
        tpl = m.ImportTemplate(name=opts["save_template_name"], config={
            "sheet": analysis["sheet"],
            "header_map": {c["header"]: c["field"] or "" for c in analysis["columns"]},
        })
        s.add(tpl)
        s.flush()
        report["template_saved"] = tpl.name
    job.status = "done"
    job.version_id = v.id
    job.report = _jsonable(report)
    s.commit()
    return job.report
