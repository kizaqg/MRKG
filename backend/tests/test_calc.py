"""Проверка расчётного ядра на цифрах МП заказчика.

Эталонные значения взяты из файлов .xlsx. Там, где правила согласованно изменены
на Этапе 2 (50%+ горизонтальных = 0,05%, итоги = сумма всех строк), ожидаемое
значение пересчитано и это указано в комментарии.
"""
import pytest

from app.seed_data import COEFFICIENTS, PLANS
from calc.engine import calc_plan, find_coef
from calc.model import Block, Coef, Plan, Row, Split

COEFS = [Coef(traffic=t, channel=ch, format=f, content_type=ct, platform=pl, metric=m, base=b,
              value=v, id=i) for i, (t, ch, f, ct, pl, m, b, v, _) in enumerate(COEFFICIENTS, 1)]


def build(seed: dict) -> Plan:
    rid = 0
    blocks = []
    for bi, b in enumerate(seed["blocks"], 1):
        rows = []
        for r in b["rows"]:
            rid += 1
            data = {k: v for k, v in r.items() if k != "manual"}
            rows.append(Row(id=rid, manual=set(r.get("manual", [])), **data))
        blocks.append(Block(id=bi, section=b["section"], title=b["title"], audience=b["audience"],
                            content_type=b["content_type"], rows=rows))
    v = seed["version"]
    return Plan(grid_start=v["grid_start"], shares=v["shares"], blocks=blocks,
                budget_project=v["budget_project"], cash_shift=v["cash_shift"],
                promo_start=v["promo_start"])


def seed(name):
    return next(p for p in PLANS if p["project"]["name"].startswith(name))


def test_dm_budgets():
    r = calc_plan(build(seed("День")), COEFS)
    assert r["budget"]["marketing"] == pytest.approx(753_300)
    assert r["budget"]["total"] == pytest.approx(14_753_300)


def test_dm_totals_match_file():
    r = calc_plan(build(seed("День")), COEFS)
    a = r["totals"]["all"]
    assert a["reach"] == pytest.approx(19_329_000)        # файл: G64
    assert a["active"] == pytest.approx(522_506.5)        # файл: L64
    assert a["subsidized"] == pytest.approx(462_342)      # файл: K64
    # файл: M64 = 106 048,5; горизонтальные 50%+ теперь 0,05% вместо 0,06%:
    # платные −3×180, органика −(16,2+4,8) → 105 487,5
    assert a["views50"] == pytest.approx(105_487.5)
    assert r["totals"]["digital"]["reach"] == pytest.approx(8_685_000)   # файл: G50
    assert r["totals"]["vertical_digital"]["active"] == pytest.approx(37_822.5)  # файл: L65
    assert r["sections"]["TV"]["total"]["reach"] + r["sections"]["PR"]["total"]["reach"] == pytest.approx(10_644_000)


def test_dm_rows():
    r = calc_plan(build(seed("День")), COEFS)
    row = r["blocks"][0]["rows"][0]   # Школьники, горизонтальные
    assert row["budget"] == pytest.approx(162_000)
    assert row["views"] == pytest.approx(288_000)
    assert row["cpv"] == pytest.approx(0.5625)
    assert row["active"] == pytest.approx(7_920)
    assert row["subsidized"] == pytest.approx(3_960)
    org = r["blocks"][3]["rows"]
    assert org[0]["reach"] == pytest.approx(162_000)   # (1,8 млн × 3) × 3%
    assert org[1]["reach"] == pytest.approx(48_000)    # 12 × 4000
    assert org[2]["reach"] == pytest.approx(135_000)   # (0,9 млн × 3) × 5%
    tricolor = r["blocks"][4]["rows"][0]
    assert tricolor["reach"] == pytest.approx(490_000)
    assert tricolor["views50"] == pytest.approx(49_350)
    assert r["blocks"][4]["rows"][1]["subsidized"] == 0   # Знание.ТВ


def test_dm_months_and_cash():
    r = calc_plan(build(seed("День")), COEFS)
    m = r["months"]
    assert m[3]["label"] == "Июль 2027"
    assert m[3]["expense"] == pytest.approx(150_660)
    assert m[4]["expense"] == pytest.approx(301_320)
    # касса +3: июль → октябрь
    assert r["cash"][6]["label"] == "Октябрь 2027"
    assert r["cash"][6]["value"] == pytest.approx(150_660)
    assert r["share_sum"] == 100
    assert not [i for i in r["issues"] if "Сумма %" in i]


def test_dm_kpi_quarters():
    r = calc_plan(build(seed("День")), COEFS)
    assert r["quarters"] == ["Q2 2027", "Q3 2027", "Q4 2027", "Q1 2028"]
    k = r["kpi"]["active"]
    assert k["quarters"][1] == pytest.approx(522_506.5)   # всё в Q3 (ТВ и PR — июль)
    assert k["year"] == pytest.approx(522_506.5)


def test_dm_unit_costs():
    r = calc_plan(build(seed("День")), COEFS)
    # файл: K70 = B7/G64 = 0,7633
    assert r["unit_costs"]["per_reach"] == pytest.approx(14_753_300 / 19_329_000)


def test_kosmos_totals():
    r = calc_plan(build(seed("Космос")), COEFS)
    a = r["totals"]["all"]
    assert r["budget"]["marketing"] == pytest.approx(834_300)
    assert a["reach"] == pytest.approx(12_982_000)      # файл: G64
    assert a["active"] == pytest.approx(2_575_003.7)    # файл: L64
    assert a["subsidized"] == pytest.approx(2_514_328.6)  # файл: K64
    assert r["months"][0]["expense"] == pytest.approx(41_715)   # апрель 5%


def test_nauka_podcasts_and_budget():
    r = calc_plan(build(seed("Знание")), COEFS)
    assert r["budget"]["marketing"] == pytest.approx(10_818_000)   # файл: D70
    assert r["budget"]["total"] == pytest.approx(90_000_000)
    podcast_h = r["blocks"][3]["rows"][0]
    assert podcast_h["active"] == pytest.approx(97_500)    # 15 млн × 0,0065
    assert podcast_h["views50"] == pytest.approx(12_000)   # 15 млн × 0,08%
    podcast_v = r["blocks"][3]["rows"][1]
    assert podcast_v["active"] == pytest.approx(91_000)    # 7 млн × 0,013
    paid = r["sections"]["PAID"]["total"]
    assert paid["active"] == pytest.approx(775_400)        # файл: L42
    assert paid["subsidized"] == pytest.approx(186_000)    # файл: K42


def test_coef_specificity():
    c = find_coef(COEFS, "active", {"traffic": "PAID", "format": "Горизонтальные видео",
                                    "content_type": "Подкаст", "channel": "VK"})
    assert c.value == 0.0065
    c = find_coef(COEFS, "active", {"traffic": "PAID", "format": "Горизонтальные видео",
                                    "content_type": "Лекция", "channel": "VK"})
    assert c.value == 0.0044


def test_manual_override_and_conditional():
    p = build(seed("День"))
    tricolor = p.blocks[4].rows[0]
    tricolor.manual = {"active"}
    tricolor.active = 1000
    r = calc_plan(p, COEFS)
    assert r["blocks"][4]["rows"][0]["active"] == 1000
    assert r["blocks"][4]["rows"][0]["reach"] == pytest.approx(1400)
    tricolor.is_conditional = True
    r2 = calc_plan(p, COEFS)
    assert r2["sections"]["TV"]["total"]["rows"] == 2


def test_pr_split():
    p = build(seed("День"))
    pr = p.blocks[5].rows[0]
    pr.pr_mode = "split"
    pr.splits = [Split("Школьники", 4_000_000, 1.5), Split("Студенты", 6_000_000, 2.0)]
    r = calc_plan(p, COEFS)
    out = r["blocks"][5]["rows"][0]
    assert out["reach"] == 10_000_000
    assert out["media_index"] == 3.5
    assert r["kpi"]["media_index"]["year"] == 3.5


def test_share_sum_issue():
    p = build(seed("День"))
    p.shares[3] = 10
    r = calc_plan(p, COEFS)
    assert any("Сумма %" in i for i in r["issues"])


def test_organic_base_all_paid_rows_by_format():
    # Решение после Этапа 3: база органики — все платные строки формата (включая подкасты)
    r = calc_plan(build(seed("Знание")), COEFS)
    org = next(b for b in r["blocks"] if b["section"] == "ORGANIC")["rows"]
    assert org[0]["reach"] == pytest.approx(1_800_000)   # гориз.: (15 млн × 4) × 3%
    assert org[2]["reach"] == pytest.approx(960_000)     # верт.: (9+9+7+7 млн) × 3%


def test_organic_exclude_paid_row():
    # Галочка «В органику» снята у подкастов → база как в файле (только лекции)
    p = build(seed("Знание"))
    for b in p.blocks:
        if b.content_type == "Подкаст":
            for row in b.rows:
                row.to_organic = False
    r = calc_plan(p, COEFS)
    org = next(b for b in r["blocks"] if b["section"] == "ORGANIC")["rows"]
    assert org[0]["reach"] == pytest.approx(900_000)     # как в файле: G45
    assert org[2]["reach"] == pytest.approx(540_000)     # как в файле: G47
    assert r["totals"]["all"]["reach"] == pytest.approx(137_838_000)  # как в файле: G70
