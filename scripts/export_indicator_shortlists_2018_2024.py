from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

CATALOG_PATH = ROOT / "data" / "raw" / "_catalog" / "tochno_urfo_indicator_catalog_2018_2024.csv"
OUT_DIR = ROOT / "data" / "raw" / "_catalog" / "shortlists_2018_2024"
OUT_DIR.mkdir(parents=True, exist_ok=True)

KEEP_COLUMNS = [
    "source_file",
    "section",
    "indicator_code",
    "indicator_name",
    "subsection",
    "indicator_unit",
    "source",
    "version_date",
]

GROUPS = {
    "01_investments": [
        "инвестиции",
        "основной капитал",
    ],
    "02_economy": [
        "валовой региональный продукт",
        "врп",
        "медианная заработная плата",
        "заработная плата",
        "прожиточный минимум",
    ],
    "03_youth": [
        "численность населения",
        "возраст",
        "молод",
        "занятость",
        "безработ",
        "рабочая сила",
        "neet",
    ],
    "04_migration": [
        "миграционный прирост",
        "миграция",
        "прибывшие",
        "выбывшие",
    ],
    "05_innovation": [
        "инновационная активность",
        "инновационные товары",
        "затраты на инновационную деятельность",
        "исследования и разработки",
        "организации, выполнявшие",
        "патент",
        "передовые производственные технологии",
    ],
    "06_education_science": [
        "бакалавр",
        "специалист",
        "магистр",
        "выпуск",
        "образование",
        "студенты",
        "аспирант",
        "докторант",
        "исследовател",
        "персонал, занятый научными исследованиями",
    ],
}

if not CATALOG_PATH.exists():
    raise FileNotFoundError(f"Catalog not found: {CATALOG_PATH}")

catalog = pd.read_csv(CATALOG_PATH, encoding="utf-8-sig")

for col in KEEP_COLUMNS:
    if col not in catalog.columns:
        catalog[col] = ""

search_text = (
    catalog["section"].fillna("").astype(str) + " " +
    catalog["indicator_code"].fillna("").astype(str) + " " +
    catalog["indicator_name"].fillna("").astype(str) + " " +
    catalog["subsection"].fillna("").astype(str) + " " +
    catalog["indicator_unit"].fillna("").astype(str)
).str.lower()

combined = []

for group_name, keywords in GROUPS.items():
    mask = pd.Series(False, index=catalog.index)

    for keyword in keywords:
        mask = mask | search_text.str.contains(keyword.lower(), regex=False, na=False)

    result = catalog[mask][KEEP_COLUMNS].drop_duplicates().copy()
    result = result.sort_values(["source_file", "section", "indicator_name", "subsection"])
    result.insert(0, "group", group_name)

    output_path = OUT_DIR / f"{group_name}.csv"
    result.to_csv(output_path, index=False, encoding="utf-8-sig")

    combined.append(result)

    print(f"{group_name}: {len(result):,} rows -> {output_path}")

if combined:
    combined_df = pd.concat(combined, ignore_index=True).drop_duplicates()
else:
    combined_df = pd.DataFrame(columns=["group"] + KEEP_COLUMNS)

combined_path = OUT_DIR / "00_combined_shortlist.csv"
combined_df.to_csv(combined_path, index=False, encoding="utf-8-sig")

print("=" * 100)
print(f"Combined shortlist saved: {combined_path}")
print(f"Rows: {len(combined_df):,}")