"""Общие помощники API."""
from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import models as m


def to_dict(obj, exclude: tuple = ()) -> dict:
    """Строка таблицы → словарь (только колонки)."""
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns if c.name not in exclude}


def get_or_404(s: Session, model, obj_id, what: str = "Объект"):
    obj = s.get(model, obj_id)
    if obj is None:
        raise HTTPException(404, f"{what} не найден")
    return obj


def apply(obj, data) -> None:
    """Применяет переданные поля Patch-схемы к объекту."""
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)


def version_of_block(s: Session, block_id: int) -> tuple[m.PlanBlock, m.PlanVersion]:
    b = get_or_404(s, m.PlanBlock, block_id, "Блок")
    return b, b.version


def version_of_row(s: Session, row_id: int) -> tuple[m.PlanRow, m.PlanVersion]:
    r = get_or_404(s, m.PlanRow, row_id, "Строка")
    return r, r.block.version
