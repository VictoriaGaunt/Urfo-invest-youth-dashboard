from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EMISS_DIR = ROOT / "data" / "raw" / "emiss"

FILES = [
    "emiss_34061_labor_force_age.csv",
    "emiss_33414_unemployed_ilo_age.csv",
    "emiss_58711_neet_15_24.csv",
    "emiss_60973_employment_rate_age.csv",
]

REGION_WORDS = [
    "Курган",
    "Свердлов",
    "Тюмен",
    "Челябин",
    "Ханты",
    "Югра",
    "Ямало",
]

AGE_WORDS = [
    "15",
    "19",
    "20",
    "24",
    "25",
    "29",
    "30",
    "34",
]


def read_csv_auto(path: Path) -> pd.DataFrame:
    for encoding in ["utf-8-sig", "utf-8", "cp1251"]:
        for sep in [";", ","]:
            try:
                return pd.read_csv(path, encoding=encoding, sep=sep, low_memory=False)
            except Exception:
                pass

    return pd.read_csv(path, encoding="utf-8-sig", sep=None, engine="python", low_memory=False)


for file_name in FILES:
    path = EMISS_DIR / file_name

    print("=" * 120)
    print(file_name)

    if not path.exists():
        print("NOT FOUND")
        continue

    df = read_csv_auto(path)

    print(f"Rows: {len(df):,}")
    print(f"Columns: {list(df.columns)}")

    year_cols = [
        col for col in df.columns
        if str(col).strip().isdigit() and 2010 <= int(str(col).strip()) <= 2025
    ]
    print(f"Year columns: {year_cols}")

    print("\nPossible region columns:")
    for col in df.columns:
        sample = df[col].astype(str).head(20).tolist()
        joined = " ".join(sample)
        if any(word.lower() in joined.lower() for word in REGION_WORDS) or "ОКАТО" in str(col):
            print(f"- {col}")

    print("\nPossible age columns:")
    for col in df.columns:
        values = df[col].dropna().astype(str).unique()[:30]
        joined = " ".join(values)
        if any(word in joined for word in AGE_WORDS) or "возраст" in str(col).lower():
            print(f"- {col}")
            print(values[:20])

    print("\nRows containing УрФО regions and age words:")
    text = df.astype(str).agg(" ".join, axis=1).str.lower()

    region_mask = (
        text.str.contains("курган", na=False)
        | text.str.contains("свердлов", na=False)
        | text.str.contains("тюмен", na=False)
        | text.str.contains("челябин", na=False)
        | text.str.contains("ханты", na=False)
        | text.str.contains("югра", na=False)
        | text.str.contains("ямало", na=False)
    )

    age_mask = (
        text.str.contains("15", na=False)
        | text.str.contains("20", na=False)
        | text.str.contains("25", na=False)
        | text.str.contains("30", na=False)
    )

    sample = df[region_mask & age_mask].head(10)
    print(sample.to_string(index=False))