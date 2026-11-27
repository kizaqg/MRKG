"""Мастер импорта МП из файлов и шаблоны сопоставления колонок."""
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..db import get_session
from ..imports import service as isv
from ..imports.readers import READERS
from .common import get_or_404, to_dict

router = APIRouter(prefix="/api", tags=["Импорт"])
MAX_SIZE = 30 * 1024 * 1024


class ConfigIn(BaseModel):
    sheet: str | None = None
    template_id: int | None = None
    column_fields: dict[str, str] | None = None     # номер колонки → поле ("" — не загружать)
    header: dict | None = None                       # правки шапки
    months: dict | None = None                       # grid_start, shares
    rows: dict[str, dict] | None = None              # номер строки → {include, section}


class CommitIn(BaseModel):
    project_id: int | None = None
    project_name: str | None = None
    version_label: str | None = None
    fix_file_values: bool = True
    save_template_name: str | None = None


def _job(j: m.ImportJob) -> dict:
    d = to_dict(j, exclude=("stored_path",))
    return d


@router.get("/import-formats")
def formats():
    return sorted(READERS)


@router.post("/imports")
async def upload(file: UploadFile = File(...), template_id: int | None = Form(None), s: Session = Depends(get_session)):
    data = await file.read()
    if len(data) > MAX_SIZE:
        raise HTTPException(413, "Файл больше 30 МБ")
    path = isv.store_upload(file.filename or "file", data)
    job = m.ImportJob(filename=file.filename or path.name, stored_path=str(path), template_id=template_id, config={})
    s.add(job)
    s.commit()
    return {"job": _job(job), "analysis": isv.analyze(s, job)}


@router.get("/imports")
def list_jobs(s: Session = Depends(get_session)):
    return [_job(j) for j in s.scalars(select(m.ImportJob).order_by(m.ImportJob.id.desc()))]


@router.get("/imports/{jid}")
def get_job(jid: int, s: Session = Depends(get_session)):
    j = get_or_404(s, m.ImportJob, jid, "Импорт")
    return {"job": _job(j), "analysis": isv.analyze(s, j) if j.status == "draft" else None}


@router.patch("/imports/{jid}")
def set_config(jid: int, data: ConfigIn, s: Session = Depends(get_session)):
    j = get_or_404(s, m.ImportJob, jid, "Импорт")
    if j.status != "draft":
        raise HTTPException(409, "Импорт уже сохранён")
    cfg = dict(j.config or {})
    upd = data.model_dump(exclude_unset=True)
    if "template_id" in upd:
        j.template_id = upd.pop("template_id")
        cfg.pop("column_fields", None)
    for k in ("column_fields", "rows", "header", "months"):
        if k in upd and upd[k] is not None:
            merged = dict(cfg.get(k) or {})
            merged.update(upd.pop(k))
            cfg[k] = merged
    if "sheet" in upd:
        cfg["sheet"] = upd["sheet"]
        cfg.pop("column_fields", None)
        cfg.pop("rows", None)
    j.config = cfg
    s.commit()
    return {"job": _job(j), "analysis": isv.analyze(s, j)}


@router.post("/imports/{jid}/commit")
def commit(jid: int, data: CommitIn, s: Session = Depends(get_session)):
    j = get_or_404(s, m.ImportJob, jid, "Импорт")
    if j.status != "draft":
        raise HTTPException(409, "Импорт уже сохранён")
    return isv.commit(s, j, data.model_dump())


@router.delete("/imports/{jid}")
def delete_job(jid: int, s: Session = Depends(get_session)):
    s.delete(get_or_404(s, m.ImportJob, jid, "Импорт"))
    s.commit()
    return {"ok": True}


@router.get("/import-templates")
def list_templates(s: Session = Depends(get_session)):
    return [to_dict(t) for t in s.scalars(select(m.ImportTemplate).order_by(m.ImportTemplate.name))]


class TemplateIn(BaseModel):
    name: str | None = None
    config: dict | None = None


@router.patch("/import-templates/{tid}")
def edit_template(tid: int, data: TemplateIn, s: Session = Depends(get_session)):
    t = get_or_404(s, m.ImportTemplate, tid, "Шаблон")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(t, k, v)
    s.commit()
    return to_dict(t)


@router.delete("/import-templates/{tid}")
def delete_template(tid: int, s: Session = Depends(get_session)):
    s.delete(get_or_404(s, m.ImportTemplate, tid, "Шаблон"))
    s.commit()
    return {"ok": True}
