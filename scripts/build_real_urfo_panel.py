from pathlib import Path
import re
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

RAW_TOCHNO = ROOT / "data" / "raw" / "tochno_regions_collection_urfo_2018_2024"
RAW_EMISS = ROOT / "data" / "raw" / "emiss"

OUT_PANEL = ROOT / "data" / "processed" / "urfo_panel.csv"
OUT_QUALITY = ROOT / "data" / "processed" / "urfo_panel_quality.csv"
OUT_SOURCES = ROOT / "data" / "processed" / "urfo_panel_sources.csv"

OUT_PANEL.parent.mkdir(parents=True, exist_ok=True)

YEARS = list(range(2018, 2025))

REGION_PATTERNS = {
    "Курганская область": ["Курганская область"],
    "Свердловская область": ["Свердловская область"],
    "Тюменская область": [
        "Тюменская область",
        "Тюменская область без автономных округов",
        "Тюменская область (без автономных округов)",
    ],
    "Челябинская область": ["Челябинская область"],
    "Ханты-Мансийский автономный округ — Югра": [
        "Ханты-Мансийский автономный округ",
        "Ханты-Мансийский автономный округ - Югра",
        "Ханты-Мансийский автономный округ — Югра",
        "ХМАО",
    ],
    "Ямало-Ненецкий автономный округ": [
        "Ямало-Ненецкий автономный округ",
        "ЯНАО",
    ],
}

REGION_CODES = {
    "Курганская область": "KURG",
    "Свердловская область": "SVER",
    "Тюменская область": "TYUM",
    "Челябинская область": "CHEL",
    "Ханты-Мансийский автономный округ — Югра": "KHMAO",
    "Ямало-Ненецкий автономный округ": "YANAO",
}


def normalize_text(value) -> str:
    if pd.isna(value):
        return ""

    text = str(value).lower()
    text = text.replace("ё", "е")
    text = text.replace("—", "-")
    text = text.replace("–", "-")
    text = text.replace("‒", "-")
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text).strip()

    return text

def make_full_text(df: pd.DataFrame) -> pd.Series:
    """
    Safely joins all row values into normalized text.

    We do not use df.astype(str).agg(" ".join, axis=1),
    because on some pandas/pyarrow combinations it can still pass floats to join().
    """
    safe_df = df.copy()

    for col in safe_df.columns:
        safe_df[col] = safe_df[col].fillna("").map(lambda value: str(value))

    return safe_df.apply(lambda row: normalize_text(" ".join(row.values)), axis=1)

def detect_region(value) -> str | None:
    text = normalize_text(value)

    # Сначала самые специфичные автономные округа.
    if (
        "ханты-мансийский автономный округ" in text
        or "ханты мансийский автономный округ" in text
        or "югра" in text
        or "хмао" in text
        or "71100000000" in text
    ):
        return "Ханты-Мансийский автономный округ — Югра"

    if (
        "ямало-ненецкий автономный округ" in text
        or "ямало ненецкий автономный округ" in text
        or "янао" in text
        or "71140000000" in text
    ):
        return "Ямало-Ненецкий автономный округ"

    if "курганская область" in text or "37000000000" in text:
        return "Курганская область"

    if "свердловская область" in text or "65000000000" in text:
        return "Свердловская область"

    if "челябинская область" in text or "75000000000" in text:
        return "Челябинская область"

    # Тюменскую область определяем после ХМАО/ЯНАО.
    # Предпочтительно использовать строку "кроме автономных округов", если она есть.
    if (
        "тюменская область" in text
        or "71000000000" in text
        or "71001000000" in text
    ):
        return "Тюменская область"

    return None


def read_csv_auto(path: Path, nrows=None) -> pd.DataFrame:
    """
    Robust CSV reader.

    Important:
    Some EMISS files are comma-separated, while Tochnost files are semicolon-separated.
    If pandas reads a comma-separated file with sep=';', it does not fail,
    but creates one huge column. We detect this and retry.
    """
    attempts = [
        ("utf-8-sig", ","),
        ("utf-8", ","),
        ("cp1251", ","),
        ("utf-8-sig", ";"),
        ("utf-8", ";"),
        ("cp1251", ";"),
    ]

    last_error = None

    for encoding, sep in attempts:
        try:
            df = pd.read_csv(
                path,
                encoding=encoding,
                sep=sep,
                nrows=nrows,
                low_memory=False,
            )

            # Bad parse: one huge column with commas inside the header.
            if len(df.columns) == 1 and "," in str(df.columns[0]):
                continue

            return df

        except Exception as exc:
            last_error = exc
            continue

    try:
        df = pd.read_csv(
            path,
            encoding="utf-8-sig",
            sep=None,
            engine="python",
            nrows=nrows,
            low_memory=False,
        )
        return df
    except Exception as exc:
        raise ValueError(f"Could not read CSV: {path}. Last error: {last_error or exc}")


def read_tochno(file_name: str) -> pd.DataFrame:
    path = RAW_TOCHNO / file_name

    if not path.exists():
        print(f"WARNING: file not found: {path}")
        return pd.DataFrame()

    df = pd.read_csv(path, encoding="utf-8-sig", low_memory=False)

    if "region_name" not in df.columns:
        df["region_name"] = df["object_name"].apply(detect_region)

    df = df[df["region_name"].notna()].copy()
    df["region_code"] = df["region_name"].map(REGION_CODES)
    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")
    df["indicator_value"] = pd.to_numeric(df["indicator_value"], errors="coerce")

    return df


def extract_tochno_indicator(
    file_name: str,
    indicator_code: str,
    target_col: str,
    subsection_contains: str | None = None,
    multiplier: float = 1.0,
) -> tuple[pd.DataFrame, dict]:
    df = read_tochno(file_name)

    source_info = {
        "target_variable": target_col,
        "source_file": file_name,
        "indicator_code": indicator_code,
        "subsection_filter": subsection_contains or "",
        "status": "missing",
        "comment": "",
    }

    if df.empty:
        source_info["comment"] = "source file empty or not found"
        return pd.DataFrame(), source_info

    part = df[df["indicator_code"].astype(str) == str(indicator_code)].copy()

    if subsection_contains:
        part = part[
            part["subsection"]
            .fillna("")
            .astype(str)
            .str.lower()
            .str.replace("ё", "е", regex=False)
            .str.contains(normalize_text(subsection_contains), regex=False, na=False)
        ].copy()

    if part.empty:
        source_info["comment"] = "indicator not found"
        return pd.DataFrame(), source_info

    out = (
        part.groupby(["region_code", "region_name", "year"], as_index=False)["indicator_value"]
        .mean()
        .rename(columns={"indicator_value": target_col})
    )

    out[target_col] = out[target_col] * multiplier

    source_info["status"] = "ok"
    source_info["comment"] = f"rows={len(out)}; years={sorted(out['year'].dropna().astype(int).unique())}"

    return out, source_info


def extract_emiss_wide(
    file_name: str,
    target_col: str,
    age_groups: list[str] | None = None,
    multiplier: float = 1.0,
    extra_filter_keywords: list[str] | None = None,
) -> tuple[pd.DataFrame, dict]:
    path = RAW_EMISS / file_name

    source_info = {
        "target_variable": target_col,
        "source_file": file_name,
        "indicator_code": "",
        "subsection_filter": ", ".join(age_groups or []),
        "status": "missing",
        "comment": "",
    }

    if not path.exists():
        source_info["comment"] = "file not found"
        return pd.DataFrame(), source_info

    df = read_csv_auto(path)

    year_cols = [
        col for col in df.columns
        if str(col).strip().isdigit() and 2010 <= int(str(col).strip()) <= 2025
    ]

    if not year_cols:
        source_info["comment"] = f"no year columns; columns={list(df.columns)}"
        return pd.DataFrame(), source_info

    region_col = None
    age_col = None
    period_col = None

    for col in df.columns:
        col_text = normalize_text(col)

        if "окато" in col_text or "административно-территориального" in col_text:
            region_col = col

        if "возраст" in col_text:
            age_col = col

        if "период" in col_text:
            period_col = col

    if region_col is None:
        source_info["comment"] = f"region column not found; columns={list(df.columns)}"
        return pd.DataFrame(), source_info

    df["region_name"] = df[region_col].apply(detect_region)
    df = df[df["region_name"].notna()].copy()
    df["region_code"] = df["region_name"].map(REGION_CODES)

    # Для квартальных/месячных ЕМИСС-файлов берём только годовое значение.
    if period_col is not None:
        period_text = df[period_col].fillna("").astype(str).apply(normalize_text)

        annual_mask = (
            period_text.str.contains("значение показателя за год", regex=False, na=False)
            | period_text.str.contains("за год", regex=False, na=False)
            | period_text.str.contains("год", regex=False, na=False)
        )

        if annual_mask.any():
            df = df[annual_mask].copy()

    if extra_filter_keywords:
        full_text = make_full_text(df)
        mask = pd.Series(True, index=df.index)

        for keyword in extra_filter_keywords:
            mask = mask & full_text.str.contains(normalize_text(keyword), regex=False, na=False)

        df = df[mask].copy()

    if age_groups:
        full_text = make_full_text(df)

        age_regexes = [
            r"15\s*[-]\s*19",
            r"20\s*[-]\s*24",
            r"25\s*[-]\s*29",
            r"30\s*[-]\s*34",
            r"15\s*до\s*19",
            r"20\s*до\s*24",
            r"25\s*до\s*29",
            r"30\s*до\s*34",
        ]

        mask = pd.Series(False, index=df.index)

        for pattern in age_regexes:
            mask = mask | full_text.str.contains(pattern, regex=True, na=False)

        df = df[mask].copy()

    if df.empty:
        source_info["comment"] = "no rows after region/period/age filters"
        return pd.DataFrame(), source_info

    long = df.melt(
        id_vars=["region_code", "region_name"],
        value_vars=year_cols,
        var_name="year",
        value_name="value",
    )

    long["year"] = pd.to_numeric(long["year"], errors="coerce").astype("Int64")

    long["value"] = (
        long["value"]
        .astype(str)
        .str.replace("\u00a0", "", regex=False)
        .str.replace(" ", "", regex=False)
        .str.replace(",", ".", regex=False)
    )

    long["value"] = pd.to_numeric(long["value"], errors="coerce") * multiplier

    out = (
        long[long["year"].isin(YEARS)]
        .groupby(["region_code", "region_name", "year"], as_index=False)["value"]
        .sum(min_count=1)
        .rename(columns={"value": target_col})
    )

    # Убираем полностью пустые строки.
    out = out[out[target_col].notna()].copy()

    if out.empty:
        source_info["comment"] = "empty output after year filter"
        return pd.DataFrame(), source_info

    source_info["status"] = "ok"
    source_info["comment"] = (
        f"rows={len(out)}; "
        f"years={sorted(out['year'].dropna().astype(int).unique())}; "
        f"regions={sorted(out['region_name'].dropna().unique())}"
    )

    return out, source_info


def try_extract_youth_population_15_34() -> tuple[pd.DataFrame, dict]:
    """
    Пытаемся найти численность населения по возрасту 15–34 в data_women_men.
    Если точного возрастного разреза нет — вернем missing.
    """
    df = read_tochno("data_women_men_urfo_2018_2024.csv")

    source_info = {
        "target_variable": "youth_pop_15_34",
        "source_file": "data_women_men_urfo_2018_2024.csv",
        "indicator_code": "",
        "subsection_filter": "15–19, 20–24, 25–29, 30–34",
        "status": "missing",
        "comment": "",
    }

    if df.empty:
        source_info["comment"] = "source file empty or not found"
        return pd.DataFrame(), source_info

    text = (
        df["indicator_name"].fillna("").astype(str) + " " +
        df["subsection"].fillna("").astype(str) + " " +
        df["indicator_unit"].fillna("").astype(str)
    ).str.lower().str.replace("ё", "е", regex=False)

    # Ищем только строки, похожие на численность населения по возрасту, а не проценты/средний возраст.
    base_mask = (
        text.str.contains("числен", regex=False, na=False)
        | text.str.contains("населен", regex=False, na=False)
    )

    bad_mask = (
        text.str.contains("средний возраст", regex=False, na=False)
        | text.str.contains("процент", regex=False, na=False)
        | text.str.contains("уровень", regex=False, na=False)
    )

    age_patterns = [
        "15", "19",
        "20", "24",
        "25", "29",
        "30", "34",
    ]

    age_mask = pd.Series(False, index=df.index)

    for pattern in age_patterns:
        age_mask = age_mask | text.str.contains(pattern, regex=False, na=False)

    part = df[base_mask & age_mask & ~bad_mask].copy()

    if part.empty:
        source_info["comment"] = "age population rows not found"
        return pd.DataFrame(), source_info

    # Более строгий фильтр по возрастным группам.
    age_group_mask = pd.Series(False, index=part.index)
    for pattern in ["15-19", "15‒19", "15–19", "20-24", "20‒24", "20–24", "25-29", "25‒29", "25–29", "30-34", "30‒34", "30–34"]:
        age_group_mask = age_group_mask | (
            part["subsection"].fillna("").astype(str).str.contains(pattern, regex=False, na=False)
            | part["indicator_name"].fillna("").astype(str).str.contains(pattern, regex=False, na=False)
        )

    part = part[age_group_mask].copy()

    if part.empty:
        source_info["comment"] = "exact age groups 15-19, 20-24, 25-29, 30-34 not found"
        return pd.DataFrame(), source_info

    # Если единица — тыс. человек, переводим в человек.
    unit_text = part["indicator_unit"].fillna("").astype(str).str.lower()
    multiplier = np.where(unit_text.str.contains("тысяч", regex=False, na=False), 1000, 1)
    part["value_persons"] = part["indicator_value"] * multiplier

    out = (
        part.groupby(["region_code", "region_name", "year"], as_index=False)["value_persons"]
        .sum()
        .rename(columns={"value_persons": "youth_pop_15_34"})
    )

    source_info["status"] = "ok"
    source_info["comment"] = f"rows={len(out)}; years={sorted(out['year'].dropna().astype(int).unique())}"

    return out, source_info


def merge_panel(base: pd.DataFrame, part: pd.DataFrame) -> pd.DataFrame:
    if part.empty:
        return base

    return base.merge(part, on=["region_code", "region_name", "year"], how="left")


def minmax(series: pd.Series) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce")
    mn = s.min(skipna=True)
    mx = s.max(skipna=True)

    if pd.isna(mn) or pd.isna(mx) or mx == mn:
        return pd.Series(np.nan, index=series.index)

    return (s - mn) / (mx - mn)


def add_index_2018(df: pd.DataFrame, value_col: str, index_col: str) -> pd.DataFrame:
    if value_col not in df.columns:
        df[index_col] = np.nan
        return df

    base = (
        df[df["year"] == 2018][["region_code", value_col]]
        .rename(columns={value_col: "base_value"})
    )

    df = df.merge(base, on="region_code", how="left")
    df[index_col] = df[value_col] / df["base_value"] * 100
    df.drop(columns=["base_value"], inplace=True)

    return df


def add_lag(df: pd.DataFrame, col: str, lag_col: str) -> pd.DataFrame:
    if col not in df.columns:
        df[lag_col] = np.nan
        return df

    df = df.sort_values(["region_code", "year"]).copy()
    df[lag_col] = df.groupby("region_code")[col].shift(1)
    return df


def main():
    sources = []

    # Базовая панель 6 регионов × 2018–2024
    base_rows = []
    for region_name, region_code in REGION_CODES.items():
        for year in YEARS:
            base_rows.append({
                "region_code": region_code,
                "region_name": region_name,
                "year": year,
            })

    panel = pd.DataFrame(base_rows)

    # =========================
    # Tochno / regions_collection
    # =========================

    tochno_specs = [
        # Инвестиции
        ("data_investments_urfo_2018_2024.csv", "Y477050016", "inv_total_mln_rub", "Всего", 1.0),
        ("data_socio_economic_urfo_2018_2024.csv", "Y477110108", "inv_pc", None, 1.0),

        # Экономика
        ("data_socio_economic_urfo_2018_2024.csv", "Y477110006", "grp_pc", None, 1.0),
        ("data_socio_economic_urfo_2018_2024.csv", "Y477110208", "median_wage", None, 1.0),

        # Население
        ("data_demography_urfo_2018_2024.csv", "Y477010003", "population_total", None, 1000.0),

        # Инновации
        ("data_18_socio_economic_urfo_2018_2024.csv", "Y477110143", "innov_activity", None, 1.0),
        ("data_socio_economic_urfo_2018_2024.csv", "Y477110235", "innov_goods_share", None, 1.0),
        ("data_18_socio_economic_urfo_2018_2024.csv", "Y477110101", "innov_cost_share", None, 1.0),
        ("data_18_socio_economic_urfo_2018_2024.csv", "Y477110259", "rd_orgs", None, 1.0),
        ("data_18_socio_economic_urfo_2018_2024.csv", "Y477110473", "researchers_total", None, 1.0),

        # Образование
        ("data_socio_economic_urfo_2018_2024.csv", "Y477110054", "graduates_bsm_thousand", None, 1.0),
        ("data_socio_economic_urfo_2018_2024.csv", "Y477110436", "postgraduate_count", None, 1.0),
        ("data_socio_economic_urfo_2018_2024.csv", "Y477110447", "doctoral_count", None, 1.0),
    ]

    for file_name, code, target_col, subsection, multiplier in tochno_specs:
        part, src = extract_tochno_indicator(
            file_name=file_name,
            indicator_code=code,
            target_col=target_col,
            subsection_contains=subsection,
            multiplier=multiplier,
        )
        panel = merge_panel(panel, part)
        sources.append(src)

    # Общий объем инвестиций в тыс. руб.
    if "inv_total_mln_rub" in panel.columns:
        panel["inv_total_thousand_rub"] = panel["inv_total_mln_rub"] * 1000
    else:
        panel["inv_total_thousand_rub"] = np.nan

    # Выпускники: источник в тыс. человек
    if "graduates_bsm_thousand" in panel.columns:
        panel["graduates_bsm"] = panel["graduates_bsm_thousand"] * 1000
    else:
        panel["graduates_bsm"] = np.nan

    # =========================
    # Youth population 15–34
    # =========================
    youth_pop, src = try_extract_youth_population_15_34()
    panel = merge_panel(panel, youth_pop)
    sources.append(src)

    # =========================
    # EMISS age data
    # =========================
    age_groups = [
        "15‒19", "15-19", "15–19",
        "20‒24", "20-24", "20–24",
        "25‒29", "25-29", "25–29",
        "30‒34", "30-34", "30–34",
    ]

    labor_force, src = extract_emiss_wide(
        file_name="emiss_34061_labor_force_age.csv",
        target_col="youth_labor_force_15_34",
        age_groups=age_groups,
        multiplier=1000.0,
    )
    panel = merge_panel(panel, labor_force)
    sources.append(src)

    unemployed, src = extract_emiss_wide(
        file_name="emiss_33414_unemployed_ilo_age.csv",
        target_col="youth_unemployed_15_34",
        age_groups=age_groups,
        multiplier=1000.0,
    )
    panel = merge_panel(panel, unemployed)
    sources.append(src)

    # NEET 15–24:
    # Скачанный файл содержит только Российскую Федерацию, без регионов УрФО.
    # Поэтому в региональную панель не подставляем федеральное значение.
    panel["neet_15_24"] = np.nan
    sources.append({
        "target_variable": "neet_15_24",
        "source_file": "emiss_58711_neet_15_24.csv",
        "indicator_code": "58711",
        "subsection_filter": "",
        "status": "missing",
        "comment": "Downloaded file contains only Russian Federation rows, no UrFO regional observations. Regional panel keeps NEET as no data.",
    })

    # =========================
    # Wrong / unavailable fields are explicit NA
    # =========================
    panel["living_wage"] = np.nan
    panel["wage_living_ratio"] = np.nan

    panel["migration_arrivals"] = np.nan
    panel["migration_departures"] = np.nan
    panel["migration_balance"] = np.nan
    panel["migration_rate"] = np.nan

    panel["researchers_15_34"] = np.nan

    # =========================
    # Ensure required numeric columns exist before calculations
    # =========================
    required_numeric_columns = [
        "inv_total_mln_rub",
        "inv_total_thousand_rub",
        "inv_pc",
        "grp_pc",
        "median_wage",
        "population_total",

        "youth_pop_15_34",
        "youth_labor_force_15_34",
        "youth_unemployed_15_34",
        "youth_employed_15_34",
        "youth_unemp_rate_15_34",
        "youth_emp_rate_15_34",

        "neet_15_24",

        "living_wage",
        "wage_living_ratio",

        "migration_arrivals",
        "migration_departures",
        "migration_balance",
        "migration_rate",

        "innov_activity",
        "innov_goods_share",
        "innov_cost_share",
        "rd_orgs",
        "researchers_total",
        "researchers_15_34",

        "graduates_bsm_thousand",
        "graduates_bsm",
        "postgraduate_count",
        "doctoral_count",
        "postgrad_doctoral_count",
    ]

    for col in required_numeric_columns:
        if col not in panel.columns:
            panel[col] = np.nan

    panel = panel.replace([np.inf, -np.inf], np.nan)

    # =========================
    # Calculated youth indicators
    # =========================
    panel["youth_employed_15_34"] = (
        panel["youth_labor_force_15_34"] - panel["youth_unemployed_15_34"]
    )

    panel["youth_unemp_rate_15_34"] = (
        panel["youth_unemployed_15_34"] / panel["youth_labor_force_15_34"] * 100
    )

    if "youth_pop_15_34" in panel.columns:
        panel["youth_emp_rate_15_34"] = (
            panel["youth_employed_15_34"] / panel["youth_pop_15_34"] * 100
        )
    else:
        panel["youth_pop_15_34"] = np.nan
        panel["youth_emp_rate_15_34"] = np.nan

    # =========================
    # Relative science/education components
    # =========================
    panel["rd_orgs_per_100k"] = panel["rd_orgs"] / panel["population_total"] * 100000
    panel["postgrad_doctoral_count"] = panel["postgraduate_count"] + panel["doctoral_count"]
    panel["postgrad_doctoral_per_100k"] = (
        panel["postgrad_doctoral_count"] / panel["population_total"] * 100000
    )

    panel["graduates_bsm_per_10k_youth"] = (
        panel["graduates_bsm"] / panel["youth_pop_15_34"] * 10000
    )

    # =========================
    # Innovation index
    # =========================
    innov_components = [
        "innov_activity",
        "innov_goods_share",
        "innov_cost_share",
        "rd_orgs_per_100k",
        "researchers_total",
    ]

    for col in innov_components:
        if col in panel.columns:
            panel[f"{col}_norm"] = minmax(panel[col])

    norm_cols = [f"{col}_norm" for col in innov_components if f"{col}_norm" in panel.columns]
    panel["innov_index"] = panel[norm_cols].mean(axis=1, skipna=True)

    # =========================
    # Education index
    # =========================
    educ_components = [
        "graduates_bsm_per_10k_youth",
        "postgrad_doctoral_per_100k",
    ]

    for col in educ_components:
        if col in panel.columns:
            panel[f"{col}_norm"] = minmax(panel[col])

    educ_norm_cols = [f"{col}_norm" for col in educ_components if f"{col}_norm" in panel.columns]
    panel["educ_index"] = panel[educ_norm_cols].mean(axis=1, skipna=True)

    # =========================
    # Logs
    # =========================
    panel["ln_inv_pc"] = np.where(panel["inv_pc"] > 0, np.log(panel["inv_pc"]), np.nan)
    panel["ln_grp_pc"] = np.where(panel["grp_pc"] > 0, np.log(panel["grp_pc"]), np.nan)
    panel["ln_youth_pop_15_34"] = np.where(
        panel["youth_pop_15_34"] > 0,
        np.log(panel["youth_pop_15_34"]),
        np.nan,
    )

    # =========================
    # Indexes 2018=100
    # =========================
    panel = add_index_2018(panel, "inv_pc", "inv_pc_index")
    panel = add_index_2018(panel, "grp_pc", "grp_pc_index")
    panel = add_index_2018(panel, "median_wage", "wage_index")
    panel = add_index_2018(panel, "innov_index", "innov_index_base")

    # =========================
    # Lags
    # =========================
    panel = add_lag(panel, "ln_grp_pc", "l_ln_grp_pc")
    panel = add_lag(panel, "ln_youth_pop_15_34", "l_ln_youth_pop_15_34")
    panel = add_lag(panel, "youth_unemp_rate_15_34", "l_youth_unemp_rate_15_34")
    panel = add_lag(panel, "educ_index", "l_educ_index")
    panel = add_lag(panel, "innov_index", "l_innov_index")

    # =========================
    # Final column order
    # =========================
    final_columns = [
        "region_code",
        "region_name",
        "year",

        "inv_total_thousand_rub",
        "inv_pc",
        "grp_pc",
        "population_total",

        "youth_pop_15_34",
        "youth_labor_force_15_34",
        "youth_unemployed_15_34",
        "youth_employed_15_34",
        "youth_unemp_rate_15_34",
        "youth_emp_rate_15_34",

        "neet_15_24",

        "median_wage",
        "living_wage",
        "wage_living_ratio",

        "migration_arrivals",
        "migration_departures",
        "migration_balance",
        "migration_rate",

        "innov_activity",
        "innov_goods_share",
        "innov_cost_share",
        "rd_orgs",
        "researchers_total",
        "researchers_15_34",
        "innov_index",

        "graduates_bsm",
        "postgraduate_count",
        "doctoral_count",
        "postgrad_doctoral_count",
        "educ_index",

        "ln_inv_pc",
        "ln_grp_pc",
        "ln_youth_pop_15_34",

        "inv_pc_index",
        "grp_pc_index",
        "wage_index",
        "innov_index_base",

        "l_ln_grp_pc",
        "l_ln_youth_pop_15_34",
        "l_youth_unemp_rate_15_34",
        "l_educ_index",
        "l_innov_index",
    ]

    for col in final_columns:
        if col not in panel.columns:
            panel[col] = np.nan

    panel = panel[final_columns].sort_values(["region_name", "year"]).copy()

    panel.to_csv(OUT_PANEL, index=False, encoding="utf-8-sig")

    # =========================
    # Quality report
    # =========================
    quality_rows = []

    for col in final_columns:
        missing_count = int(panel[col].isna().sum())
        missing_share = missing_count / len(panel)

        if missing_count == 0:
            status = "ok"
        elif missing_count == len(panel):
            status = "missing"
        else:
            status = "partial"

        quality_rows.append({
            "column": col,
            "status": status,
            "missing_count": missing_count,
            "missing_share": round(missing_share, 4),
            "non_missing_count": int(panel[col].notna().sum()),
            "comment": "",
        })

    quality = pd.DataFrame(quality_rows)

    quality.loc[quality["column"] == "living_wage", "comment"] = (
        "Не найден точный показатель величины прожиточного минимума в рублях; "
        "автовыбор дал другой показатель, поэтому оставлено как нет данных."
    )

    quality.loc[quality["column"].str.startswith("migration_"), "comment"] = (
        "В автокарте найдена международная миграция, а не общие прибывшие/выбывшие; "
        "чтобы не подменять показатель, оставлено как нет данных."
    )

    quality.loc[quality["column"] == "researchers_15_34", "comment"] = (
        "Не найден возрастной разрез исследователей 15–34; общий показатель researchers_total сохранён отдельно."
    )

    quality.to_csv(OUT_QUALITY, index=False, encoding="utf-8-sig")

    sources_df = pd.DataFrame(sources)
    sources_df.to_csv(OUT_SOURCES, index=False, encoding="utf-8-sig")

    print("=" * 120)
    print(f"Saved panel: {OUT_PANEL}")
    print(f"Rows: {len(panel):,}")
    print(f"Columns: {len(panel.columns):,}")
    print(f"Saved quality: {OUT_QUALITY}")
    print(f"Saved sources: {OUT_SOURCES}")

    print("=" * 120)
    print("Quality summary:")
    print(quality["status"].value_counts(dropna=False).to_string())

    print("=" * 120)
    print("Columns with missing/partial data:")
    print(
        quality[quality["status"] != "ok"][
            ["column", "status", "missing_count", "missing_share", "comment"]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()