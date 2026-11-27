"""Модули-парсеры файлов. Каждый превращает файл в набор «листов» — таблиц значений.

Новый формат файла = новая функция-чтец в READERS. Остальной импорт работает с листами
и не зависит от формата.

Лист: {"name": str, "values": [[...]], "formulas": [[...]] | None}
values — рассчитанные значения ячеек (как видит пользователь), formulas — исходные формулы
(есть только у Excel; нужны, чтобы достать нормативы органики вида «*3%» или «E40*4000»).
"""
from __future__ import annotations

import csv
import io
import re
import zipfile
from pathlib import Path


class ReadError(Exception):
    pass


# --- Excel -----------------------------------------------------------------------

_VALID_BORDER = {"dashDot", "dashDotDot", "dashed", "dotted", "double", "hair", "medium", "mediumDashDot",
                 "mediumDashDotDot", "mediumDashed", "slantDashDot", "thick", "thin", "none"}


def _repair_xlsx(data: bytes) -> bytes:
    """Чинит недопустимые стили границ (в ваших файлах встречается style="solid"),
    из-за которых библиотека не открывает файл. Значения ячеек не меняются."""
    src = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            body = src.read(item.filename)
            if item.filename == "xl/styles.xml":
                text = body.decode("utf-8")
                text = re.sub(r'style="([A-Za-z]+)"',
                              lambda m: m.group(0) if m.group(1) in _VALID_BORDER else 'style="thin"', text)
                body = text.encode("utf-8")
            dst.writestr(item, body)
    return out.getvalue()


def _grid(ws) -> list[list]:
    return [list(r) for r in ws.iter_rows(values_only=True)]


def read_xlsx(data: bytes) -> list[dict]:
    import openpyxl

    def load(b: bytes, data_only: bool):
        return openpyxl.load_workbook(io.BytesIO(b), data_only=data_only, read_only=False)

    try:
        wv, wf = load(data, True), load(data, False)
    except Exception:
        try:
            fixed = _repair_xlsx(data)
            wv, wf = load(fixed, True), load(fixed, False)
        except Exception as e:  # noqa: BLE001
            raise ReadError(f"Не удалось прочитать Excel-файл: {e}") from e
    sheets = []
    for ws in wv.worksheets:
        if ws.sheet_state != "visible":
            continue
        sheets.append({"name": ws.title, "values": _grid(ws), "formulas": _grid(wf[ws.title])})
    return sheets


# --- CSV -------------------------------------------------------------------------

def read_csv(data: bytes) -> list[dict]:
    for enc in ("utf-8-sig", "cp1251"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ReadError("Не удалось определить кодировку CSV")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=";,\t")
    except csv.Error:
        dialect = csv.excel
        dialect.delimiter = ";"
    rows = [list(r) for r in csv.reader(io.StringIO(text), dialect)]
    return [{"name": "CSV", "values": rows, "formulas": None}]


# --- Word и PowerPoint: берём таблицы ------------------------------------------------------

def read_docx(data: bytes) -> list[dict]:
    import docx

    doc = docx.Document(io.BytesIO(data))
    sheets = []
    for i, t in enumerate(doc.tables, 1):
        rows = [[c.text.strip() for c in r.cells] for r in t.rows]
        sheets.append({"name": f"Таблица {i}", "values": rows, "formulas": None})
    if not sheets:
        raise ReadError("В документе Word нет таблиц")
    return sheets


def read_pptx(data: bytes) -> list[dict]:
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    sheets = []
    for si, slide in enumerate(prs.slides, 1):
        for shape in slide.shapes:
            if getattr(shape, "has_table", False) and shape.has_table:
                rows = [[c.text.strip() for c in r.cells] for r in shape.table.rows]
                sheets.append({"name": f"Слайд {si}, таблица {len(sheets) + 1}", "values": rows, "formulas": None})
    if not sheets:
        raise ReadError("В презентации нет таблиц")
    return sheets


READERS = {
    ".xlsx": read_xlsx,
    ".xlsm": read_xlsx,
    ".csv": read_csv,
    ".docx": read_docx,
    ".pptx": read_pptx,
}


def read_file(filename: str, data: bytes) -> list[dict]:
    ext = Path(filename).suffix.lower()
    reader = READERS.get(ext)
    if reader is None:
        raise ReadError(f"Формат {ext or '(без расширения)'} не поддерживается. Поддерживаются: "
                        + ", ".join(sorted(READERS)) + ". PDF — сохраните таблицу в Excel.")
    return reader(data)
