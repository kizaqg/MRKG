"""Импорт ваших МП: структура распознаётся, цифры после сохранения совпадают с файлом."""
import glob
import os
import tempfile

import pytest

os.environ.setdefault("MRKG_DATABASE_URL", "sqlite:///" + os.path.join(tempfile.mkdtemp(), "imp.db"))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

UPLOADS = sorted(glob.glob("/root/.claude/uploads/*/*.xlsx")) + sorted(glob.glob(os.path.join(os.path.dirname(__file__), "data", "*.xlsx")))
needs_files = pytest.mark.skipif(not UPLOADS, reason="нет файлов МП для проверки импорта")

EXPECTED = {  # название → (строк данных, МО, активные, субсидийные — как в строке «ОБЩИЙ ИТОГ» файла)
    "День Молодёжи 2027": (14, 19_329_000, 522_506.5, 462_342),
    "Космос со Знанием 2027": (13, 12_982_000, 2_575_003.7, 2_514_328.6),
    "Знание.Наука 2027": (17, 137_838_000, 3_797_901.8, 3_188_081.2),
}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@needs_files
@pytest.mark.parametrize("path", UPLOADS)
def test_import_file(client, path):
    """Любой МП заказчика: после импорта итоги программы = сумма строк файла.
    Для известных МП 2027 — ещё и равны строке «ОБЩИЙ ИТОГ» файла."""
    with open(path, "rb") as f:
        r = client.post("/api/imports", files={"file": (os.path.basename(path), f.read())})
    assert r.status_code == 200, r.text
    a = r.json()["analysis"]
    assert "error" not in a
    name = a["header"]["name"]
    assert a["preview"]["rows_included"] > 0
    assert a["months"].get("grid_start"), "не найдена помесячная сетка"
    jid = r.json()["job"]["id"]
    rep = client.post(f"/api/imports/{jid}/commit", json={"version_label": "Импорт", "fix_file_values": True}).json()
    for t in rep["totals"]:
        assert t["program"] == pytest.approx(t["file_rows"], rel=1e-6, abs=0.5), (name, t)
    if name in EXPECTED:
        rows, reach, active, subs = EXPECTED[name]
        assert len(rep["loaded"]) == rows
        assert all(t["match"] for t in rep["totals"])
    v = client.get(f"/api/versions/{rep['version_id']}").json()
    assert v["status"] == "draft" and v["project"]["name"] == name


@needs_files
def test_mapping_override_and_template(client):
    path = UPLOADS[0]
    with open(path, "rb") as f:
        r = client.post("/api/imports", files={"file": (os.path.basename(path), f.read())}).json()
    jid = r["job"]["id"]
    cols = r["analysis"]["columns"]
    depth = next(c for c in cols if c["field"] == "depth")
    a = client.patch(f"/api/imports/{jid}", json={"column_fields": {str(depth["index"]): ""}}).json()["analysis"]
    assert not any(c["field"] == "depth" for c in a["columns"])
    row = next(x for x in a["rows"] if x["kind"] == "data")
    a = client.patch(f"/api/imports/{jid}", json={"rows": {str(row["row"]): {"include": False}}}).json()["analysis"]
    assert a["preview"]["rows_included"] == r["analysis"]["preview"]["rows_included"] - 1
    rep = client.post(f"/api/imports/{jid}/commit", json={"save_template_name": "МП Знание (тест)"}).json()
    assert rep["template_saved"] == "МП Знание (тест)"
    assert any(x["reason"].startswith("исключена") for x in rep["skipped"])
    tpls = client.get("/api/import-templates").json()
    assert any(t["name"] == "МП Знание (тест)" for t in tpls)


def test_csv_import(client):
    csv = ("Аудитория;Канал продвижения;Формат;Бюджет;CPM;Медиаохват;CR% imp - MO\n"
           "Студенты;VK;Горизонтальные видео;;90;1000000;0,16\n"
           "ИТОГО;;;90000;;1000000;\n").encode("utf-8")
    r = client.post("/api/imports", files={"file": ("mp.csv", csv)}).json()
    a = r["analysis"]
    assert a["preview"]["rows_included"] == 1
    assert a["preview"]["budget"]["marketing"] == pytest.approx(90_000)


def test_unsupported_format(client):
    r = client.post("/api/imports", files={"file": ("mp.pdf", b"%PDF-1.4")})
    assert r.status_code == 422 and "PDF" in r.json()["detail"]


def test_docx_table_import(client):
    import io

    import docx

    d = docx.Document()
    d.add_paragraph("Название проекта: Тест Word")
    t = d.add_table(rows=3, cols=6)
    for i, h in enumerate(["Аудитория", "Канал продвижения", "Формат", "CPM", "Медиаохват", "CR% imp - MO"]):
        t.cell(0, i).text = h
    for i, v in enumerate(["Студенты", "VK", "Вертикальные видео", "99", "1 000 000", "0,9"]):
        t.cell(1, i).text = v
    for i, v in enumerate(["ИТОГО", "", "", "", "1 000 000", ""]):
        t.cell(2, i).text = v
    buf = io.BytesIO()
    d.save(buf)
    r = client.post("/api/imports", files={"file": ("mp.docx", buf.getvalue())}).json()
    a = r["analysis"]
    assert a["preview"]["rows_included"] == 1
    assert a["preview"]["budget"]["marketing"] == pytest.approx(99_000)
