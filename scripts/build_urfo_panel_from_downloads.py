from __future__ import annotations

import argparse
import gzip
import re
import zipfile
from pathlib import Path
from typing import Iterable

import pandas as pd

URFO_REGIONS = {
    "Курганская область": "kurgan",
    "Свердловская область": "sverdlovsk",
    "Челябинская область": "chelyabinsk",
    "Тюменская область без автономных округов": "tyumen_wo_ao",
    "Ханты-Мансийский автономный округ - Югра": "khmao",
    "Ханты-Мансийский автономный округ — Югра": "khmao",
    "Ямало-Ненецкий автономный округ": "yanao",
}
YEARS = list(range(2018, 2024))

INDICATOR_PATTERNS = {
    "inv_pc": [r"инвестиц.*основн.*капитал.*душ"],
    "grp_pc": [r"валов.*региональн.*продукт.*душ"],
    "wage": [r"среднемесяч.*номинальн.*начислен.*заработн.*плат"],
    "migration_rate": [r"миграцион.*прирост.*10\s*000", r"миграцион.*прирост"],
    "rnd_exp_pc": [r"внутренн.*затрат.*исследован.*разработ.*душ"],
    "innov_activity": [r"инновационн.*активност.*организац"],
    "innov_goods_share": [r"удельн.*вес.*инновационн.*товар"],
    "patents_pc": [r"коэффициент.*изобретательск.*активност", r"патент.*заяв.*10\s*тыс"],
    "rnd_staff_pc": [r"персонал.*исследован.*разработ.*10\s*тыс", r"исследовател.*10\s*тыс"],
    "youth_unemp_rate": [r"уровень.*безработ.*возраст", r"neet", r"не учится.*не работает"],
    "youth_emp_rate": [r"уровень.*занятост.*возраст"],
    "youth_pop_15_29": [r"численн.*населен.*15.*29", r"численн.*молодеж"],
    "educ_index_raw": [r"высш.*образован", r"средн.*профессиональн.*образован", r"студент"],
}

COLUMN_ALIASES = {
    "region": ["region", "territory", "name", "s_okato", "s_territory", "территория", "регион", "субъект", "объект"],
    "year": ["year", "time", "год", "period", "период"],
    "value": ["value", "obsvalue", "obs_value", "значение", "val"],
    "indicator": ["indicator", "pokazatel", "показатель", "name_indicator", "variable"],
    "unit": ["unit", "ei", "единица", "единица измерения"],
    "subindicator": ["subindicator", "section", "подраздел", "категория", "структура", "age", "возраст"],
}

def read_any(path: Path) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix == ".parquet":
        return pd.read_parquet(path)
    if suffix == ".csv":
        return pd.read_csv(path, sep=None, engine="python")
    if suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
            return pd.read_csv(f, sep=None, engine="python")
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    if suffix == ".zip":
        frames = []
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if name.lower().endswith(".csv"):
                    with z.open(name) as f:
                        frames.append(pd.read_csv(f, sep=None, engine="python"))
                elif name.lower().endswith((".xlsx", ".xls")):
                    with z.open(name) as f:
                        frames.append(pd.read_excel(f))
        if not frames:
            raise ValueError(f"No readable CSV/XLSX inside {path}")
        return pd.concat(frames, ignore_index=True)
    raise ValueError(f"Unsupported file type: {path}")

def norm(s: object) -> str:
    return re.sub(r"\s+", " ", str(s).strip().lower().replace("ё", "е"))

def find_col(df: pd.DataFrame, kind: str) -> str | None:
    normalized = {norm(c): c for c in df.columns}
    for alias in COLUMN_ALIASES[kind]:
        a = norm(alias)
        for n, original in normalized.items():
            if a == n or a in n:
                return original
    return None

def concat_text_columns(df: pd.DataFrame, cols: Iterable[str]) -> pd.Series:
    text = pd.Series([""] * len(df), index=df.index, dtype="object")
    for c in cols:
        text = text + " " + df[c].astype(str)
    return text.map(norm)

def extract_indicator(df: pd.DataFrame, target: str) -> pd.DataFrame:
    region_col = find_col(df, "region")
    year_col = find_col(df, "year")
    value_col = find_col(df, "value")
    if not all([region_col, year_col, value_col]):
        raise ValueError(f"Cannot detect region/year/value columns. Columns: {list(df.columns)}")
    text_cols = [c for c in df.columns if df[c].dtype == "object"]
    text = concat_text_columns(df, text_cols)
    mask_indicator = False
    for pattern in INDICATOR_PATTERNS[target]:
        mask_indicator = mask_indicator | text.str.contains(pattern, regex=True, na=False)
    mask_region = df[region_col].astype(str).isin(URFO_REGIONS)
    years = pd.to_numeric(df[year_col], errors="coerce")
    mask_year = years.isin(YEARS)
    out = df.loc[mask_indicator & mask_region & mask_year, [region_col, year_col, value_col]].copy()
    out.columns = ["region_name", "year", target]
    out["region_code"] = out["region_name"].map(URFO_REGIONS)
    out["year"] = pd.to_numeric(out["year"], errors="coerce").astype("Int64")
    out[target] = pd.to_numeric(out[target].astype(str).str.replace(",", ".", regex=False).str.replace(" ", "", regex=False), errors="coerce")
    return out[["region_code", "region_name", "year", target]]

def minmax_by_year(df: pd.DataFrame, col: str) -> pd.Series:
    return df.groupby("year")[col].transform(lambda s: (s - s.min()) / (s.max() - s.min()) if s.max() != s.min() else 0.0)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", default="raw", help="Folder with downloaded source files")
    parser.add_argument("--out", default="urfo_panel.csv")
    args = parser.parse_args()
    raw_dir = Path(args.raw_dir)
    files = [p for p in raw_dir.rglob("*") if p.suffix.lower() in {".csv", ".gz", ".xlsx", ".xls", ".zip", ".parquet"}]
    if not files:
        raise SystemExit("No raw files found. Put downloaded CSV/XLSX/Parquet/ZIP files into raw/.")
    frames = []
    for p in files:
        try:
            d = read_any(p)
            d["__source_file"] = p.name
            frames.append(d)
        except Exception as e:
            print(f"SKIP {p}: {e}")
    data = pd.concat(frames, ignore_index=True)
    panel = pd.MultiIndex.from_product([URFO_REGIONS.values(), YEARS], names=["region_code", "year"]).to_frame(index=False)
    region_names = {v: k for k, v in URFO_REGIONS.items()}
    panel["region_name"] = panel["region_code"].map(region_names)
    for target in INDICATOR_PATTERNS:
        try:
            part = extract_indicator(data, target)
            part = part.dropna(subset=[target]).drop_duplicates(["region_code", "year"], keep="first")
            panel = panel.merge(part[["region_code", "year", target]], on=["region_code", "year"], how="left")
            print(f"OK {target}: {part.shape[0]} rows")
        except Exception as e:
            print(f"WARN {target}: {e}")
    innov_components = [c for c in ["rnd_exp_pc", "innov_activity", "innov_goods_share", "patents_pc", "rnd_staff_pc"] if c in panel.columns and panel[c].notna().any()]
    for c in innov_components:
        panel[f"{c}_01"] = minmax_by_year(panel, c)
    if innov_components:
        panel["innov_index"] = panel[[f"{c}_01" for c in innov_components]].mean(axis=1, skipna=True)
    if "educ_index_raw" in panel.columns and panel["educ_index_raw"].notna().any():
        panel["educ_index"] = minmax_by_year(panel, "educ_index_raw")
    panel.to_csv(args.out, sep=";", index=False, encoding="utf-8-sig")
    report = panel.isna().groupby(panel["region_code"]).sum(numeric_only=False)
    report.to_csv("data_quality_missing_by_region.csv", sep=";", encoding="utf-8-sig")
    print(f"Saved {args.out}")
    print("Check data_quality_missing_by_region.csv before running the model.")

if __name__ == "__main__":
    main()
