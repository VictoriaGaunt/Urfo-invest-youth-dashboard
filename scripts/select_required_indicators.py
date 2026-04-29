from pathlib import Path
import re
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

SHORTLIST_DIR = ROOT / "data" / "raw" / "_catalog" / "shortlists_2018_2024"
CATALOG_PATH = ROOT / "data" / "raw" / "_catalog" / "tochno_urfo_indicator_catalog_2018_2024.csv"

OUTPUT_MAP = ROOT / "data" / "sources" / "target_indicator_map_auto.csv"
OUTPUT_QUALITY = ROOT / "data" / "interim" / "required_indicators_quality.csv"
OUTPUT_CANDIDATES = ROOT / "data" / "interim" / "required_indicators_candidates.csv"

OUTPUT_MAP.parent.mkdir(parents=True, exist_ok=True)
OUTPUT_QUALITY.parent.mkdir(parents=True, exist_ok=True)

YEARS_REQUIRED = list(range(2018, 2025))

# Техническая карта того, что нам нужно найти.
# selection_mode:
#   exact_code      — ищем по точному indicator_code
#   keyword_search  — ищем по словам
#   emiss_file      — источник лежит в data/raw/emiss
#   calculated      — показатель будет рассчитан позже
#   derived         — техническая колонка
REQUIRED_INDICATORS = [
    # =========================
    # identifiers
    # =========================
    {
        "target_variable": "region_code",
        "target_name_ru": "Код региона",
        "block": "Идентификаторы",
        "selection_mode": "derived",
        "required": True,
        "comment": "Формируется из справочника регионов / ОКАТО / ОКТМО.",
    },
    {
        "target_variable": "region_name",
        "target_name_ru": "Название региона",
        "block": "Идентификаторы",
        "selection_mode": "derived",
        "required": True,
        "comment": "Формируется из названия субъекта РФ.",
    },
    {
        "target_variable": "year",
        "target_name_ru": "Год",
        "block": "Идентификаторы",
        "selection_mode": "derived",
        "required": True,
        "comment": "Период панели: 2018–2024.",
    },

    # =========================
    # investments
    # =========================
    {
        "target_variable": "inv_total_thousand_rub",
        "target_name_ru": "Инвестиции в основной капитал, тыс. руб.",
        "block": "Инвестиции",
        "selection_mode": "keyword_search",
        "shortlist_file": "01_investments.csv",
        "must_include": ["инвестиции", "основной капитал"],
        "prefer_include": ["всего", "тысяч", "тыс"],
        "exclude": ["душу населения", "на душу", "индекс"],
        "required": True,
        "comment": "Нужен общий объем инвестиций. Если есть только на душу населения, общий объем не считаем искусственно.",
    },
    {
        "target_variable": "inv_pc",
        "target_name_ru": "Инвестиции в основной капитал на душу населения, руб.",
        "block": "Инвестиции",
        "selection_mode": "emiss_file",
        "source_file": "emiss_43010_inv_pc.csv",
        "indicator_code": "43010",
        "required": True,
        "comment": "ЕМИСС-файл есть, но по проверке содержит 2018–2023 без 2024. Для 2024 нужно искать в regions_collection или оставить нет данных.",
    },
    {
        "target_variable": "inv_pc_alt_regions",
        "target_name_ru": "Инвестиции в основной капитал на душу населения из regions_collection",
        "block": "Инвестиции",
        "selection_mode": "keyword_search",
        "shortlist_file": "01_investments.csv",
        "must_include": ["инвестиции", "основной капитал", "душу"],
        "prefer_include": ["населения", "руб"],
        "exclude": ["индекс"],
        "required": False,
        "comment": "Альтернативный источник для 2024 года, если найден.",
    },

    # =========================
    # economy
    # =========================
    {
        "target_variable": "grp_pc",
        "target_name_ru": "ВРП на душу населения, руб.",
        "block": "Экономика",
        "selection_mode": "emiss_file",
        "source_file": "emiss_61483_grp_pc.csv",
        "indicator_code": "61483",
        "required": True,
        "comment": "ЕМИСС-файл есть, но по проверке содержит 2018–2023 без 2024.",
    },
    {
        "target_variable": "grp_pc_alt_regions",
        "target_name_ru": "ВРП на душу населения из regions_collection",
        "block": "Экономика",
        "selection_mode": "keyword_search",
        "shortlist_file": "02_economy.csv",
        "must_include": ["валовой региональный продукт", "душу"],
        "prefer_include": ["руб"],
        "exclude": [],
        "required": False,
        "comment": "Нужен для проверки 2024 года или замены ЕМИСС.",
    },
    {
        "target_variable": "grp_total",
        "target_name_ru": "ВРП общий",
        "block": "Экономика",
        "selection_mode": "keyword_search",
        "shortlist_file": "02_economy.csv",
        "must_include": ["валовой региональный продукт"],
        "prefer_include": ["миллионов", "всего"],
        "exclude": ["душу населения"],
        "required": False,
        "comment": "Если нет ВРП на душу, можно считать grp_pc = grp_total / population_total.",
    },
    {
        "target_variable": "median_wage",
        "target_name_ru": "Медианная заработная плата работников организаций без субъектов малого предпринимательства, руб.",
        "block": "Экономика",
        "selection_mode": "keyword_search",
        "shortlist_file": "02_economy.csv",
        "must_include": ["медиан"],
        "prefer_include": ["заработная плата", "работников", "организаций"],
        "exclude": ["среднемесячная", "средняя"],
        "required": True,
        "comment": "Если точной медианной зарплаты нет, среднюю зарплату НЕ подставляем.",
    },
    {
        "target_variable": "living_wage",
        "target_name_ru": "Величина прожиточного минимума, руб. в месяц",
        "block": "Экономика",
        "selection_mode": "keyword_search",
        "shortlist_file": "02_economy.csv",
        "must_include": ["прожиточ"],
        "prefer_include": ["минимум", "руб"],
        "exclude": [],
        "required": True,
        "comment": "Нужна для отношения median_wage / living_wage.",
    },
    {
        "target_variable": "wage_living_ratio",
        "target_name_ru": "Отношение медианной зарплаты к прожиточному минимуму",
        "block": "Экономика",
        "selection_mode": "calculated",
        "required": False,
        "formula": "median_wage / living_wage",
        "comment": "Считается только если есть median_wage и living_wage.",
    },

    # =========================
    # youth
    # =========================
    {
        "target_variable": "population_total",
        "target_name_ru": "Общая численность населения",
        "block": "Молодежь / население",
        "selection_mode": "exact_code",
        "shortlist_file": "03_youth.csv",
        "indicator_code": "Y477010003",
        "must_include": ["население субъектов российской федерации на 1 января"],
        "required": True,
        "comment": "В источнике может быть в тыс. человек; при сборке панели умножаем на 1000.",
    },
    {
        "target_variable": "youth_pop_15_34",
        "target_name_ru": "Численность молодежи 15–34 лет",
        "block": "Молодежь / население",
        "selection_mode": "keyword_search",
        "shortlist_file": "03_youth.csv",
        "must_include": ["возраст"],
        "prefer_include": ["15", "19", "20", "24", "25", "29", "30", "34"],
        "exclude": ["средний возраст"],
        "required": True,
        "comment": "Нужны возрастные группы 15–19, 20–24, 25–29, 30–34. Если их нет — пишем нет данных.",
    },
    {
        "target_variable": "youth_labor_force_15_34",
        "target_name_ru": "Рабочая сила молодежи 15–34 лет",
        "block": "Молодежь",
        "selection_mode": "emiss_file",
        "source_file": "emiss_34061_labor_force_age.csv",
        "indicator_code": "34061",
        "required": True,
        "comment": "Сумма возрастов 15–19, 20–24, 25–29, 30–34. По терминалу есть 2024.",
    },
    {
        "target_variable": "youth_unemployed_15_34",
        "target_name_ru": "Безработные 15–34 лет",
        "block": "Молодежь",
        "selection_mode": "emiss_file",
        "source_file": "emiss_33414_unemployed_ilo_age.csv",
        "indicator_code": "33414",
        "required": True,
        "comment": "Сумма возрастов 15–19, 20–24, 25–29, 30–34. По терминалу есть 2024.",
    },
    {
        "target_variable": "youth_employed_15_34",
        "target_name_ru": "Занятые 15–34 лет",
        "block": "Молодежь",
        "selection_mode": "calculated",
        "required": True,
        "formula": "youth_labor_force_15_34 - youth_unemployed_15_34",
        "comment": "Расчетный показатель.",
    },
    {
        "target_variable": "youth_unemp_rate_15_34",
        "target_name_ru": "Уровень безработицы молодежи 15–34 лет, %",
        "block": "Молодежь",
        "selection_mode": "calculated",
        "required": True,
        "formula": "youth_unemployed_15_34 / youth_labor_force_15_34 * 100",
        "comment": "Расчетный показатель.",
    },
    {
        "target_variable": "youth_emp_rate_15_34",
        "target_name_ru": "Уровень занятости молодежи 15–34 лет, %",
        "block": "Молодежь",
        "selection_mode": "calculated",
        "required": True,
        "formula": "youth_employed_15_34 / youth_pop_15_34 * 100",
        "comment": "Считается только если есть youth_pop_15_34.",
    },
    {
        "target_variable": "employment_rate_15_34_direct",
        "target_name_ru": "Уровень занятости по возрасту из ЕМИСС",
        "block": "Молодежь",
        "selection_mode": "emiss_file",
        "source_file": "emiss_60973_employment_rate_age.csv",
        "indicator_code": "60973",
        "required": False,
        "comment": "Есть 2021–2025. Использовать как проверку, не как основной источник для 2018–2020.",
    },
    {
        "target_variable": "neet_15_24",
        "target_name_ru": "Доля молодежи 15–24 лет, которая не учится, не работает и не приобретает профессиональные навыки, %",
        "block": "Молодежь",
        "selection_mode": "emiss_file",
        "source_file": "emiss_58711_neet_15_24.csv",
        "indicator_code": "58711",
        "required": True,
        "comment": "Есть 2018–2023, 2024 нет. Возраст 15–24 не совпадает с основной рамкой 15–34.",
    },

    # =========================
    # migration
    # =========================
    {
        "target_variable": "migration_arrivals",
        "target_name_ru": "Число прибывших",
        "block": "Миграция",
        "selection_mode": "keyword_search",
        "shortlist_file": "04_migration.csv",
        "must_include": ["прибывшие"],
        "prefer_include": ["всего", "total"],
        "exclude": ["азербайджан", "армения", "беларусь", "германия", "грузия", "израиль", "казахстан", "киргизия", "латвия", "литва", "молдова", "сша", "таджикистан", "туркмения", "узбекистан", "украина", "эстония", "другие"],
        "required": True,
        "comment": "Нужны прибывшие всего, а не из отдельных стран.",
    },
    {
        "target_variable": "migration_departures",
        "target_name_ru": "Число выбывших",
        "block": "Миграция",
        "selection_mode": "keyword_search",
        "shortlist_file": "04_migration.csv",
        "must_include": ["выбывшие"],
        "prefer_include": ["всего", "total"],
        "exclude": ["азербайджан", "армения", "беларусь", "германия", "грузия", "израиль", "казахстан", "киргизия", "латвия", "литва", "молдова", "сша", "таджикистан", "туркмения", "узбекистан", "украина", "эстония", "другие"],
        "required": True,
        "comment": "Нужны выбывшие всего, а не в отдельные страны.",
    },
    {
        "target_variable": "migration_balance",
        "target_name_ru": "Миграционный прирост / сальдо",
        "block": "Миграция",
        "selection_mode": "calculated",
        "required": True,
        "formula": "migration_arrivals - migration_departures",
        "comment": "Расчетный показатель.",
    },
    {
        "target_variable": "migration_rate",
        "target_name_ru": "Коэффициент миграционного прироста на 10 000 человек населения",
        "block": "Миграция",
        "selection_mode": "calculated",
        "required": True,
        "formula": "migration_balance / population_total * 10000",
        "comment": "Расчетный показатель.",
    },

    # =========================
    # innovation
    # =========================
    {
        "target_variable": "innov_activity",
        "target_name_ru": "Уровень инновационной активности организаций, %",
        "block": "Инновации",
        "selection_mode": "exact_code",
        "shortlist_file": "05_innovation.csv",
        "indicator_code": "Y477110143",
        "required": True,
        "comment": "Есть в data_18_socio_economic.",
    },
    {
        "target_variable": "innov_goods_share",
        "target_name_ru": "Удельный вес инновационных товаров, работ, услуг, %",
        "block": "Инновации",
        "selection_mode": "exact_code",
        "shortlist_file": "05_innovation.csv",
        "indicator_code": "Y477110235",
        "required": True,
        "comment": "Есть в data_18_socio_economic.",
    },
    {
        "target_variable": "innov_cost_share",
        "target_name_ru": "Удельный вес затрат на инновационную деятельность, %",
        "block": "Инновации",
        "selection_mode": "exact_code",
        "shortlist_file": "05_innovation.csv",
        "indicator_code": "Y477110101",
        "required": True,
        "comment": "Есть в data_18_socio_economic.",
    },
    {
        "target_variable": "rd_orgs",
        "target_name_ru": "Организации, выполнявшие исследования и разработки, ед.",
        "block": "Инновации",
        "selection_mode": "exact_code",
        "shortlist_file": "05_innovation.csv",
        "indicator_code": "Y477110259",
        "required": True,
        "comment": "Есть в data_18_socio_economic.",
    },
    {
        "target_variable": "researchers_total",
        "target_name_ru": "Численность исследователей, всего",
        "block": "Инновации",
        "selection_mode": "exact_code",
        "shortlist_file": "06_education_science.csv",
        "indicator_code": "Y477110473",
        "required": False,
        "comment": "Это исследователи всего, не 15–34.",
    },
    {
        "target_variable": "researchers_15_34",
        "target_name_ru": "Численность исследователей 15–34 лет",
        "block": "Инновации",
        "selection_mode": "keyword_search",
        "shortlist_file": "06_education_science.csv",
        "must_include": ["исследовател", "возраст"],
        "prefer_include": ["до 29", "30", "34", "15", "молод"],
        "exclude": ["с учеными степенями"],
        "required": True,
        "comment": "Если нет возрастного разреза исследователей, пишем нет данных.",
    },
    {
        "target_variable": "innov_index",
        "target_name_ru": "Индекс инновационной среды",
        "block": "Инновации",
        "selection_mode": "calculated",
        "required": True,
        "formula": "mean(minmax(innov_activity), minmax(innov_goods_share), minmax(innov_cost_share), minmax(rd_orgs_per_100k), ...)",
        "comment": "Считается из найденных компонентов. Отсутствующие компоненты не подставляем.",
    },

    # =========================
    # education
    # =========================
    {
        "target_variable": "graduates_bsm",
        "target_name_ru": "Выпуск бакалавров, специалистов, магистров, чел.",
        "block": "Образование",
        "selection_mode": "keyword_search",
        "shortlist_file": "06_education_science.csv",
        "must_include": ["выпуск"],
        "prefer_include": ["бакалавр", "специалист", "магистр"],
        "exclude": [],
        "required": True,
        "comment": "Если нет — пишем нет данных.",
    },
    {
        "target_variable": "postgraduate_count",
        "target_name_ru": "Численность аспирантов, чел.",
        "block": "Образование",
        "selection_mode": "keyword_search",
        "shortlist_file": "06_education_science.csv",
        "must_include": ["аспирант"],
        "prefer_include": ["численность"],
        "exclude": [],
        "required": True,
        "comment": "Если нет — пишем нет данных.",
    },
    {
        "target_variable": "doctoral_count",
        "target_name_ru": "Численность докторантов, чел.",
        "block": "Образование",
        "selection_mode": "keyword_search",
        "shortlist_file": "06_education_science.csv",
        "must_include": ["докторант"],
        "prefer_include": ["численность"],
        "exclude": [],
        "required": True,
        "comment": "Если нет — пишем нет данных.",
    },
    {
        "target_variable": "postgrad_doctoral_count",
        "target_name_ru": "Численность аспирантов и докторантов, чел.",
        "block": "Образование",
        "selection_mode": "calculated",
        "required": True,
        "formula": "postgraduate_count + doctoral_count",
        "comment": "Считается только из найденных источников.",
    },
    {
        "target_variable": "educ_index",
        "target_name_ru": "Индекс образовательного потенциала",
        "block": "Образование",
        "selection_mode": "calculated",
        "required": True,
        "formula": "mean(minmax(graduates_bsm_per_10k_youth), minmax(postgrad_doctoral_per_100k), ...)",
        "comment": "Считается только из найденных компонентов.",
    },
]


def load_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()

    try:
        return pd.read_csv(path, encoding="utf-8-sig")
    except Exception:
        return pd.read_csv(path, encoding="utf-8")


def normalize_text(value: object) -> str:
    if pd.isna(value):
        return ""
    return str(value).lower().replace("ё", "е")


def row_text(df: pd.DataFrame) -> pd.Series:
    cols = [
        "source_file",
        "section",
        "indicator_code",
        "indicator_name",
        "subsection",
        "indicator_unit",
        "source",
        "version_date",
    ]

    for col in cols:
        if col not in df.columns:
            df[col] = ""

    text = pd.Series("", index=df.index)

    for col in cols:
        text = text + " " + df[col].fillna("").astype(str)

    return text.str.lower().str.replace("ё", "е", regex=False)


def contains_all(text: pd.Series, keywords: list[str]) -> pd.Series:
    mask = pd.Series(True, index=text.index)

    for keyword in keywords:
        mask = mask & text.str.contains(normalize_text(keyword), regex=False, na=False)

    return mask


def contains_any(text: pd.Series, keywords: list[str]) -> pd.Series:
    if not keywords:
        return pd.Series(False, index=text.index)

    mask = pd.Series(False, index=text.index)

    for keyword in keywords:
        mask = mask | text.str.contains(normalize_text(keyword), regex=False, na=False)

    return mask


def contains_none(text: pd.Series, keywords: list[str]) -> pd.Series:
    if not keywords:
        return pd.Series(True, index=text.index)

    mask = pd.Series(True, index=text.index)

    for keyword in keywords:
        mask = mask & ~text.str.contains(normalize_text(keyword), regex=False, na=False)

    return mask


def score_candidates(df: pd.DataFrame, spec: dict) -> pd.DataFrame:
    if df.empty:
        return df

    df = df.copy()
    text = row_text(df)

    must_include = spec.get("must_include", [])
    prefer_include = spec.get("prefer_include", [])
    exclude = spec.get("exclude", [])

    mask = contains_all(text, must_include) & contains_none(text, exclude)

    result = df[mask].copy()

    if result.empty:
        return result

    result_text = row_text(result)
    result["match_score"] = 0

    # must_include — базовый вес
    result["match_score"] += len(must_include) * 10

    # prefer_include — повышает рейтинг, но не обязателен
    for keyword in prefer_include:
        result["match_score"] += result_text.str.contains(
            normalize_text(keyword),
            regex=False,
            na=False,
        ).astype(int) * 3

    # штраф за слишком общие/нежелательные строки
    bad_words = ["в том числе", "отдельные страны", "структура", "средний возраст"]
    for bad in bad_words:
        result["match_score"] -= result_text.str.contains(
            normalize_text(bad),
            regex=False,
            na=False,
        ).astype(int) * 2

    result = result.sort_values("match_score", ascending=False)
    return result


def select_for_spec(spec: dict) -> tuple[pd.DataFrame, str]:
    mode = spec.get("selection_mode")

    if mode in ["derived", "calculated"]:
        return pd.DataFrame(), mode

    if mode == "emiss_file":
        source_file = spec.get("source_file", "")
        path = ROOT / "data" / "raw" / "emiss" / source_file

        if path.exists():
            return pd.DataFrame([{
                "source_file": source_file,
                "section": "EMISS",
                "indicator_code": spec.get("indicator_code", ""),
                "indicator_name": spec.get("target_name_ru", ""),
                "subsection": "",
                "indicator_unit": "",
                "source": "data/raw/emiss",
                "version_date": "",
                "match_score": 100,
            }]), "ok"

        return pd.DataFrame(), "missing"

    shortlist_file = spec.get("shortlist_file")
    shortlist_path = SHORTLIST_DIR / shortlist_file if shortlist_file else CATALOG_PATH

    df = load_csv(shortlist_path)

    if df.empty:
        return pd.DataFrame(), "missing"

    if mode == "exact_code":
        code = spec.get("indicator_code")

        # Сначала ищем в указанном shortlist
        result = df[df["indicator_code"].astype(str) == str(code)].copy()

        if result.empty and CATALOG_PATH.exists():
            full_catalog = load_csv(CATALOG_PATH)
            if not full_catalog.empty and "indicator_code" in full_catalog.columns:
                result = full_catalog[
                    full_catalog["indicator_code"].astype(str) == str(code)
                    ].copy()

        if result.empty:
            return pd.DataFrame(), "missing"

        result["match_score"] = 100
        return result, "ok"

    if mode == "keyword_search":
        result = score_candidates(df, spec)

        if result.empty:
            return pd.DataFrame(), "missing"

        return result, "ok"

    return pd.DataFrame(), "missing"


def main():
    map_rows = []
    candidate_rows = []

    for spec in REQUIRED_INDICATORS:
        candidates, status = select_for_spec(spec)

        top = candidates.head(1).copy()

        if status in ["derived", "calculated"]:
            selected_status = status
            source_file = ""
            indicator_code = ""
            indicator_name = ""
            subsection = ""
            unit = ""
            match_score = ""
            candidates_count = ""
        elif top.empty:
            selected_status = "missing"
            source_file = ""
            indicator_code = ""
            indicator_name = ""
            subsection = ""
            unit = ""
            match_score = ""
            candidates_count = 0
        else:
            selected_status = "ok"
            row = top.iloc[0]
            source_file = row.get("source_file", "")
            indicator_code = row.get("indicator_code", "")
            indicator_name = row.get("indicator_name", "")
            subsection = row.get("subsection", "")
            unit = row.get("indicator_unit", "")
            match_score = row.get("match_score", "")
            candidates_count = len(candidates)

            all_candidates = candidates.copy()
            all_candidates.insert(0, "target_variable", spec["target_variable"])
            all_candidates.insert(1, "target_name_ru", spec["target_name_ru"])
            all_candidates.insert(2, "selected_rank", range(1, len(all_candidates) + 1))
            candidate_rows.append(all_candidates)

        map_rows.append({
            "target_variable": spec["target_variable"],
            "target_name_ru": spec["target_name_ru"],
            "block": spec.get("block", ""),
            "required": spec.get("required", False),
            "selection_mode": spec.get("selection_mode", ""),
            "status": selected_status,
            "source_file": source_file,
            "indicator_code": indicator_code,
            "indicator_name": indicator_name,
            "subsection": subsection,
            "indicator_unit": unit,
            "match_score": match_score,
            "candidates_count": candidates_count,
            "formula": spec.get("formula", ""),
            "comment": spec.get("comment", ""),
        })

    target_map = pd.DataFrame(map_rows)

    # Файл-карта: что нашли, что не нашли, что считаем
    target_map.to_csv(OUTPUT_MAP, index=False, encoding="utf-8-sig")

    # Полный список кандидатов по каждому показателю
    if candidate_rows:
        all_candidates = pd.concat(candidate_rows, ignore_index=True)
    else:
        all_candidates = pd.DataFrame()

    all_candidates.to_csv(OUTPUT_CANDIDATES, index=False, encoding="utf-8-sig")

    # Отчет качества
    quality = target_map[[
        "target_variable",
        "target_name_ru",
        "block",
        "required",
        "status",
        "source_file",
        "indicator_code",
        "candidates_count",
        "comment",
    ]].copy()

    quality["quality_issue"] = ""

    quality.loc[
        (quality["required"] == True) & (quality["status"] == "missing"),
        "quality_issue"
    ] = "Нет данных для обязательного показателя"

    quality.loc[
        quality["status"] == "calculated",
        "quality_issue"
    ] = "Расчетный показатель"

    quality.loc[
        quality["status"] == "derived",
        "quality_issue"
    ] = "Технический идентификатор"

    quality.to_csv(OUTPUT_QUALITY, index=False, encoding="utf-8-sig")

    print("=" * 120)
    print(f"Saved target map: {OUTPUT_MAP}")
    print(f"Saved all candidates: {OUTPUT_CANDIDATES}")
    print(f"Saved quality report: {OUTPUT_QUALITY}")

    print("=" * 120)
    print("Status summary:")
    print(target_map["status"].value_counts(dropna=False).to_string())

    print("=" * 120)
    print("Missing required indicators:")
    missing_required = target_map[
        (target_map["required"] == True)
        & (target_map["status"] == "missing")
    ]

    if missing_required.empty:
        print("No missing required indicators.")
    else:
        print(missing_required[[
            "target_variable",
            "target_name_ru",
            "block",
            "comment",
        ]].to_string(index=False))


if __name__ == "__main__":
    main()