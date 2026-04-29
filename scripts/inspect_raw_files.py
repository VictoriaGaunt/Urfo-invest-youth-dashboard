from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

FILES = [
    ROOT / "data/raw/emiss/emiss_58711_neet_15_24.csv",
    ROOT / "data/raw/emiss/emiss_58769_innov_activity.csv",
    ROOT / "data/raw/emiss/emiss_61483_grp_pc.csv",
    ROOT / "data/raw/tochno_regions_collection_selected/data_investments_102_v20260313.csv",
    ROOT / "data/raw/tochno_regions_collection_selected/data_demography_102_v20260313.csv",
    ROOT / "data/raw/tochno_regions_collection_selected/data_employment_102_v20260313.csv",
    ROOT / "data/raw/tochno_regions_collection_selected/data_labor_102_v20260313.csv",
    ROOT / "data/raw/tochno_regions_collection_selected/data_industry_102_v20260313.csv",
    ROOT / "data/raw/tochno_regions_collection_selected/data_socio_economic_102_v20260313.csv",
]

def read_csv_safely(path: Path):
    encodings = ["utf-8-sig", "utf-8", "cp1251"]
    seps = [";", ",", None]

    for encoding in encodings:
        for sep in seps:
            try:
                if sep is None:
                    df = pd.read_csv(path, nrows=5, encoding=encoding, sep=None, engine="python")
                    return df, encoding, "auto"
                df = pd.read_csv(path, nrows=5, encoding=encoding, sep=sep)
                if len(df.columns) > 1:
                    return df, encoding, sep
            except Exception:
                continue

    return None, None, None

for file in FILES:
    print("=" * 120)
    print(file)

    if not file.exists():
        print("NOT FOUND")
        continue

    df, encoding, sep = read_csv_safely(file)

    if df is None:
        print("Could not read CSV")
        continue

    print(f"Encoding: {encoding}")
    print(f"Separator: {sep}")
    print(f"Columns count: {len(df.columns)}")
    print(f"Columns: {list(df.columns)}")
    print(df.head())