from pathlib import Path
import argparse
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = ROOT / "data" / "raw" / "tochno_regions_collection_urfo_2018_2024"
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
    "data_women_men_102_v20260313.csv",
    "data_18_socio_economic_102_v20260313.csv",
]

YEARS = {2018, 2019, 2020, 2021, 2022, 2023, 2024}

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


def make_output_name(source_name: str) -> str:
    return source_name.replace("_102_v20260313.csv", "_urfo_2018_2024.csv")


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
            "object_oktmo",
            "object_okato",
            "year",
            "indicator_value",
            "indicator_unit",
            "comment",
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

        if filtered.empty:
            continue

        filtered["indicator_value"] = pd.to_numeric(
            normalize_numeric(filtered["indicator_value"]),
            errors="coerce",
        )

        chunks.append(filtered)

        catalog_part = (
            filtered[
                [
                    "section",
                    "indicator_code",
                    "indicator_name",
                    "subsection",
                    "indicator_unit",
                    "source",
                    "version_date",
                ]
            ]
            .drop_duplicates()
            .copy()
        )

        catalog_part.insert(0, "source_file", make_output_name(source_path.name))
        catalog_chunks.append(catalog_part)

    if chunks:
        result = pd.concat(chunks, ignore_index=True)
    else:
        result = pd.DataFrame()

    if catalog_chunks:
        catalog = pd.concat(catalog_chunks, ignore_index=True).drop_duplicates()
    else:
        catalog = pd.DataFrame(columns=CATALOG_COLUMNS)

    output_path = OUTPUT_DIR / make_output_name(source_path.name)
    result.to_csv(output_path, index=False, encoding="utf-8-sig")

    years = (
        sorted(result["year"].dropna().astype(int).unique())
        if not result.empty and "year" in result.columns
        else []
    )

    print(f"Saved: {output_path}")
    print(f"Rows: {len(result):,}")
    print(f"Size MB: {output_path.stat().st_size / 1024 / 1024:.2f}")
    print(f"Years: {years}")

    return catalog


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source-dir",
        required=True,
        help="Path to original data_regions_collection_102_v20260313_csv folder",
    )
    args = parser.parse_args()

    source_dir = Path(args.source_dir)

    if not source_dir.exists():
        raise FileNotFoundError(f"Source folder not found: {source_dir}")

    all_catalogs = []

    for file_name in SOURCE_FILES:
        source_path = source_dir / file_name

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

    catalog_path = CATALOG_DIR / "tochno_urfo_indicator_catalog_2018_2024.csv"
    full_catalog.to_csv(catalog_path, index=False, encoding="utf-8-sig")

    print("=" * 120)
    print(f"Catalog saved: {catalog_path}")
    print(f"Catalog rows: {len(full_catalog):,}")
    print("Done.")


if __name__ == "__main__":
    main()