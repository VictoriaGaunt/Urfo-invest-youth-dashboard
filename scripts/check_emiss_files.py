from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EMISS_DIR = ROOT / "data" / "raw" / "emiss"

for path in sorted(EMISS_DIR.glob("*.csv")):
    print("=" * 120)
    print(path.name)

    try:
        df = pd.read_csv(path, encoding="utf-8-sig", nrows=20)
    except Exception as exc:
        print(f"Could not read: {exc}")
        continue

    print(f"Columns count: {len(df.columns)}")
    print(f"Columns: {list(df.columns)}")

    year_cols = [
        col for col in df.columns
        if str(col).strip().isdigit() and 2010 <= int(str(col).strip()) <= 2025
    ]

    print(f"Year columns: {year_cols}")

    if "2024" in year_cols:
        print("2024: YES")
    else:
        print("2024: NO")