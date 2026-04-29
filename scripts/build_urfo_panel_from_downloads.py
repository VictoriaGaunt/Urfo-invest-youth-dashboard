from pathlib import Path
import pandas as pd

RAW_DIR = Path('data/raw')
OUT = Path('data/processed/urfo_panel.csv')

REGION_MAP = {
    'Курганская область': 'kurgan',
    'Свердловская область': 'sverdlovsk',
    'Челябинская область': 'chelyabinsk',
    'Тюменская область': 'tyumen_wo_ao',
    'Ханты-Мансийский автономный округ - Югра': 'khmao',
    'Ханты-Мансийский автономный округ — Югра': 'khmao',
    'Ямало-Ненецкий автономный округ': 'yanao',
}

REGION_NAMES = {
    'kurgan': 'Курганская область',
    'sverdlovsk': 'Свердловская область',
    'chelyabinsk': 'Челябинская область',
    'tyumen_wo_ao': 'Тюменская область без автономных округов',
    'khmao': 'Ханты-Мансийский автономный округ — Югра',
    'yanao': 'Ямало-Ненецкий автономный округ',
}
YEARS = range(2018, 2024)

BASE_COLUMNS = [
    'region_code','region_name','year',
    'inv_pc','grp_pc','youth_pop_15_29','youth_share_15_29',
    'youth_unemp_rate','youth_emp_rate','neet_15_24',
    'educ_index','dpo_15_plus','students_spo_vo_per_10k',
    'innov_activity_industry','innov_goods_share_industry','innov_cost_share_total',
    'patents_per_100k','rnd_staff_per_10k','innov_index',
    'wage','migration_rate','source_note'
]

def empty_panel() -> pd.DataFrame:
    rows = []
    for code, name in REGION_NAMES.items():
        for year in YEARS:
            rows.append({'region_code': code, 'region_name': name, 'year': year})
    return pd.DataFrame(rows)

def read_any(path: Path) -> pd.DataFrame:
    if path.suffix == '.gz' or path.name.endswith('.csv.gz'):
        return pd.read_csv(path, compression='gzip')
    if path.suffix == '.csv':
        try:
            return pd.read_csv(path, sep=';')
        except Exception:
            return pd.read_csv(path)
    if path.suffix in ['.xlsx', '.xls']:
        return pd.read_excel(path)
    if path.suffix == '.parquet':
        return pd.read_parquet(path)
    raise ValueError(f'Unsupported file: {path}')

def normalize_region_name(value):
    if pd.isna(value):
        return None
    s = str(value).strip()
    return REGION_MAP.get(s)

panel = empty_panel()

# ВАЖНО: структуры CSV у разных источников отличаются.
# Этот скрипт — безопасная заготовка. После скачивания таблиц нужно открыть первые строки
# и дописать конкретные маппинги колонок в функции ниже.

print('Создана базовая панель. Теперь добавьте маппинг raw-файлов под фактические названия колонок.')
print('Ожидаемые raw-файлы лежат в data/raw; список источников — data/sources/sources.csv')

for col in BASE_COLUMNS:
    if col not in panel.columns:
        panel[col] = pd.NA

panel['source_note'] = 'created_by_build_panel_from_raw_skeleton_fill_values_manually_or_extend_mapping'
panel = panel[BASE_COLUMNS]
OUT.parent.mkdir(parents=True, exist_ok=True)
panel.to_csv(OUT, index=False)
print(f'Шаблон рабочей панели сохранен: {OUT}')
