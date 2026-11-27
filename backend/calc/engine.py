"""Расчётное ядро МП: строки → итоги → месяцы → касса → КПЭ.

Правила (согласованы на Этапе 2):
- Строка считается по своей схеме, коэффициенты берутся из реестра
  (самый точный подходящий по ключу: трафик, канал, формат, тип контента, площадка).
- Любое расчётное поле можно перезаписать вручную (row.manual).
- Итог = сумма всех строк; CPM = бюджет / МО × 1000; CPV = бюджет / просмотры;
  глубина — средневзвешенная по активным.
- Платный и Органика делятся по месяцам раскладкой %, остальные разделы —
  целиком в месяц исполнения (наружка — в месяц даты старта).
- Касса = расход месяца со сдвигом (по умолчанию +3).
"""
from __future__ import annotations

from datetime import date

from .model import (
    CPM, CPV, DIGITAL_SECTIONS, MANUAL, ORG_PCT, ORG_UNIT, OTHER_SECTIONS, OUTDOOR,
    PAID, PR_SCHEME, SCHEME_INPUTS, SECTION_ORDER, SECTIONS, SPLIT_BY_SHARES, VIEWS,
    Block, Coef, Plan, Row,
)

SUM_FIELDS = ["units", "budget", "reach", "views", "subsidized", "active", "views50", "media_index"]
MONTH_FIELDS = ["budget", "reach", "views", "subsidized", "active", "views50", "media_index"]
MONTH_NAMES = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
               "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
VERTICAL = "Вертикальные видео"

# Расчётные КПЭ Карточки ПК: код → (поле метрики, только вертикальные)
COMPUTED_KPI = {
    "reach": ("reach", False),
    "active": ("active", False),
    "active_vertical": ("active", True),
    "subsidized": ("subsidized", False),
    "views50": ("views50", False),
    "views50_vertical": ("views50", True),
    "media_index": ("media_index", False),
}


# --- Вспомогательное ------------------------------------------------------------

def _div(a: float | None, b: float | None) -> float | None:
    if a is None or not b:
        return None
    return a / b


def _num(v: float | None) -> float:
    return v or 0.0


def month_date(grid_start: date, index: int) -> date:
    m = grid_start.month - 1 + index
    return date(grid_start.year + m // 12, m % 12 + 1, 1)


def month_label(grid_start: date, index: int) -> str:
    d = month_date(grid_start, index)
    return f"{MONTH_NAMES[d.month - 1]} {d.year}"


def quarter_label(grid_start: date, q: int) -> str:
    d = month_date(grid_start, q * 3)
    return f"Q{(d.month - 1) // 3 + 1} {d.year}"


def month_index_of(grid_start: date, d: date | None) -> int | None:
    if d is None:
        return None
    return (d.year - grid_start.year) * 12 + d.month - grid_start.month


# --- Коэффициенты ---------------------------------------------------------------

KEY_FIELDS = ("traffic", "channel", "format", "content_type", "platform")


def find_coef(coefs: list[Coef], metric: str, ctx: dict) -> Coef | None:
    """Самый точный коэффициент для метрики: все заполненные поля ключа совпадают,
    при равной точности побеждает более поздний (больший id)."""
    best, best_score = None, -1
    for c in coefs:
        if c.metric != metric:
            continue
        score = 0
        ok = True
        for k in KEY_FIELDS:
            v = getattr(c, k)
            if v is None:
                continue
            if v != ctx.get(k):
                ok = False
                break
            score += 1
        if ok and (score > best_score or (score == best_score and c.id >= best.id)):
            best, best_score = c, score
    return best


# --- Строка ---------------------------------------------------------------------

def calc_row(row: Row, block: Block, coefs: list[Coef], paid_reach_by_format: dict) -> dict:
    """Считает одну строку. Возвращает все поля + список предупреждений."""
    ctx = {
        "traffic": block.section,
        "channel": row.channel,
        "format": row.format,
        "content_type": row.content_type or block.content_type,
        "platform": row.platform,
    }
    out = {f: getattr(row, f) for f in (
        "units", "budget", "cpm", "reach", "cr_view", "cpv", "views",
        "subsidized", "active", "views50", "depth", "media_index", "org_pct", "org_per_unit")}
    issues: list[str] = []
    inputs = set(SCHEME_INPUTS.get(row.scheme, []))

    # Расчётные поля, которые не вводятся в этой схеме и не правлены вручную,
    # обнуляем: их значение в БД могло остаться от другой схемы.
    if row.scheme != MANUAL:
        for f in ("budget", "cpm", "reach", "cr_view", "cpv", "views",
                  "subsidized", "active", "views50", "media_index"):
            if f not in inputs and f not in row.manual:
                out[f] = None

    def put(field: str, value: float | None):
        # ручная правка расчётного поля имеет приоритет
        if field in row.manual or field in inputs:
            return
        out[field] = value

    s = row.scheme
    if s == CPM:
        put("budget", _num(out["reach"]) * _num(out["cpm"]) / 1000 if out["reach"] is not None and out["cpm"] is not None else None)
        put("views", _num(out["reach"]) * _num(out["cr_view"]) if out["reach"] is not None and out["cr_view"] is not None else None)
        put("cpv", _div(out["budget"], out["views"]))
        for f, name in (("reach", "МО"), ("cpm", "CPM"), ("cr_view", "CR")):
            if out[f] is None:
                issues.append(f"Не заполнено: {name}")
    elif s == CPV:
        put("views", _div(out["budget"], out["cpv"]))
        put("cpm", _div(out["budget"], out["reach"]) * 1000 if _div(out["budget"], out["reach"]) is not None else None)
        for f, name in (("budget", "Бюджет"), ("cpv", "CPV")):
            if out[f] is None:
                issues.append(f"Не заполнено: {name}")
    elif s == ORG_PCT:
        # база: МО платных строк того же формата, отмеченных «В органику»
        base = paid_reach_by_format.get(row.format, 0.0)
        put("reach", base * _num(out["org_pct"]) / 100 if out["org_pct"] is not None else None)
        put("views", out["reach"])
        if out["org_pct"] is None:
            issues.append("Не заполнен норматив: % от платного МО")
        if not base:
            issues.append(f"Нет платных строк формата «{row.format or '—'}» в базе органики")
    elif s == ORG_UNIT:
        put("reach", _num(out["units"]) * _num(out["org_per_unit"]) if out["org_per_unit"] is not None else None)
        put("views", out["reach"])
        if out["org_per_unit"] is None:
            issues.append("Не заполнен норматив: МО на единицу")
    elif s == VIEWS:
        if out["views"] is None:
            issues.append("Не заполнено: Просмотры")
    elif s == PR_SCHEME:
        if row.pr_mode == "split" and row.splits:
            put_force = lambda f, v: out.__setitem__(f, v) if f not in row.manual else None  # noqa: E731
            put_force("reach", sum(_num(x.reach) for x in row.splits))
            put_force("media_index", sum(_num(x.media_index) for x in row.splits))
    elif s == MANUAL:
        if out["budget"] is None and out["reach"] is not None and out["cpm"] is not None:
            out["budget"] = out["reach"] * out["cpm"] / 1000

    # Метрики по коэффициентам (кроме PR и ручной схемы)
    if s not in (PR_SCHEME, MANUAL):
        for metric in ("active", "subsidized", "views50"):
            c = find_coef(coefs, metric, ctx)
            if c is None:
                continue
            base_val = out.get(c.base)
            put(metric, None if base_val is None else base_val * c.value)
        # МО от активных (ТВ: МО = Активные × 1,4)
        if s == VIEWS:
            c = find_coef(coefs, "reach", ctx)
            if c is not None and out.get(c.base) is not None:
                put("reach", out[c.base] * c.value)

    out["id"] = row.id
    out["issues"] = issues
    out["manual"] = sorted(row.manual)
    return out


# --- Итоги ----------------------------------------------------------------------

def total(rows: list[dict]) -> dict:
    t = {f: sum(_num(r.get(f)) for r in rows) for f in SUM_FIELDS}
    t["cpm"] = _div(t["budget"], t["reach"]) * 1000 if _div(t["budget"], t["reach"]) is not None else None
    t["cpv"] = _div(t["budget"], t["views"])
    weighted = sum(_num(r.get("active")) * _num(r.get("depth")) for r in rows)
    t["depth"] = _div(weighted, t["active"])
    t["rows"] = len(rows)
    return t


# --- Весь МП --------------------------------------------------------------------

def calc_plan(plan: Plan, coefs: list[Coef]) -> dict:
    shares = (list(plan.shares) + [0.0] * 12)[:12]
    promo_idx = month_index_of(plan.grid_start, plan.promo_start)
    if promo_idx is None or not 0 <= promo_idx < 12:
        promo_idx = 0
    issues: list[str] = []

    def included(r: Row) -> bool:
        return plan.include_conditional or not r.is_conditional

    # 1) Базы для органики: МО платных строк по формату (считаем платные первыми)
    calculated: dict[int, dict] = {}
    paid_reach: dict[str | None, float] = {}
    for b in plan.blocks:
        if b.section != PAID:
            continue
        for r in b.rows:
            res = calc_row(r, b, coefs, {})
            calculated[r.id] = res
            if included(r) and r.to_organic:
                paid_reach[r.format] = paid_reach.get(r.format, 0.0) + _num(res["reach"])
    for b in plan.blocks:
        for r in b.rows:
            if r.id not in calculated:
                calculated[r.id] = calc_row(r, b, coefs, paid_reach)

    # 2) Итоги блоков и разделов
    blocks_out = []
    by_section: dict[str, list[dict]] = {k: [] for k in SECTION_ORDER}
    digital_rows: list[dict] = []
    all_rows: list[dict] = []
    for b in plan.blocks:
        rows_out = []
        for r in b.rows:
            res = dict(calculated[r.id])
            res["included"] = included(r)
            res.update({"channel": r.channel, "platform": r.platform, "format": r.format,
                        "content_type": r.content_type or b.content_type, "scheme": r.scheme,
                        "is_conditional": r.is_conditional, "to_organic": r.to_organic, "exec_month": r.exec_month,
                        "title": r.title})
            rows_out.append(res)
            if res["included"]:
                by_section.setdefault(b.section, []).append(res)
                all_rows.append(res)
                if b.section in DIGITAL_SECTIONS:
                    digital_rows.append(res)
        blocks_out.append({
            "id": b.id, "section": b.section, "title": b.title, "audience": b.audience,
            "content_type": b.content_type, "rows": rows_out,
            "total": total([x for x in rows_out if x["included"]]),
        })

    sections_out = {k: {"name": SECTIONS[k], "total": total(v)} for k, v in by_section.items()}
    vertical_digital = [r for r in digital_rows if r.get("format") == VERTICAL]
    totals = {
        "digital": total(digital_rows),
        "other": total([r for r in all_rows if r not in digital_rows]),
        "all": total(all_rows),
        "vertical_digital": total(vertical_digital),
    }

    # 3) Бюджеты шапки
    budget_marketing = sum(_num(r.get("budget")) for s, rows in by_section.items() if s != OUTDOOR for r in rows)
    budget_outdoor = sum(_num(r.get("budget")) for r in by_section.get(OUTDOOR, []))
    budget_mo = budget_marketing + budget_outdoor
    budget_total = _num(plan.budget_project) + budget_mo

    # 4) Помесячно
    months = [{f: 0.0 for f in MONTH_FIELDS} | {"active_vertical": 0.0, "views50_vertical": 0.0,
               "expense": 0.0, "expense_outdoor": 0.0} for _ in range(12)]
    block_section = {r.id: b.section for b in plan.blocks for r in b.rows}
    for res in all_rows:
        sec = block_section[res["id"]]
        if sec in SPLIT_BY_SHARES:
            dist = [(i, shares[i] / 100) for i in range(12)]
        else:
            if sec == OUTDOOR:
                src_row = next(r for b in plan.blocks for r in b.rows if r.id == res["id"])
                m = month_index_of(plan.grid_start, src_row.start_date)
            else:
                m = res.get("exec_month")
            if m is None:
                m = promo_idx
            if not 0 <= m < 12:
                issues.append(f"Строка {res['id']}: месяц исполнения вне сетки")
                continue
            dist = [(m, 1.0)]
        vertical = res.get("format") == VERTICAL
        for i, k in dist:
            if not k:
                continue
            mo = months[i]
            for f in MONTH_FIELDS:
                mo[f] += _num(res.get(f)) * k
            if vertical:
                mo["active_vertical"] += _num(res.get("active")) * k
                mo["views50_vertical"] += _num(res.get("views50")) * k
            if sec == OUTDOOR:
                mo["expense_outdoor"] += _num(res.get("budget")) * k
            else:
                mo["expense"] += _num(res.get("budget")) * k

    # 5) Касса: расход месяца со сдвигом; хвост за пределами сетки — отдельным списком
    shift = max(0, int(plan.cash_shift or 0))
    cash = [0.0] * (12 + shift)
    for i in range(12):
        cash[i + shift] += months[i]["expense"]
    cash_months = [{"index": i, "label": month_label(plan.grid_start, i), "value": cash[i]}
                   for i in range(12 + shift)]

    months_out = [{"index": i, "label": month_label(plan.grid_start, i),
                   "quarter": quarter_label(plan.grid_start, i // 3),
                   "share": shares[i], **months[i], "cash": cash[i]} for i in range(12)]

    share_sum = sum(shares)
    if abs(share_sum - 100) > 1e-6:
        issues.append(f"Сумма % по месяцам = {share_sum:g}, должна быть 100")

    # 6) КПЭ по кварталам
    kpi = {}
    for code, (field_, vert) in COMPUTED_KPI.items():
        key = f"{field_}_vertical" if vert else field_
        q = [sum(months[m][key] for m in range(qi * 3, qi * 3 + 3)) for qi in range(4)]
        manual = plan.kpi_manual.get(code, {})
        q = [manual.get(i + 1, q[i]) for i in range(4)]
        kpi[code] = {"quarters": q, "year": manual.get(0, sum(q)), "computed": True}
    for code, vals in plan.kpi_manual.items():
        if code in kpi:
            continue
        q = [vals.get(i) for i in range(1, 5)]
        year = vals.get(0)
        if year is None and any(v is not None for v in q):
            year = sum(_num(v) for v in q)
        kpi[code] = {"quarters": q, "year": year, "computed": False}

    # 7) Стоимость контакта текущего МП (как в блоке «Бенчи»: от общего бюджета)
    a = totals["all"]
    unit_costs = {
        "per_reach": _div(budget_total, a["reach"]),
        "per_subsidized": _div(budget_total, a["subsidized"]),
        "per_active": _div(budget_total, a["active"]),
        "depth": a["depth"],
    }

    row_issues = [f"{b['title']}: {msg}" for b in blocks_out for r in b["rows"] for msg in r["issues"]]

    return {
        "budget": {"project": _num(plan.budget_project), "marketing": budget_marketing,
                   "outdoor": budget_outdoor, "marketing_outdoor": budget_mo, "total": budget_total},
        "blocks": blocks_out,
        "sections": sections_out,
        "totals": totals,
        "months": months_out,
        "cash": cash_months,
        "share_sum": share_sum,
        "quarters": [quarter_label(plan.grid_start, q) for q in range(4)],
        "kpi": kpi,
        "unit_costs": unit_costs,
        "issues": issues + row_issues,
    }


def compare(base: dict, other: dict) -> dict:
    """Разница двух расчётов одного МП (например, по разным наборам коэффициентов)."""
    def diff(a, b):
        out = {}
        for k, v in a.items():
            if isinstance(v, (int, float)) and isinstance(b.get(k), (int, float)):
                out[k] = {"base": v, "other": b[k], "delta": b[k] - v,
                          "pct": (b[k] - v) / v * 100 if v else None}
        return out
    return {
        "totals": {k: diff(base["totals"][k], other["totals"][k]) for k in base["totals"]},
        "kpi": {k: {"base": base["kpi"][k]["year"], "other": other["kpi"].get(k, {}).get("year")}
                for k in base["kpi"]},
        "unit_costs": diff(base["unit_costs"], other["unit_costs"]),
        "budget": diff(base["budget"], other["budget"]),
    }
