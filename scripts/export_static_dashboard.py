import argparse
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.io as pio

parser = argparse.ArgumentParser()
parser.add_argument('--input', default='data/processed/urfo_panel.csv')
parser.add_argument('--output', default='docs/index.html')
args = parser.parse_args()

input_path = Path(args.input)
if not input_path.exists():
    input_path = Path('data/processed/urfo_panel_demo.csv')
    is_demo = True
else:
    is_demo = False

df = pd.read_csv(input_path)
out = Path(args.output)
out.parent.mkdir(parents=True, exist_ok=True)

figs = []
figs.append(px.line(df, x='year', y='inv_pc', color='region_name', markers=True, title='Инвестиции на душу населения'))
figs.append(px.scatter(df, x='grp_pc', y='inv_pc', color='region_name', size='youth_pop_15_29', hover_data=['year'], title='ВРП на душу населения и инвестиции'))
if 'innov_index' in df.columns:
    figs.append(px.line(df, x='year', y='innov_index', color='region_name', markers=True, title='Индекс инновационной среды'))
if 'youth_unemp_rate' in df.columns:
    figs.append(px.line(df, x='year', y='youth_unemp_rate', color='region_name', markers=True, title='Молодежная безработица'))
if 'educ_index' in df.columns:
    figs.append(px.line(df, x='year', y='educ_index', color='region_name', markers=True, title='Образовательный потенциал'))

fig_html = '\n'.join(pio.to_html(fig, include_plotlyjs='cdn' if i == 0 else False, full_html=False) for i, fig in enumerate(figs))
warning = '<div class="warning">Открыт DEMO-набор: данные синтетические и не подходят для исследования.</div>' if is_demo else ''

html = f'''<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>УрФО: молодежь, инновации и инвестиции</title>
  <style>
    body {{ font-family: Inter, Arial, sans-serif; margin: 0; background: #f6f7fb; color: #172033; }}
    header {{ padding: 32px 40px; background: white; border-bottom: 1px solid #e6e8ef; }}
    main {{ padding: 24px 40px 48px; }}
    h1 {{ margin: 0 0 8px; font-size: 32px; }}
    p {{ max-width: 1000px; line-height: 1.6; }}
    .warning {{ margin: 24px 0; padding: 16px 18px; background: #fff4db; border: 1px solid #ffd78a; border-radius: 14px; }}
    .card {{ background: white; padding: 20px; margin: 20px 0; border-radius: 18px; box-shadow: 0 8px 24px rgba(20, 27, 45, 0.06); }}
  </style>
</head>
<body>
  <header>
    <h1>УрФО: молодежный человеческий капитал, инновационная среда и инвестиции</h1>
    <p>Статический HTML-дашборд для GitHub Pages. Для интерактивной локальной версии используйте Streamlit.</p>
  </header>
  <main>
    {warning}
    <div class="card">
      <h2>Описание</h2>
      <p>Панель строится по 6 субъектам УрФО за 2018–2023 годы. Выводы модели должны интерпретироваться как ассоциации, а не как доказательство причинно-следственной связи.</p>
    </div>
    <div class="card">{fig_html}</div>
  </main>
</body>
</html>'''

out.write_text(html, encoding='utf-8')
print(f'Статический дашборд сохранен: {out}')
