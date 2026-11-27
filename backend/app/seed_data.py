"""Начальное наполнение: справочники, коэффициенты, бенчмарки и три МП из файлов заказчика.

Значения взяты из файлов «День Молодёжи 2027» (эталон), «Космос со Знанием 2027»
и «Знание.Наука 2027» (блоки «Подкасты»). Цифры не исправлялись; изменены только
правила, согласованные на Этапе 2 (итоги, 50%+ = 0,05%).
"""
from datetime import date

GH = "Горизонтальные видео"
VT = "Вертикальные видео"

DICTIONARIES = {
    "audience": [
        "Школьники", "Студенты", "Работающая молодежь", "Родители школьников", "55+",
        "Просветители", "Бюджетники и госслужащие", "Ветераны СВО и их семьи",
        "Органика", "М-Ж 14-65", "Другие каналы",
    ],
    "channel": [
        "VK", "YouTube", "Рутуб", "Дзен", "TG", "Охватная реклама VK", "VK Реклама", "PR",
        "TV (Дистрибуция)", "Блогеры", "Наружная реклама", "Заявочная кампания", "VK (РК)",
        "VK (Реком.блок)", "TikTok/YouTube", "Вузы", "Школы", "Транспорт", "ИРИ", "Колледж",
        "Сферум", "Лекторское сообщество",
    ],
    "format": [GH, VT, "Трансляция", "PR", "TV", "Федеральное ТВ", "Региональное ТВ", "Пост", "Баннер"],
    "content_type": ["Лекция", "Подкаст", "Трансляция", "Спецформат"],
    "subsidy_source": ["Росмол"],
}
# Площадки: (канал, площадка)
PLATFORMS = [("TV (Дистрибуция)", p) for p in (
    "Триколор", "Знание.ТВ", "ВГТРК", "Первый канал", "Mail.ru", "Союзный телеканал",
    "Мир", "Известия ТВ", "Москва24")]

KPI_DEFS = [
    # код, название, расчётный
    ("reach", "Медиаохват", True),
    ("active", "Активные зрители", True),
    ("active_vertical", "Активные зрители (вертикальные видео)", True),
    ("subsidized", "Субсидийная аудитория", True),
    ("views50", "Количество просмотров 50%+", True),
    ("views50_vertical", "Количество просмотров 50%+ (вертикальные видео)", True),
    ("media_index", "МИ (медиаиндекс)", True),
    ("si", "SI", False),
    ("participants", "Участники проектов", False),
    ("views_kpi", "Просмотры", False),
    ("regions", "Кол-во охваченных регионов", False),
    ("depth_lt5", "Средневзв. глубина на активного, <5 минут", False),
    ("depth_5_15", "Средневзв. глубина на активного, 5–15 минут", False),
    ("depth_15_45", "Средневзв. глубина на активного, 15–45 минут", False),
]

COEF_SET = {
    "title": "Апдейт от 20.03.2026",
    "valid_from": date(2026, 3, 20),
    "comment": "Начальный набор по эталону «День Молодёжи 2027» + подкасты из «Знание.Наука 2027». "
               "Просмотры 50%+ для горизонтальных видео = 0,05% (решение Этапа 2).",
}
# (трафик, канал, формат, тип контента, площадка, метрика, база, значение, комментарий)
COEFFICIENTS = [
    # --- Платный ---
    ("PAID", None, "Трансляция", None, None, "active", "reach", 0.003, ""),
    ("PAID", None, "Трансляция", None, None, "subsidized", "active", 0.5, ""),
    ("PAID", None, GH, None, None, "active", "reach", 0.0044, "Лекции"),
    ("PAID", None, GH, None, None, "subsidized", "active", 0.5, ""),
    ("PAID", None, GH, None, None, "views50", "reach", 0.0005, "0,05% (в ДМ было 0,06%)"),
    ("PAID", None, GH, "Подкаст", None, "active", "reach", 0.0065, "Знание.Наука"),
    ("PAID", None, GH, "Подкаст", None, "views50", "reach", 0.0008, "Знание.Наука"),
    ("PAID", None, VT, None, None, "active", "reach", 0.0123, "Лекции"),
    ("PAID", None, VT, None, None, "subsidized", "reach", 0.0,
     "При горизонтальном основном контенте субсидийные по вертикальным не учитываются"),
    ("PAID", None, VT, None, None, "views50", "active", 1.0, ""),
    ("PAID", None, VT, "Подкаст", None, "active", "reach", 0.013, "Знание.Наука"),
    ("PAID", None, GH, "Спецформат", None, "subsidized", "views", 0.019, "0,2 × 0,095"),
    ("PAID", None, GH, "Спецформат", None, "active", "views", 0.008545, ""),
    ("PAID", None, GH, "Спецформат", None, "views50", "views", 0.0, ""),
    ("PAID", None, VT, "Спецформат", None, "subsidized", "views", 0.019, "0,2 × 0,095"),
    ("PAID", None, VT, "Спецформат", None, "active", "views", 0.008545, ""),
    ("PAID", None, VT, "Спецформат", None, "views50", "views", 0.0, ""),
    # --- Органика ---
    ("ORGANIC", None, GH, None, None, "active", "reach", 0.0044, ""),
    ("ORGANIC", None, GH, None, None, "subsidized", "active", 0.5, ""),
    ("ORGANIC", None, GH, None, None, "views50", "reach", 0.0005, "0,05% (в ДМ было 0,06%)"),
    ("ORGANIC", None, VT, None, None, "active", "reach", 0.0123, ""),
    ("ORGANIC", None, VT, None, None, "subsidized", "reach", 0.0, ""),
    ("ORGANIC", None, VT, None, None, "views50", "active", 1.0, ""),
    ("ORGANIC", "TikTok/YouTube", VT, None, None, "active", "views", 0.45, ""),
    ("ORGANIC", "YouTube", VT, None, None, "active", "views", 0.2, ""),
    ("ORGANIC", "YouTube", VT, None, None, "subsidized", "views", 0.55, ""),
    ("ORGANIC", "Рутуб", VT, None, None, "active", "views", 0.2, ""),
    ("ORGANIC", "Рутуб", VT, None, None, "subsidized", "views", 0.55, ""),
    # Нормативы органики (значения по умолчанию при добавлении строки)
    ("ORGANIC", "VK (РК)", GH, None, None, "org_norm", "paid_reach", 3, "% от платного МО"),
    ("ORGANIC", "VK (РК)", VT, None, None, "org_norm", "paid_reach", 5, "% от платного МО"),
    ("ORGANIC", "VK (Реком.блок)", GH, None, None, "org_norm", "units", 4000, "МО на единицу"),
    ("ORGANIC", "VK (Реком.блок)", VT, None, None, "org_norm", "units", 10000, "МО на единицу"),
    ("ORGANIC", "TikTok/YouTube", VT, None, None, "org_norm", "units", 20000, "МО на единицу"),
    # --- ТВ ---
    ("TV", "TV (Дистрибуция)", None, None, None, "active", "views", 1.0, "Как в МП (ответ 15)"),
    ("TV", "TV (Дистрибуция)", None, None, None, "subsidized", "views", 1.0, ""),
    ("TV", "TV (Дистрибуция)", None, None, None, "reach", "active", 1.4, "МО = Активные × 1,4"),
    ("TV", "TV (Дистрибуция)", None, None, None, "views50", "active", 0.141, "14,1%"),
    ("TV", "TV (Дистрибуция)", None, None, "Знание.ТВ", "subsidized", "views", 0.0, "В МП «-»"),
    ("TV", "TV (Дистрибуция)", None, None, "Mail.ru", "active", "views", 0.46, ""),
    ("TV", "TV (Дистрибуция)", None, None, "Mail.ru", "subsidized", "views", 0.46, ""),
    ("TV", "TV (Дистрибуция)", None, None, "Мир", "subsidized", "views", 0.0, ""),
]

BENCHMARKS = [
    # проект, год, вид, бюджет, МО, субсидийные, активные, глубина
    ("Знание.Наука", 2025, "план", 100_000_000, 119_035_524, 5_101_527, 7_116_110, 0.09),
    ("Знание.Наука", 2025, "факт", 100_000_000, 116_416_694, 2_896_220, 3_620_275, 0.01),
    ("День молодежи", 2026, "план", 18_400_000, 31_042_615, 304_685, 138_616, 0.05),
    ("День молодежи", 2026, "факт", 14_341_160, 22_574_038, 377_505, 488_595, 0.02),
    ("Космос со знанием", 2026, "план", 9_998_934, 25_980_788, 2_649_864, 2_571_646, 0.05),
    ("Космос со знанием", 2026, "факт", 8_090_725.13, 54_042_516, 2_593_579, 2_878_441, 0.02),
]


def lecture_block(audience, units_h, reach_h, units_v, reach_v, ct="Лекция"):
    """Платный блок «Аудитория — тип контента»: горизонтальные + вертикальные видео VK."""
    return {
        "section": "PAID", "audience": audience, "content_type": ct, "title": f"{audience} — {ct}",
        "rows": [
            {"scheme": "CPM", "channel": "VK", "format": GH, "units": units_h, "cpm": 90,
             "reach": reach_h, "cr_view": 0.16, "depth": 0.05},
            {"scheme": "CPM", "channel": "VK", "format": VT, "units": units_v, "cpm": 99,
             "reach": reach_v, "cr_view": 0.9, "depth": 0.0},
        ],
    }


def organic_block(units_h, units_v, pct_h, unit_h, pct_v, unit_v):
    return {
        "section": "ORGANIC", "audience": "Органика", "content_type": None, "title": "Органика",
        "rows": [
            {"scheme": "ORG_PCT", "channel": "VK (РК)", "format": GH, "units": units_h, "org_pct": pct_h, "depth": 0.16},
            {"scheme": "ORG_UNIT", "channel": "VK (Реком.блок)", "format": GH, "units": units_h, "org_per_unit": unit_h, "depth": 0.16},
            {"scheme": "ORG_PCT", "channel": "VK (РК)", "format": VT, "units": units_v, "org_pct": pct_v, "depth": 0.16},
            {"scheme": "ORG_UNIT", "channel": "VK (Реком.блок)", "format": VT, "units": units_v, "org_per_unit": unit_v},
        ],
    }


def tv_block(items, exec_month):
    return {
        "section": "TV", "audience": "Другие каналы", "content_type": None, "title": "ТВ (дистрибуция)",
        "rows": [{"scheme": "VIEWS", "channel": "TV (Дистрибуция)", "platform": p, "format": "TV",
                  "units": 1, "views": v, "exec_month": exec_month} for p, v in items],
    }


def pr_block(reach, exec_month):
    return {
        "section": "PR", "audience": "Другие каналы", "content_type": None, "title": "PR",
        "rows": [{"scheme": "PR", "channel": "PR", "format": "PR", "units": 1, "reach": reach,
                  "pr_mode": "total", "exec_month": exec_month}],
    }


PLANS = [
    {
        "project": {
            "name": "День Молодёжи 2027", "customer": None, "subsidy_source": "Росмол",
            "loms": "Кириенко, Гуров, Древаль, Герои СВО, Спортсмены ( Саитов, Нагорный), Немченко, Трофимов",
            "target_audience": "Школьники\nСтуденты вузов и колледжей\nРаботающая молодежь",
            "description": "Федеральный эфир с включениями из регионов, просветительская программа 26 и 27 июня в молодежной столице",
            "project_start": date(2027, 7, 26), "project_end": date(2027, 7, 27),
        },
        "version": {
            "label": "Валид", "promo_start": date(2027, 7, 1), "promo_end": date(2027, 9, 30),
            "grid_start": date(2027, 4, 1), "budget_project": 14_000_000, "cash_shift": 3,
            "shares": [0, 0, 0, 20, 40, 40, 0, 0, 0, 0, 0, 0],
        },
        "blocks": [
            lecture_block("Школьники", 12, 1_800_000, 24, 900_000),
            lecture_block("Студенты", 12, 1_800_000, 24, 900_000),
            lecture_block("Работающая молодежь", 12, 1_800_000, 24, 900_000),
            organic_block(12, 24, 3, 4000, 5, 10000),
            tv_block([("Триколор", 350_000), ("Знание.ТВ", 10_000), ("Союзный телеканал", 100_000)], 3),
            pr_block(10_000_000, 3),
        ],
    },
    {
        "project": {
            "name": "Космос со Знанием 2027", "customer": None, "subsidy_source": "Росмол",
            "loms": "Дмитрий Баканов, Генеральный директор госкорпорации «Роскосмос» Константин Майор, "
                    "владелец и генеральный директор MAER Константин Хабенский, художественный "
                    "руководитель-директор МХТ имени А. П. Чехова, народный артист Российской Федерации "
                    "Олег Кононенко, начальник Центра подготовки космонавтов им. Ю. А. Гагарина, командир "
                    "отряда космонавтов «Роскосмоса», Герой Российской Федерации Мария Захарова, директор "
                    "Департамента информации и печати МИД России, официальный представитель Министерства "
                    "иностранных дел Российской Федерации. и др",
            "target_audience": "Школьники\nСтуденты вузов и колледжей\nРаботающая молодежь",
            "description": "Марафон с разными площадками: лекции и дискуссии с ведущими экспертами и лидерами "
                           "отечественной космической индустрии о перспективах развития отрасли и её роли в "
                           "технологическом будущем страны. Предусмотрены встречи с космонавтами - как "
                           "действующими, так и с ветеранами отрасли. Программу предлагается провести в "
                           "фестивальном формате.",
            "project_start": date(2027, 4, 12), "project_end": date(2027, 4, 12),
        },
        "version": {
            "label": "Валид", "promo_start": date(2027, 4, 1), "promo_end": date(2027, 7, 31),
            "grid_start": date(2027, 4, 1), "budget_project": 8_000_000, "cash_shift": 3,
            "shares": [5, 30, 40, 25, 0, 0, 0, 0, 0, 0, 0, 0],
        },
        "blocks": [
            lecture_block("Школьники", 6, 2_100_000, 12, 900_000),
            lecture_block("Студенты", 6, 2_100_000, 12, 900_000),
            lecture_block("Работающая молодежь", 6, 2_100_000, 12, 900_000),
            organic_block(6, 12, 3, 4000, 5, 10000),
            tv_block([("Триколор", 2_400_000), ("Знание.ТВ", 10_000), ("Союзный телеканал", 100_000)], 0),
        ],
    },
    {
        "project": {
            "name": "Знание.Наука 2027", "customer": None, "subsidy_source": "Росмол",
            "loms": "Греф Герман Оскарович, Дроздов Николай Николаевич, Касперский Евгений Валентинович, "
                    "Ковальчук Михаил Валентинович, Конюхов Фёдор Филиппович, Новак Александр Валентинович, "
                    "Трубников Григорий Владимирович, Фальков Валерий Николаевич, Черниговская Татьяна "
                    "Владимировна, Баканов Дмитрий Владимирович",
            "target_audience": "Студенты вузов и колледжей\nРаботающая молодежь",
            "description": "Дата: 7-8 февраля\nМесто проведения: Национальный центр \"Россия\"\n"
                           "3 подкаста (40 мин), 20 лекций (35-40мин), трансляция 2 дня",
            "project_start": date(2027, 2, 7), "project_end": date(2027, 2, 8),
        },
        "version": {
            "label": "100 млн", "promo_start": date(2027, 2, 1), "promo_end": date(2027, 5, 31),
            "grid_start": date(2027, 1, 1), "budget_project": 79_182_000, "cash_shift": 3,
            "shares": [0, 20, 40, 30, 10, 0, 0, 0, 0, 0, 0, 0],
        },
        "blocks": [
            {"section": "PAID", "audience": "М-Ж 14-65", "content_type": "Трансляция",
             "title": "М-Ж 14-65 — Трансляция",
             "rows": [{"scheme": "CPM", "channel": "VK", "format": "Трансляция", "units": 2, "cpm": 150,
                       "reach": 15_000_000, "cr_view": 0.6, "views50": 0, "manual": ["views50"]}]},
            lecture_block("Студенты", 20, 15_000_000, 40, 9_000_000),
            lecture_block("Работающая молодежь", 20, 15_000_000, 40, 9_000_000),
            lecture_block("Студенты", 3, 15_000_000, 9, 7_000_000, ct="Подкаст"),
            lecture_block("Работающая молодежь", 3, 15_000_000, 9, 7_000_000, ct="Подкаст"),
            organic_block(23, 46, 3, 2000, 3, 3000),
            tv_block([("Триколор", 2_000_000), ("Знание.ТВ", 10_000), ("ВГТРК", 1_000_000)], 1),
            pr_block(25_000_000, 1),
        ],
    },
]
