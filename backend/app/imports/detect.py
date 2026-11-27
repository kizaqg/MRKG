"""Автоопределение структуры МП в таблице: заголовки колонок, шапка, месяцы, строки, разделы, блоки.

Работает с «листом» из readers.py и не зависит от БД. Правила сопоставления колонок
задаются словарём синонимов и шаблоном (template), поэтому новый вид МП подключается
новым шаблоном, без правки этого кода.
"""
from __future__ import annotations

import re
from datetime import date, datetime

from openpyxl.utils import get_column_letter

# Поле модели → варианты заголовка колонки (в нижнем регистре, без «:»)
FIELD_SYNONYMS: dict[str, list[str]] = {
    "audience": ["аудитория", "ца", "целевая аудитория", "сегмент"],
    "channel": ["канал продвижения", "канал", "канал размещения"],
    "platform": ["площадка", "телеканал"],
    "format": ["формат", "формат размещения"],
    "content_type": ["тип контента"],
    "budget": ["бюджет", "бюджет, руб", "бюджет, ₽", "стоимость", "стоимость, руб"],
    "units": ["единиц контента", "ед. контента", "кол-во единиц", "количество единиц"],
    "cpm": ["cpm"],
    "reach": ["медиаохват", "мо", "охват", "показы"],
    "cr_view": ["cr% imp - mo", "cr показ → просмотр", "cr", "конверсия в просмотр"],
    "cpv": ["cpv"],
    "views": ["просмотры", "количество просмотров"],
    "subsidized": ["субсидийные", "субсидийная аудитория", "субсидия"],
    "active": ["активные", "активная аудитория", "активные зрители"],
    "views50": ["количество просмотров 50%+", "просмотры 50%+", "досмотры 50%+"],
    "depth": ["глубина просмотра", "глубина"],
    "media_index": ["ми", "медиаиндекс", "медиа индекс"],
    "comment": ["комментарий", "примечание"],
}
FIELD_NAMES = {
    "audience": "Аудитория", "channel": "Канал", "platform": "Площадка", "format": "Формат",
    "content_type": "Тип контента", "budget": "Бюджет", "units": "Единиц контента", "cpm": "CPM",
    "reach": "Медиаохват", "cr_view": "CR показ→просмотр", "cpv": "CPV", "views": "Просмотры",
    "subsidized": "Субсидийные", "active": "Активные", "views50": "Просмотры 50%+", "depth": "Глубина",
    "media_index": "МИ", "comment": "Комментарий",
}
TEXT_FIELDS = {"audience", "channel", "platform", "format", "content_type", "comment"}
METRIC_FIELDS = ["budget", "reach", "views", "subsidized", "active", "views50", "media_index"]

# Подписи шапки МП: начало текста ячейки → поле
HEADER_LABELS = {
    "название проекта": "name", "проект": "name",
    "заказчик": "customer",
    "ца": "target_audience", "целевая аудитория": "target_audience",
    "субсидия": "subsidy_source", "источник субсидии": "subsidy_source",
    "бюджет проект": "budget_project", "бюджет проекта": "budget_project",
    "срок проведения": "project_period", "период проекта": "project_period", "дата проведения": "project_period",
    "срок окончания": "project_end", "дата окончания": "project_end",
    "год": "year", "квартал": "quarter",
}
INLINE_LABELS = {"ломы": "loms", "описание проекта": "description"}  # «ЛОМы:\nтекст» в одной ячейке

MONTHS = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август",
          "сентябрь", "октябрь", "ноябрь", "декабрь"]
TOTAL_RE = re.compile(r"^\s*(итого|общий итог|всего|в т\.?\s?ч\.?)", re.I)


def norm(v) -> str:
    if v is None:
        return ""
    s = str(v).replace("\xa0", " ").strip().lower()
    s = re.sub(r"\s+", " ", s)
    return s.rstrip(":").strip()


def to_num(v) -> float | None:
    """Число из ячейки: 1 234,5 / «20 (Лекций)» / «-» → None."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace("\xa0", "").replace(" ", "").replace(",", ".")
    m = re.match(r"^-?\d+(\.\d+)?", s)
    if not m:
        return None
    val = float(m.group(0))
    if s.endswith("%") and m.group(0) == s[:-1]:
        val /= 100
    return val


def content_type_hint(v) -> str | None:
    s = norm(v)
    if "подкаст" in s:
        return "Подкаст"
    if "лекци" in s:
        return "Лекция"
    if "трансляц" in s:
        return "Трансляция"
    return None


def match_field(header: str, extra: dict[str, str] | None = None) -> str | None:
    h = norm(header)
    if not h:
        return None
    if extra and h in extra:
        return extra[h] or None
    for f, syns in FIELD_SYNONYMS.items():
        if h in syns:
            return f
    for f, syns in FIELD_SYNONYMS.items():
        if any(h.startswith(s) for s in syns if len(s) > 3):
            return f
    return None


def _parse_period(v) -> tuple[date | None, date | None]:
    if isinstance(v, datetime):
        return v.date(), v.date()
    if isinstance(v, date):
        return v, v
    s = norm(v)
    m = re.search(r"(\d{1,2})\.(\d{1,2})(?:\.(\d{4}))?\s*[-–—]\s*(\d{1,2})\.(\d{1,2})\.(\d{4})", s)
    if m:
        y2 = int(m.group(6))
        y1 = int(m.group(3) or y2)
        try:
            return date(y1, int(m.group(2)), int(m.group(1))), date(y2, int(m.group(5)), int(m.group(4)))
        except ValueError:
            return None, None
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", s)
    if m:
        try:
            d = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            return d, d
        except ValueError:
            pass
    return None, None


# --- Анализ листа -----------------------------------------------------------------

def find_header_rows(values: list[list], extra: dict | None) -> list[int]:
    """Строки-заголовки таблицы размещений: ≥3 узнанных поля, среди них канал или формат."""
    rows = []
    for i, row in enumerate(values):
        fields = {match_field(c, extra) for c in row if isinstance(c, str)}
        fields.discard(None)
        if len(fields) >= 3 and ({"channel", "format"} & fields):
            rows.append(i)
    return rows


def column_map(values: list[list], header_row: int, extra: dict | None) -> list[dict]:
    """Колонки первой строки-заголовка: только первое вхождение каждого поля
    (дальше обычно идут помесячные блоки с теми же заголовками)."""
    row = values[header_row]
    seen, cols = set(), []
    for ci, h in enumerate(row):
        if h is None or str(h).strip() == "":
            continue
        f = match_field(h, extra)
        dup = f in seen
        if f and not dup:
            seen.add(f)
        cols.append({"index": ci, "letter": get_column_letter(ci + 1), "header": str(h).strip(),
                     "field": None if dup else f, "auto": bool(f) and not dup})
        if dup and len(seen) >= 3 and f in ("reach", "active", "subsidized"):
            break  # дальше — помесячная часть, её не показываем
    return cols


def header_fields(values: list[list], first_header: int) -> dict:
    """Шапка над таблицей: «Подпись: значение» и ячейки вида «ЛОМы:\\nтекст»."""
    out: dict = {}
    for r in range(0, max(first_header, 0)):
        row = values[r]
        for ci, cell in enumerate(row):
            if not isinstance(cell, str):
                continue
            raw = cell.replace("\xa0", " ").strip()
            low = raw.lower()
            for label, field in INLINE_LABELS.items():
                if low.startswith(label) and field not in out:
                    if "\n" in raw and raw.split("\n", 1)[1].strip():
                        out[field] = raw.split("\n", 1)[1].strip()
                    else:
                        # подпись отдельно («ЛОМы/Предприятия»), текст — в ячейке ниже
                        below = values[r + 1][ci] if r + 1 < first_header and ci < len(values[r + 1]) else None
                        if isinstance(below, str) and below.strip():
                            out[field] = below.strip()
            key = norm(raw)
            field = HEADER_LABELS.get(key)
            if field is None:
                # «Бюджет проект 26-27:» → «бюджет проект»: подпись начинается с известной
                for lab in sorted(HEADER_LABELS, key=len, reverse=True):
                    if len(lab) >= 8 and key.startswith(lab + " "):
                        field = HEADER_LABELS[lab]
                        break
            if field and field not in out:
                val = next((x for x in row[ci + 1:] if x not in (None, "")), None)
                if val is not None:
                    out[field] = val
    if "name" not in out and values:
        for cell in values[0]:
            if isinstance(cell, str) and cell.strip() and not cell.strip().endswith(":") \
                    and not any(cell.strip().lower().startswith(x) for x in INLINE_LABELS) and "\n" not in cell:
                out["name"] = cell.strip()
                break
    res: dict = {}
    if "name" in out:
        res["name"] = str(out["name"]).strip()
    for f in ("customer", "loms", "description", "subsidy_source"):
        if f in out:
            res[f] = str(out[f]).strip()
    if "target_audience" in out:
        res["target_audience"] = str(out["target_audience"]).strip()
    if "budget_project" in out:
        res["budget_project"] = to_num(out["budget_project"])
    if "project_period" in out:
        a, b = _parse_period(out["project_period"])
        res["project_start"], res["project_end"] = a, b
        res["project_period_raw"] = str(out["project_period"])
    if "project_end" in out:
        _, b = _parse_period(out["project_end"])
        if b:
            res["project_end"] = b
    if "year" in out:
        res["year"] = int(to_num(out["year"]) or 0) or None
    if "quarter" in out:
        q = re.search(r"[1-4]", str(out["quarter"]))
        res["quarter"] = int(q.group(0)) if q else None
    return res


def months_info(values: list[list], header_row: int, head: dict | None = None) -> dict:
    """Помесячная сетка и доли из первой строки данных под заголовками месяцев.
    Поддерживаются заголовки «% Январь 2027» и «Январь %» (год — из шапки МП
    или по дате старта проекта; после декабря год увеличивается)."""
    head = head or {}
    hdr = values[header_row]
    cols = []
    named = []   # (колонка, номер месяца) без года
    for ci, cell in enumerate(hdr):
        s = norm(cell)
        m = re.match(r"^%\s*([а-яё]+)\s+(\d{4})", s)
        if m and m.group(1) in MONTHS:
            cols.append((ci, date(int(m.group(2)), MONTHS.index(m.group(1)) + 1, 1)))
            continue
        m = re.match(r"^([а-яё]+)\s*%$", s)
        if m and m.group(1) in MONTHS:
            named.append((ci, MONTHS.index(m.group(1)) + 1))
    if not cols and named:
        first_month = named[0][1]
        start = head.get("project_start")
        if isinstance(start, date):
            year = start.year if start.month >= first_month else start.year - 1
        else:
            year = head.get("year") or date.today().year
        prev = 0
        for ci, mo in named[:12]:
            if mo < prev:
                year += 1
            prev = mo
            cols.append((ci, date(year, mo, 1)))
    if not cols:
        return {}
    shares = []
    first_data = values[header_row + 1] if header_row + 1 < len(values) else []
    for ci, _ in cols[:12]:
        v = first_data[ci] if ci < len(first_data) else None
        shares.append(to_num(v) or 0.0)
    shares += [0.0] * (12 - len(shares))
    return {"grid_start": cols[0][1], "shares": shares, "labels": [d.isoformat() for _, d in cols[:12]]}


def _norm_pct_from_formula(formula) -> tuple[str, float] | None:
    """Норматив органики из формулы: «=(G16+G21+G24)*3%» → (% , 3); «=E40*4000» → (на ед., 4000)."""
    if not isinstance(formula, str) or not formula.startswith("="):
        return None
    m = re.search(r"\)\s*\*\s*([\d.,]+)\s*%", formula)
    if m:
        return "pct", float(m.group(1).replace(",", "."))
    m = re.search(r"^=\s*[A-Z]+\d+\s*\*\s*([\d.,]+)\s*$", formula)
    if m:
        return "unit", float(m.group(1).replace(",", "."))
    return None


def classify(sheet: dict, platforms: set[str], config: dict | None = None) -> dict:
    """Полный разбор листа → предложение для мастера импорта."""
    config = config or {}
    values = sheet["values"]
    formulas = sheet.get("formulas")
    extra = {norm(k): v for k, v in (config.get("header_map") or {}).items()}
    headers = find_header_rows(values, extra)
    if not headers:
        return {"error": "Не найдена строка заголовков таблицы размещений (нужны колонки вроде «Канал», «Формат», «Бюджет», «Медиаохват»)."}
    first = headers[0]
    cols = column_map(values, first, extra)
    # ручные правки сопоставления: {номер колонки: поле или ""}
    for c in cols:
        ov = (config.get("column_fields") or {}).get(str(c["index"]))
        if ov is not None:
            c["field"] = ov or None
            c["auto"] = False
    fmap = {c["field"]: c["index"] for c in cols if c["field"]}
    for c in cols:  # примеры значений
        c["samples"] = [values[r][c["index"]] for r in range(first + 1, min(len(values), first + 40))
                        if c["index"] < len(values[r]) and values[r][c["index"]] not in (None, "")][:4]
        c["samples"] = [s if isinstance(s, (int, float)) else str(s)[:40] for s in c["samples"]]

    head = header_fields(values, first)
    months = months_info(values, first, head)

    def cell(r, field, src=values):
        ci = fmap.get(field)
        if ci is None or src is None or r >= len(src) or ci >= len(src[r]):
            return None
        return src[r][ci]

    rows_out, blocks = [], []
    file_totals = []
    section_hint = None
    hint_pending = False
    open_blocks: dict[str, dict] = {}   # раздел → открытый блок (до итога или заголовка)
    row_overrides = config.get("rows") or {}
    after_grand = False
    org_refs: dict[str | None, set[int]] = {}   # формат → номера строк из формулы органики

    def close_block(label=None):
        if label and "спец" in norm(label):
            for b in open_blocks.values():
                if b["section"] == "PAID":
                    b["content_type"] = "Спецформат"
                    b["title"] = f"{b['audience'] or ''} — Спецформат".strip(" —")
        blocks.extend(open_blocks.values())
        open_blocks.clear()

    for r in range(first, len(values)):
        row = values[r]
        texts = [str(x).strip() for x in row[:max(4, (fmap.get("format") or 0) + 1)] if isinstance(x, str) and x.strip()]
        first_text = texts[0] if texts else ""
        base = {"row": r + 1, "label": first_text[:60]}
        if after_grand and not TOTAL_RE.match(first_text):
            if any(v not in (None, "") for v in row):
                rows_out.append({**base, "kind": "empty", "reason": "после общего итога (бенчмарки, служебные расчёты) — не импортируется"})
            continue
        if r in headers:
            close_block()
            if hint_pending:
                hint_pending = False      # заголовок сразу после «Органика» — подсказка действует
            else:
                section_hint = None       # новый блок таблицы без подписи раздела
            rows_out.append({**base, "kind": "header", "reason": "строка заголовков"})
            continue
        nums = {f: to_num(cell(r, f)) for f in METRIC_FIELDS + ["units", "cpm", "cpv", "cr_view", "depth"]}
        has_metrics = any(nums[f] for f in METRIC_FIELDS)
        if TOTAL_RE.match(first_text):
            file_totals.append({"row": r + 1, "label": first_text, **{f: nums[f] for f in METRIC_FIELDS}})
            if norm(first_text) == "общий итог":
                after_grand = True
            rows_out.append({**base, "kind": "total", "reason": "итоговая строка: итоги считает программа"})
            close_block(first_text)
            continue
        text_vals = {f: (str(cell(r, f)).strip() if isinstance(cell(r, f), str) else None) for f in TEXT_FIELDS}
        if not has_metrics and not any(text_vals[f] for f in ("channel", "format")):
            if len(texts) == 1 and not any(v not in (None, "") for v in row[1:]):
                low = norm(first_text)
                section_hint = "ORGANIC" if "органик" in low else ("OTHER" if "друг" in low else section_hint)
                hint_pending = True
                close_block()
                rows_out.append({**base, "kind": "title", "reason": "заголовок раздела"})
            elif any(v not in (None, "") for v in row):
                rows_out.append({**base, "kind": "empty", "reason": "служебная строка без показателей"})
            continue
        if not any(text_vals[f] for f in ("channel", "format", "audience")):
            rows_out.append({**base, "kind": "empty", "reason": "нет канала, формата и аудитории — вне таблицы размещений"})
            continue
        if not has_metrics:
            rows_out.append({**base, "kind": "empty", "reason": "нулевая строка (бюджет, охват и просмотры = 0)"})
            continue

        # --- строка размещения ---
        channel, fmt, aud = text_vals["channel"], text_vals["format"], text_vals["audience"]
        platform = text_vals["platform"]
        if fmt and fmt.strip() in platforms and not platform:
            platform, fmt = fmt.strip(), "TV"
        ch_low = norm(channel)
        if "tv" in ch_low or "тв" in ch_low.split() or platform:
            section = "TV"
        elif ch_low == "pr" or norm(fmt) == "pr":
            section = "PR"
        elif "наруж" in ch_low:
            section = "OUTDOOR"
        elif "блогер" in ch_low:
            section = "BLOGGERS"
        elif norm(aud) == "органика" or section_hint == "ORGANIC":
            section = "ORGANIC"
        elif norm(aud) == "другие каналы" or section_hint == "OTHER":
            section = "CUSTOM"    # партнёрские и прочие каналы: Вузы, Школы, ИРИ, Сферум…
        else:
            section = "PAID"
        units_raw = cell(r, "units")
        ct = text_vals["content_type"] or content_type_hint(units_raw) or (content_type_hint(fmt) if section == "PAID" else None)

        # схема расчёта и вводимые значения
        vals = {k: nums[k] for k in ("units", "budget", "cpm", "reach", "cr_view", "cpv", "views", "depth", "media_index")}
        file_vals = {f: nums[f] for f in METRIC_FIELDS + ["cpv"]}
        scheme, note = "MANUAL", None
        if section == "PAID":
            if nums["reach"] and nums["cpm"] is not None:
                scheme = "CPM"
                if vals["cr_view"] is None and nums["views"] and nums["reach"]:
                    vals["cr_view"] = nums["views"] / nums["reach"]
            elif nums["budget"] and nums["cpv"]:
                scheme = "CPV"
        elif section == "ORGANIC":
            rule = _norm_pct_from_formula(cell(r, "reach", formulas)) if formulas else None
            if rule and rule[0] == "pct":
                scheme, vals["org_pct"] = "ORG_PCT", rule[1]
                # строки, на которые ссылается формула, — база органики («В органику»)
                org_refs.setdefault(fmt, set()).update(
                    int(x) for x in re.findall(r"[A-Z]+(\d+)", str(cell(r, "reach", formulas))))
            elif rule and rule[0] == "unit":
                scheme, vals["org_per_unit"] = "ORG_UNIT", rule[1]
            else:
                note = "норматив органики не найден в формуле — показатели перенесены как есть"
        elif section == "TV" and nums["views"]:
            scheme = "VIEWS"
        elif section == "PR":
            scheme = "PR"
        if scheme == "MANUAL":
            vals.update({f: nums[f] for f in ("subsidized", "active", "views50")})

        block = open_blocks.get(section)
        if block is None:
            title = (aud if aud and norm(aud) not in ("органика", "другие каналы") else None)
            block = {"key": f"b{r + 1}", "section": section, "audience": aud, "content_type": None,
                     "title": " — ".join(x for x in (title, ct) if x) or
                     {"ORGANIC": "Органика", "TV": "ТВ", "PR": "PR", "OUTDOOR": "Наружка", "BLOGGERS": "Блогеры",
                      "CUSTOM": "Другие каналы"}.get(section, "Размещения")}
            open_blocks[section] = block
        if ct and not block["content_type"] and section == "PAID":
            block["content_type"] = ct
            if block["audience"]:
                block["title"] = f"{block['audience']} — {ct}"
        ov = row_overrides.get(str(r + 1), {})
        rows_out.append({
            **base, "kind": "data", "include": ov.get("include", True), "section": section, "block": block["key"],
            "audience": aud, "channel": channel, "format": fmt, "platform": platform, "content_type": ct,
            "scheme": scheme, "values": vals, "file": file_vals, "note": note,
            "comment": text_vals["comment"],
        })
    close_block()

    # галочка «В органику»: платные строки формата, не попавшие в формулу органики, — снять
    for x in rows_out:
        if x["kind"] == "data" and x["section"] == "PAID":
            refs = org_refs.get(x["format"])
            x["to_organic"] = True if refs is None else x["row"] in refs

    # итоговая строка файла для сверки: «ОБЩИЙ ИТОГ» без уточнений, иначе последняя
    grand = next((t for t in file_totals if norm(t["label"]) == "общий итог"), None)
    if grand is None:
        grand = next((t for t in reversed(file_totals) if not norm(t["label"]).startswith("в т")), None)

    # период сетки, если нет «% месяца»
    if not months and head.get("year"):
        q = head.get("quarter") or 1
        months = {"grid_start": date(head["year"], (q - 1) * 3 + 1, 1), "shares": [0.0] * 12, "labels": []}
    if months:
        idx = [i for i, s in enumerate(months["shares"]) if s]
        gs = months["grid_start"]

        def mdate(i, end=False):
            m = gs.month - 1 + i
            y, mo = gs.year + m // 12, m % 12 + 1
            if not end:
                return date(y, mo, 1)
            nxt = date(y + (mo == 12), mo % 12 + 1, 1)
            return date.fromordinal(nxt.toordinal() - 1)
        if idx:
            months["promo_start"], months["promo_end"] = mdate(idx[0]), mdate(idx[-1], True)

    return {
        "sheet": sheet["name"], "header_rows": [h + 1 for h in headers], "columns": cols,
        "header": head, "months": months, "rows": rows_out, "blocks": blocks,
        "file_total": grand, "has_formulas": formulas is not None,
    }
