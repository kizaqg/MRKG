"""Печатная форма (HTML), PDF и Excel для версии МП.

Один HTML-шаблон используется и для печати из браузера, и для PDF (xhtml2pdf).
"""
from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from calc.model import SECTION_ORDER, SECTIONS

HERE = Path(__file__).resolve().parent
FONTS = HERE / "fonts"
env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(["html"]))

MONTH_ROWS = [
    ("share", "% месяца"), ("expense", "Расход (маркетинг), ₽"), ("expense_outdoor", "Расход (наружка), ₽"),
    ("reach", "Медиаохват"), ("views", "Просмотры"), ("subsidized", "Субсидийные"),
    ("active", "Активные"), ("views50", "Просмотры 50%+"), ("media_index", "МИ"),
]


# --- Форматирование чисел (по-русски: пробел между разрядами, запятая) ------------------

def _fmt(v, digits: int) -> str:
    if v is None or v == "":
        return ""
    s = f"{v:,.{digits}f}".replace(",", " ").replace(".", ",")
    return s


def num(v):
    if v is None:
        return ""
    return _fmt(v, 0) if abs(v - round(v)) < 0.05 or abs(v) >= 1000 else _fmt(v, 1)


def dec(v):
    return "" if v is None else _fmt(v, 2)


def money(v):
    return "" if v is None else _fmt(v, 0) + " ₽"


def pct(v):
    return "" if v is None else _fmt(v * 100, 2).rstrip("0").rstrip(",") + "%"


def period(a, b):
    if not a and not b:
        return "—"
    f = lambda d: d.strftime("%d.%m.%Y") if d else "…"  # noqa: E731
    return f(a) if a == b or not b else f"{f(a)} — {f(b)}"


def _sections(calc: dict) -> list[dict]:
    out = []
    for code in SECTION_ORDER:
        blocks = [b for b in calc["blocks"] if b["section"] == code]
        if blocks:
            out.append({"code": code, "name": SECTIONS[code], "blocks": blocks,
                        "total": calc["sections"][code]["total"]})
    return out


def _kpis(calc: dict, kpi_defs: list) -> list[dict]:
    rows = []
    for k in kpi_defs:
        v = calc["kpi"].get(k["code"])
        if v is None:
            if k["is_computed"]:
                continue
            v = {"year": None, "quarters": [None] * 4}
        rows.append({"code": k["code"], "name": k["name"], "year": v["year"], "quarters": v["quarters"]})
    return rows


def _kpi_num(code, v):
    if v is None:
        return ""
    return pct(v) if code.startswith("depth") else (dec(v) if code == "media_index" else num(v))


def context(data: dict, paper="A4", orientation="landscape", months=True, kpi=True,
            toolbar=False, pdf=False) -> dict:
    calc = data["calc"]
    cash_total = sum(x["value"] for x in calc["cash"])
    has_mi = any(r.get("media_index") for b in calc["blocks"] for r in b["rows"])
    return {
        "project": data["project"], "version": data["version"], "status_name": data["status_name"],
        "subsidy": data.get("subsidy"), "coef_set": calc.get("coef_set"), "c": calc,
        "sections": _sections(calc), "kpis": _kpis(calc, data["kpi_defs"]), "has_mi": has_mi,
        "month_rows": MONTH_ROWS,
        "sum_key": lambda k: sum((mo.get(k) or 0) for mo in calc["months"]),
        "cash_total": cash_total, "cash_tail": [x for x in calc["cash"][12:] if x["value"]],
        "paper": paper.lower(), "orientation": orientation,
        "font_size": 7 if (paper.upper() == "A4" and orientation == "portrait") else 8,
        "opt_months": months, "opt_kpi": kpi, "toolbar": toolbar, "pdf": pdf,
        "font_regular": str(FONTS / "DejaVuSansCondensed.ttf"),
        "font_bold": str(FONTS / "DejaVuSansCondensed-Bold.ttf"),
        "printed": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "num": num, "dec": dec, "money": money, "pct": pct, "period": period, "kpi_num": _kpi_num,
    }


def render_html(data: dict, **opts) -> str:
    return env.get_template("print.html").render(**context(data, toolbar=True, **opts))


def render_pdf(data: dict, **opts) -> bytes:
    from xhtml2pdf import pisa  # импорт здесь: библиотека тяжёлая, нужна только для PDF

    html = env.get_template("print.html").render(**context(data, toolbar=False, pdf=True, **opts))
    buf = io.BytesIO()
    result = pisa.CreatePDF(html, dest=buf, encoding="utf-8")
    if result.err:
        raise RuntimeError("Не удалось сформировать PDF")
    return buf.getvalue()


# --- Excel ------------------------------------------------------------------------

THIN = Side(style="thin", color="999999")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
FILL_HEAD = PatternFill("solid", fgColor="E8EDF3")
FILL_SECTION = PatternFill("solid", fgColor="D5DFEB")
FILL_BLOCK = PatternFill("solid", fgColor="F1F4F8")
FILL_TOTAL = PatternFill("solid", fgColor="F7F7F7")
INT_FMT = "#,##0"
DEC_FMT = "#,##0.00"
PCT_FMT = "0.00%"

ROW_COLS = [("units", "Ед.", INT_FMT), ("budget", "Бюджет, ₽", INT_FMT), ("cpm", "CPM", DEC_FMT),
            ("reach", "Медиаохват", INT_FMT), ("cr_view", "CR", PCT_FMT), ("cpv", "CPV", DEC_FMT),
            ("views", "Просмотры", INT_FMT), ("subsidized", "Субсидийные", INT_FMT),
            ("active", "Активные", INT_FMT), ("views50", "Просмотры 50%+", INT_FMT),
            ("depth", "Глубина", PCT_FMT), ("media_index", "МИ", DEC_FMT)]


def _write_row(ws, r, values, fill=None, bold=False, fmts=None):
    for ci, v in enumerate(values, 1):
        cell = ws.cell(r, ci, v)
        cell.border = BORDER
        if fill:
            cell.fill = fill
        if bold:
            cell.font = Font(bold=True)
        if fmts and ci - 1 < len(fmts) and fmts[ci - 1]:
            cell.number_format = fmts[ci - 1]


def render_xlsx(data: dict, paper="A3", orientation="landscape") -> bytes:
    calc, p, v = data["calc"], data["project"], data["version"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Медиаплан"
    ws["A1"] = f"Медиаплан «{p['name']}» — версия «{v['label']}» ({data['status_name']})"
    ws["A1"].font = Font(bold=True, size=14)
    meta = [("Заказчик", p.get("customer")), ("Период проекта", period(p.get("project_start"), p.get("project_end"))),
            ("Продвижение", period(v.get("promo_start"), v.get("promo_end"))), ("Субсидия", data.get("subsidy")),
            ("ЦА", (p.get("target_audience") or "").replace("\n", "; ")),
            ("Бюджет проекта", calc["budget"]["project"]), ("Бюджет маркетинг", calc["budget"]["marketing"]),
            ("Бюджет наружка", calc["budget"]["outdoor"]), ("Общий бюджет", calc["budget"]["total"]),
            ("Коэффициенты", (calc.get("coef_set") or {}).get("title"))]
    r = 2
    for k, val in meta:
        ws.cell(r, 1, k).font = Font(bold=True)
        c = ws.cell(r, 2, val)
        if isinstance(val, (int, float)):
            c.number_format = INT_FMT + ' "₽"'
        r += 1
    r += 1
    head = ["Канал / площадка", "Формат", "Тип контента"] + [h for _, h, _ in ROW_COLS]
    fmts = [None, None, None] + [f for _, _, f in ROW_COLS]
    _write_row(ws, r, head, FILL_HEAD, True)
    ws.freeze_panes = ws.cell(r + 1, 4)
    r += 1

    def total_line(label, t, fill):
        nonlocal r
        _write_row(ws, r, [label, "", ""] + [t.get(f) if f != "cr_view" else None for f, _, _ in ROW_COLS],
                   fill, True, fmts)
        r += 1

    for sec in _sections(calc):
        _write_row(ws, r, [sec["name"]] + [""] * (len(head) - 1), FILL_SECTION, True)
        r += 1
        for b in sec["blocks"]:
            _write_row(ws, r, [b["title"]] + [""] * (len(head) - 1), FILL_BLOCK, True)
            r += 1
            for row in b["rows"]:
                name = (row.get("title") or row.get("channel") or "") + (f" / {row['platform']}" if row.get("platform") else "")
                if row.get("is_conditional"):
                    name += " (условно)"
                _write_row(ws, r, [name, row.get("format"), row.get("content_type")] +
                           [row.get(f) for f, _, _ in ROW_COLS], None, False, fmts)
                r += 1
            total_line(f"Итого: {b['title']}", b["total"], FILL_TOTAL)
        total_line(f"ИТОГО {sec['name']}", sec["total"], FILL_TOTAL)
    for label, key in (("ИТОГО Digital", "digital"), ("ИТОГО Другие каналы", "other"),
                       ("ОБЩИЙ ИТОГ", "all"), ("в т.ч. вертикальные видео (Digital)", "vertical_digital")):
        total_line(label, calc["totals"][key], FILL_SECTION)
    widths = [34, 22, 14] + [13] * len(ROW_COLS)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # Лист «По месяцам»
    wm = wb.create_sheet("По месяцам и касса")
    _write_row(wm, 1, ["Показатель"] + [mo["label"] for mo in calc["months"]] + ["Итого"], FILL_HEAD, True)
    wm.cell(2, 1, "Квартал")
    for i, mo in enumerate(calc["months"], 2):
        wm.cell(2, i, mo["quarter"])
    rr = 3
    for key, label in MONTH_ROWS:
        vals = [mo.get(key) for mo in calc["months"]]
        if key == "share":
            vals = [x / 100 for x in vals]
        _write_row(wm, rr, [label] + vals + [sum(x or 0 for x in vals)], None, False,
                   [None] + [PCT_FMT if key == "share" else INT_FMT] * 13)
        rr += 1
    cash = [mo["cash"] for mo in calc["months"]]
    _write_row(wm, rr, [f"Касса (сдвиг +{v['cash_shift']})"] + cash + [sum(x["value"] for x in calc["cash"])],
               FILL_TOTAL, True, [None] + [INT_FMT] * 13)
    rr += 2
    tail = [x for x in calc["cash"][12:] if x["value"]]
    if tail:
        wm.cell(rr, 1, "Касса за пределами сетки:").font = Font(bold=True)
        for x in tail:
            rr += 1
            wm.cell(rr, 1, x["label"])
            wm.cell(rr, 2, x["value"]).number_format = INT_FMT
    wm.column_dimensions["A"].width = 26
    for i in range(2, 15):
        wm.column_dimensions[get_column_letter(i)].width = 14

    # Лист «Карточка ПК»
    wk = wb.create_sheet("Карточка ПК")
    _write_row(wk, 1, ["Проектный КПЭ", "План года"] + calc["quarters"], FILL_HEAD, True)
    for i, k in enumerate(_kpis(calc, data["kpi_defs"]), 2):
        f = PCT_FMT if k["code"].startswith("depth") else (DEC_FMT if k["code"] == "media_index" else INT_FMT)
        _write_row(wk, i, [k["name"], k["year"]] + list(k["quarters"]), None, False, [None] + [f] * 5)
    wk.column_dimensions["A"].width = 52
    for col in "BCDEF":
        wk.column_dimensions[col].width = 16

    for sheet in wb.worksheets:
        sheet.page_setup.orientation = orientation
        sheet.page_setup.paperSize = sheet.PAPERSIZE_A3 if paper.upper() == "A3" else sheet.PAPERSIZE_A4
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        for row in sheet.iter_rows():
            for c in row:
                if c.column == 1:
                    c.alignment = Alignment(wrap_text=True, vertical="top")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
