"""Сквозная проверка API на отдельной временной БД."""
import os
import tempfile

import pytest

os.environ["MRKG_DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _dm(client):
    return next(p for p in client.get("/api/projects").json() if p["name"].startswith("День"))


def test_seed_and_list(client):
    projects = client.get("/api/projects").json()
    assert len(projects) == 3
    dm = _dm(client)
    assert dm["versions"][0]["budget"]["marketing"] == pytest.approx(753_300)


def test_edit_row_recalc_and_approve_lock(client):
    vid = _dm(client)["versions"][0]["id"]
    v = client.get(f"/api/versions/{vid}").json()
    row = v["blocks"][0]["rows"][0]
    r = client.patch(f"/api/rows/{row['id']}", json={"reach": 2_000_000})
    assert r.status_code == 200
    v = client.get(f"/api/versions/{vid}").json()
    assert v["calc"]["blocks"][0]["rows"][0]["budget"] == pytest.approx(180_000)
    assert client.patch(f"/api/rows/{row['id']}", json={"reach": -1}).status_code == 422
    # копия до утверждения
    copy = client.post(f"/api/versions/{vid}/copy", json={"label": "Копия"}).json()
    assert client.post(f"/api/versions/{vid}/approve").status_code == 200
    assert client.patch(f"/api/rows/{row['id']}", json={"reach": 1}).status_code == 409
    v = client.get(f"/api/versions/{vid}").json()
    assert v["status"] == "approved" and v["coef_set_id"]
    c = client.get(f"/api/versions/{copy['id']}").json()
    assert c["status"] == "draft" and len(c["blocks"]) == len(v["blocks"])


def test_approve_requires_100(client):
    kos = next(p for p in client.get("/api/projects").json() if p["name"].startswith("Космос"))
    vid = kos["versions"][0]["id"]
    client.patch(f"/api/versions/{vid}", json={"month_shares": [10] + [0] * 11})
    r = client.post(f"/api/versions/{vid}/approve")
    assert r.status_code == 422 and "100" in r.json()["detail"]


def test_coef_sets_compare_and_lock(client):
    sets = client.get("/api/coef-sets").json()
    base = sets[0]
    assert base["locked_by"]  # зафиксирован утверждённым ДМ
    assert client.post(f"/api/coef-sets/{base['id']}/coefficients", json={"metric": "active"}).status_code == 409
    new = client.post("/api/coef-sets", json={"title": "Тест", "valid_from": "2030-01-01",
                                               "copy_from_id": base["id"]}).json()
    coefs = client.get(f"/api/coef-sets/{new['id']}/coefficients").json()
    target = next(c for c in coefs if c["metric"] == "active" and c["traffic"] == "PAID" and c["value"] == 0.0044)
    client.patch(f"/api/coefficients/{target['id']}", json={"value": 0.0088})
    vid = _dm(client)["versions"][0]["id"]
    cmp = client.get(f"/api/versions/{vid}/compare", params={"coef_set_id": new["id"]}).json()
    d = cmp["totals"]["all"]["active"]
    assert d["delta"] > 0


def test_new_project_blocks_rows_and_exports(client):
    p = client.post("/api/projects", json={"name": "Тест", "customer": "Иванова А.",
                                            "project_start": "2027-05-10"}).json()
    assert p["customer"] == "Иванова А."
    vid = p["versions"][0]["id"]
    d = client.get("/api/dict").json()
    aud = d["audience"][0]["id"]
    vk = next(x["id"] for x in d["channel"] if x["name"] == "VK (РК)")
    gh = next(x["id"] for x in d["format"] if x["name"] == "Горизонтальные видео")
    b = client.post(f"/api/versions/{vid}/blocks", json={"section": "ORGANIC", "audience_id": aud}).json()
    r = client.post(f"/api/blocks/{b['id']}/rows", json={"channel_id": vk, "format_id": gh, "units": 5}).json()
    v = client.get(f"/api/versions/{vid}").json()
    row = v["blocks"][0]["rows"][0]
    assert row["scheme"] == "ORG_PCT" and row["org_pct"] == 3   # норматив подставлен из реестра
    assert client.get(f"/api/versions/{vid}/print").status_code == 200
    pdf = client.get(f"/api/versions/{vid}/pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    x = client.get(f"/api/versions/{vid}/xlsx")
    assert x.status_code == 200 and x.content[:2] == b"PK"
    assert r["id"]
