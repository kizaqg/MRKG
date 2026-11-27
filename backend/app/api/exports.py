"""Печатная форма, PDF и Excel."""
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .. import services as sv
from ..db import get_session
from ..exports import render
from .common import get_or_404, to_dict

router = APIRouter(prefix="/api/versions/{vid}", tags=["Экспорт"])


def _data(s: Session, vid: int) -> dict:
    v = get_or_404(s, m.PlanVersion, vid, "Версия МП")
    names = sv.dict_names(s)
    return {
        "project": to_dict(v.project), "version": to_dict(v, exclude=("snapshot",)),
        "status_name": sv.STATUS_NAMES[v.status], "subsidy": names.get(v.project.subsidy_source_id),
        "calc": sv.calculate(s, v),
        "kpi_defs": [to_dict(k) for k in s.scalars(select(m.KpiDef).order_by(m.KpiDef.sort))],
    }


def _filename(data: dict, ext: str) -> str:
    name = f"МП {data['project']['name']} — {data['version']['label']}.{ext}"
    return f"attachment; filename*=UTF-8''{quote(name)}"


Paper = Query("A4", pattern="^(A4|A3|a4|a3)$")
Orient = Query("landscape", pattern="^(landscape|portrait)$")


@router.get("/print", response_class=HTMLResponse)
def print_form(vid: int, paper: str = Paper, orientation: str = Orient, months: int = 1, kpi: int = 1,
               s: Session = Depends(get_session)):
    return render.render_html(_data(s, vid), paper=paper, orientation=orientation,
                              months=bool(months), kpi=bool(kpi))


@router.get("/pdf")
def pdf(vid: int, paper: str = Paper, orientation: str = Orient, months: int = 1, kpi: int = 1,
        s: Session = Depends(get_session)):
    data = _data(s, vid)
    body = render.render_pdf(data, paper=paper, orientation=orientation, months=bool(months), kpi=bool(kpi))
    return Response(body, media_type="application/pdf", headers={"Content-Disposition": _filename(data, "pdf")})


@router.get("/xlsx")
def xlsx(vid: int, paper: str = Query("A3", pattern="^(A4|A3|a4|a3)$"), orientation: str = Orient,
         s: Session = Depends(get_session)):
    data = _data(s, vid)
    body = render.render_xlsx(data, paper=paper, orientation=orientation)
    return Response(body, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": _filename(data, "xlsx")})
