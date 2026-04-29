import argparse
from pathlib import Path
import pandas as pd

REQUIRED_COLUMNS = [
    'region_code','region_name','year','inv_pc','grp_pc','youth_pop_15_29',
    'youth_unemp_rate','educ_index','innov_index'
]
EXPECTED_REGIONS = {
    'kurgan','sverdlovsk','chelyabinsk','tyumen_wo_ao','khmao','yanao'
}
EXPECTED_YEARS = set(range(2018, 2024))

parser = argparse.ArgumentParser()
parser.add_argument('--input', default='data/processed/urfo_panel.csv')
args = parser.parse_args()

path = Path(args.input)
if not path.exists():
    raise SystemExit(f'Файл не найден: {path}')

df = pd.read_csv(path)
print(f'Rows: {len(df)}')
print(f'Columns: {len(df.columns)}')

missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
if missing_cols:
    raise SystemExit(f'Нет обязательных колонок: {missing_cols}')

regions = set(df['region_code'].dropna().astype(str))
years = set(df['year'].dropna().astype(int))

print('Regions:', sorted(regions))
print('Years:', sorted(years))

if regions != EXPECTED_REGIONS:
    print('WARNING: набор регионов отличается от ожидаемого')
    print('missing regions:', sorted(EXPECTED_REGIONS - regions))
    print('extra regions:', sorted(regions - EXPECTED_REGIONS))

if years != EXPECTED_YEARS:
    print('WARNING: набор лет отличается от 2018–2023')
    print('missing years:', sorted(EXPECTED_YEARS - years))
    print('extra years:', sorted(years - EXPECTED_YEARS))

key = df.groupby(['region_code','year']).size().reset_index(name='n')
dups = key[key['n'] > 1]
if not dups.empty:
    raise SystemExit('Есть дубли region_code + year:\n' + dups.to_string(index=False))

numeric_cols = [c for c in df.columns if c not in ['region_code','region_name','source_note']]
missing_report = df[numeric_cols].isna().sum().sort_values(ascending=False)
print('\nMissing values by numeric column:')
print(missing_report[missing_report > 0].to_string())

print('\nPanel validation finished.')
