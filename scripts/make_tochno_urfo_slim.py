from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

SOURCE_DIR = ROOT / "data" / "raw" / "tochno_regions_collection_selected"
OUTPUT_DIR = ROOT / "data" / "raw" / "tochno_regions_collection_urfo"
CATALOG_DIR = ROOT / "data" / "raw" / "_catalog"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
CATALOG_DIR.mkdir(parents=True, exist_ok=True)

SOURCE_FILES = [
    "data_investments_102_v20260313.csv",
    "data_demography_102_v20260313.csv",
    "data_employment_102_v20260313.csv",
    "data_labor_102_v20260313.csv",
    "data_industry_102_v20260313.csv",
    "data_socio_economic_102_v20260313.csv",
]

YEARS = {2018, 2019, 2020, 2021, 2022, 2023}

# Берём не только точные названия, а паттерны.
# Это нужно, потому что в источниках Тюменская область без АО может называться по-разному.
REGION_PATTERNS = [
    "Курганская область",
    "Свердловская область",
    "Челябинская область",
    "Тюменская область",
    "Ханты-Мансийский автономный округ",
    "Ханты-Мансийский автономный округ - Югра",
    "Ханты-Мансийский автономный округ — Югра",
    "Ямало-Ненецкий автономный округ",
]

CATALOG_COLUMNS = [
    "source_file",
    "section",
    "indicator_code",
    "indicator_name",
    "subsection",
    "indicator_unit",
    "source",
    "version_date",
]


def is_urfo_object(value: object) -> bool:
    if pd.isna(value):
        return False

    text = str(value)

    return any(pattern in text for pattern in REGION_PATTERNS)


def normalize_numeric(series: pd.Series) -> pd.Series:
    return (
        series.astype(str)
        .str.replace("\u00a0", "", regex=False)
        .str.replace(" ", "", regex=False)
        .str.replace(",", ".", regex=False)
    )


def process_file(source_path: Path) -> pd.DataFrame:
    print("=" * 120)
    print(f"Reading: {source_path.name}")

    chunks = []
    catalog_chunks = []

    for chunk in pd.read_csv(
        source_path,
        sep=";",
        encoding="utf-8-sig",
        chunksize=200_000,
        low_memory=False,
    ):
        required_columns = {
            "section",
            "indicator_code",
            "indicator_name",
            "subsection",
            "object_name",
            "object_level",
            "year",
            "indicator_value",
            "indicator_unit",
            "source",
            "version_date",
        }

        missing = required_columns - set(chunk.columns)
        if missing:
            raise ValueError(f"Missing columns in {source_path.name}: {missing}")

        chunk["year"] = pd.to_numeric(chunk["year"], errors="coerce").astype("Int64")

        filtered = chunk[
            chunk["object_name"].apply(is_urfo_object)
            & chunk["year"].isin(YEARS)
        ].copy()

        if not filtered.empty:
            filtered["indicator_value"] = pd.to_numeric(
                normalize_numeric(filtered["indicator_value"]),
                errors="coerce",
            )
            chunks.append(filtered)

            catalog_part = (
                filtered[[
                    "section",
                    "indicator_code",
                    "indicator_name",
                    "subsection",
                    "indicator_unit",
                    "source",
                    "version_date",
                ]]
                .drop_duplicates()
                .copy()
            )
            catalog_part.insert(0, "source_file", source_path.name)
            catalog_chunks.append(catalog_part)

    if chunks:
        result = pd.concat(chunks, ignore_index=True)
    else:
        result = pd.DataFrame()

    if catalog_chunks:
        catalog = pd.concat(catalog_chunks, ignore_index=True).drop_duplicates()
    else:
        catalog = pd.DataFrame(columns=CATALOG_COLUMNS)

    output_path = OUTPUT_DIR / source_path.name.replace("_102_v20260313.csv", "_urfo_2018_2023.csv")
    result.to_csv(output_path, index=False, encoding="utf-8-sig")

    print(f"Saved: {output_path}")
    print(f"Rows: {len(result):,}")
    print(f"Size MB: {output_path.stat().st_size / 1024 / 1024:.2f}")

    return catalog


def main():
    all_catalogs = []

    for file_name in SOURCE_FILES:
        source_path = SOURCE_DIR / file_name

        if not source_path.exists():
            print(f"SKIP, not found: {source_path}")
            continue

        catalog = process_file(source_path)
        if not catalog.empty:
            all_catalogs.append(catalog)

    if all_catalogs:
        full_catalog = pd.concat(all_catalogs, ignore_index=True).drop_duplicates()
    else:
        full_catalog = pd.DataFrame(columns=CATALOG_COLUMNS)

    catalog_path = CATALOG_DIR / "tochno_urfo_indicator_catalog.csv"
    full_catalog.to_csv(catalog_path, index=False, encoding="utf-8-sig")

    print("=" * 120)
    print(f"Catalog saved: {catalog_path}")
    print(f"Catalog rows: {len(full_catalog):,}")

    print("=" * 120)
    print("Done.")


if __name__ == "__main__":
    main()