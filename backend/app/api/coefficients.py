"""Реестр коэффициентов: наборы («Апдейт от …») и их строки.

Набор, который зафиксирован хотя бы за одним утверждённым МП, менять нельзя —
для новой методики создаётся новый набор (копия с правками).
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..db import get_session
from ..schemas import CoefficientIn, CoefSetIn
from ..services import active_coef_set
from .common import apply, get_or_404, to_dict

router = APIRouter(prefix="/api", tags=["Коэффициенты"])


def _locked(s: Session, set_id: int) -> list[str]:
    q = select(m.PlanVersion).where(m.PlanVersion.coef_set_id == set_id)
    return [f"{v.project.name} — {v.label}" for v in s.scalars(q)]


def _set(s: Session, cs: m.CoefSet, active_id: int | None) -> dict:
    d = to_dict(cs)
    d["locked_by"] = _locked(s, cs.id)
    d["is_active"] = cs.id == active_id
    d["count"] = len(cs.coefficients)
    return d


def _ensure_unlocked(s: Session, set_id: int):
    used = _locked(s, set_id)
    if used:
        raise HTTPException(409, "Набор используется утверждёнными МП (" + "; ".join(used[:3]) +
                            "). Создайте новый набор на его основе.")


@router.get("/coef-sets")
def list_sets(s: Session = Depends(get_session)):
    act = active_coef_set(s)
    sets = s.scalars(select(m.CoefSet).order_by(m.CoefSet.valid_from.desc(), m.CoefSet.id.desc())).all()
    return [_set(s, x, act.id if act else None) for x in sets]


@router.post("/coef-sets")
def create_set(data: CoefSetIn, s: Session = Depends(get_session)):
    cs = m.CoefSet(title=data.title or "Новый набор", valid_from=data.valid_from or date.today(),
                   comment=data.comment)
    s.add(cs)
    if data.copy_from_id:
        src = get_or_404(s, m.CoefSet, data.copy_from_id, "Набор коэффициентов")
        for c in src.coefficients:
            cs.coefficients.append(m.Coefficient(**to_dict(c, exclude=("id", "coef_set_id"))))
    s.commit()
    act = active_coef_set(s)
    return _set(s, cs, act.id if act else None)


@router.patch("/coef-sets/{set_id}")
def edit_set(set_id: int, data: CoefSetIn, s: Session = Depends(get_session)):
    cs = get_or_404(s, m.CoefSet, set_id, "Набор коэффициентов")
    if data.valid_from is not None:
        _ensure_unlocked(s, set_id)
    apply(cs, data.model_copy(update={"copy_from_id": None}) if data.copy_from_id else data)
    s.commit()
    act = active_coef_set(s)
    return _set(s, cs, act.id if act else None)


@router.delete("/coef-sets/{set_id}")
def delete_set(set_id: int, s: Session = Depends(get_session)):
    _ensure_unlocked(s, set_id)
    s.delete(get_or_404(s, m.CoefSet, set_id, "Набор коэффициентов"))
    s.commit()
    return {"ok": True}


@router.get("/coef-sets/{set_id}/coefficients")
def list_coefs(set_id: int, s: Session = Depends(get_session)):
    cs = get_or_404(s, m.CoefSet, set_id, "Набор коэффициентов")
    return [to_dict(c) for c in cs.coefficients]


@router.post("/coef-sets/{set_id}/coefficients")
def add_coef(set_id: int, data: CoefficientIn, s: Session = Depends(get_session)):
    _ensure_unlocked(s, set_id)
    get_or_404(s, m.CoefSet, set_id, "Набор коэффициентов")
    c = m.Coefficient(coef_set_id=set_id, metric=data.metric or "active", base=data.base or "reach",
                      value=data.value or 0)
    apply(c, data)
    s.add(c)
    s.commit()
    return to_dict(c)


@router.patch("/coefficients/{cid}")
def edit_coef(cid: int, data: CoefficientIn, s: Session = Depends(get_session)):
    c = get_or_404(s, m.Coefficient, cid, "Коэффициент")
    _ensure_unlocked(s, c.coef_set_id)
    apply(c, data)
    s.commit()
    return to_dict(c)


@router.delete("/coefficients/{cid}")
def del_coef(cid: int, s: Session = Depends(get_session)):
    c = get_or_404(s, m.Coefficient, cid, "Коэффициент")
    _ensure_unlocked(s, c.coef_set_id)
    s.delete(c)
    s.commit()
    return {"ok": True}
