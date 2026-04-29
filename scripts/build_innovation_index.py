import argparse
from pathlib import Path
import numpy as np
import pandas as pd

DEFAULT_COMPONENTS = [
    'innov_activity_industry',
    'innov_goods_share_industry',
    'innov_cost_share_total',
    'patents_per_100k',
    'rnd_staff_per_10k',
]

parser = argparse.ArgumentParser()
parser.add_argument('--input', default='data/processed/urfo_panel.csv')
parser.add_argument('--output', default='data/processed/urfo_panel.csv')
parser.add_argument('--min-components', type=int, default=3)
args = parser.parse_args()

path = Path(args.input)
if not path.exists():
    raise SystemExit(f'Файл не найден: {path}')

df = pd.read_csv(path)
components = [c for c in DEFAULT_COMPONENTS if c in df.columns]
if len(components) < args.min_components:
    raise SystemExit(f'Недостаточно компонентов индекса. Найдено {components}, минимум {args.min_components}')

scaled_cols = []
for col in components:
    values = pd.to_numeric(df[col], errors='coerce')
    min_v = values.min(skipna=True)
    max_v = values.max(skipna=True)
    scaled = f'{col}_scaled'
    if pd.isna(min_v) or pd.isna(max_v) or max_v == min_v:
        df[scaled] = np.nan
    else:
        df[scaled] = (values - min_v) / (max_v - min_v)
    scaled_cols.append(scaled)

df['innov_components_count'] = df[scaled_cols].notna().sum(axis=1)
df['innov_index'] = df[scaled_cols].mean(axis=1, skipna=True)
df.loc[df['innov_components_count'] < args.min_components, 'innov_index'] = np.nan

df.to_csv(args.output, index=False)
print(f'Индекс innov_index рассчитан по компонентам: {components}')
print(f'Файл сохранен: {args.output}')
