from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

URFO_DIR = ROOT / "data" / "raw" / "tochno_regions_collection_urfo"
CATALOG_DIR = ROOT / "data" / "raw" / "_catalog"
CATALOG_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = CATALOG_DIR / "tochno_urfo_indicator_catalog.csv"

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

all_parts = []

for file_path in sorted(URFO_DIR.glob("*.csv")):
    print(f"Reading: {file_path.name}")

    df = pd.read_csv(file_path, encoding="utf-8-sig", low_memory=False)

    required = [
        "section",
        "indicator_code",
        "indicator_name",
        "subsection",
        "indicator_unit",
        "source",
        "version_date",
    ]

    missing = [col for col in required if col not in df.columns]

    if missing:
        print(f"Skip {file_path.name}, missing columns: {missing}")
        continue

    part = df[required].drop_duplicates().copy()
    part.insert(0, "source_file", file_path.name)

    all_parts.append(part)

if all_parts:
    catalog = pd.concat(all_parts, ignore_index=True).drop_duplicates()
else:
    catalog = pd.DataFrame(columns=CATALOG_COLUMNS)

catalog.to_csv(OUTPUT_PATH, index=False, encoding="utf-8-sig")

print("=" * 100)
print(f"Saved: {OUTPUT_PATH}")
print(f"Rows: {len(catalog):,}")