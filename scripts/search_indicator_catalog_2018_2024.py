from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

CATALOG_PATH = ROOT / "data" / "raw" / "_catalog" / "tochno_urfo_indicator_catalog_2018_2024.csv"
OUTPUT_PATH = ROOT / "data" / "raw" / "_catalog" / "tochno_urfo_indicator_candidates_2018_2024.csv"

KEYWORDS = [
    # инвестиции
    "инвестиции",
    "основной капитал",
    "душу населения",

    # экономика
    "валовой региональный продукт",
    "врп",
    "медианная заработная плата",
    "заработная плата",
    "прожиточный минимум",

    # население / молодежь
    "численность населения",
    "население субъектов",
    "возраст",
    "молод",
    "занятость",
    "безработ",
    "рабочая сила",
    "neet",
    "не работают",
    "не учатся",

    # миграция
    "миграционный прирост",
    "миграция",
    "прибывшие",
    "выбывшие",

    # инновации / наука
    "инновационная активность",
    "инновационные товары",
    "затраты на инновационную деятельность",
    "исследования и разработки",
    "организации, выполнявшие",
    "аспирант",
    "докторант",
    "исследовател",

    # образование
    "бакалавр",
    "специалист",
    "магистр",
    "выпуск",
    "образование",
    "студенты",
]

if not CATALOG_PATH.exists():
    raise FileNotFoundError(
        f"Catalog not found: {CATALOG_PATH}. "
        f"Run make_tochno_urfo_slim_2018_2024.py first."
    )

df = pd.read_csv(CATALOG_PATH, encoding="utf-8-sig")

for col in [
    "source_file",
    "section",
    "indicator_code",
    "indicator_name",
    "subsection",
    "indicator_unit",
    "source",
    "version_date",
]:
    if col not in df.columns:
        df[col] = ""

# ВАЖНО:
# Не ищем по source_file, потому что там есть 2018_2024,
# и числовые совпадения ломают фильтр.
search_text = (
    df["section"].fillna("").astype(str) + " " +
    df["indicator_code"].fillna("").astype(str) + " " +
    df["indicator_name"].fillna("").astype(str) + " " +
    df["subsection"].fillna("").astype(str) + " " +
    df["indicator_unit"].fillna("").astype(str)
).str.lower()

mask = pd.Series(False, index=df.index)

for keyword in KEYWORDS:
    mask = mask | search_text.str.contains(keyword.lower(), regex=False, na=False)

result = df[mask].copy()
result = result.sort_values(["source_file", "section", "indicator_name", "subsection"])

result.to_csv(OUTPUT_PATH, index=False, encoding="utf-8-sig")

print(f"Candidates saved: {OUTPUT_PATH}")
print(f"Rows: {len(result):,}")

print(
    result[
        [
            "source_file",
            "section",
            "indicator_code",
            "indicator_name",
            "subsection",
            "indicator_unit",
        ]
    ]
    .head(150)
    .to_string(index=False)
)