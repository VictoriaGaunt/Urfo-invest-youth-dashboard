from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

CATALOG_PATH = ROOT / "data" / "raw" / "_catalog" / "tochno_urfo_indicator_catalog.csv"
OUTPUT_PATH = ROOT / "data" / "raw" / "_catalog" / "tochno_urfo_indicator_candidates.csv"

KEYWORDS = [
    "инвестиции",
    "основной капитал",
    "душу населения",
    "валовой региональный продукт",
    "врп",
    "численность населения",
    "возраст",
    "15-29",
    "15–29",
    "молод",
    "занятость",
    "безработ",
    "рабочая сила",
    "neet",
    "не работают",
    "не учатся",
    "заработная плата",
    "среднемесячная",
    "миграционный прирост",
    "миграция",
    "инновационная активность",
    "инновационные товары",
    "исследования и разработки",
    "затраты на инновационную деятельность",
    "персонал, занятый исследованиями",
]

df = pd.read_csv(CATALOG_PATH, encoding="utf-8-sig")

search_text = (
    df["section"].fillna("").astype(str) + " " +
    df["indicator_code"].fillna("").astype(str) + " " +
    df["indicator_name"].fillna("").astype(str) + " " +
    df["subsection"].fillna("").astype(str) + " " +
    df["indicator_unit"].fillna("").astype(str)
).str.lower()

mask = False
for keyword in KEYWORDS:
    mask = mask | search_text.str.contains(keyword.lower(), regex=False)

result = df[mask].copy()
result = result.sort_values(["source_file", "section", "indicator_name", "subsection"])

result.to_csv(OUTPUT_PATH, index=False, encoding="utf-8-sig")

print(f"Candidates saved: {OUTPUT_PATH}")
print(f"Rows: {len(result):,}")

print(result[[
    "source_file",
    "section",
    "indicator_code",
    "indicator_name",
    "subsection",
    "indicator_unit",
]].head(100).to_string(index=False))