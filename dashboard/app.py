from pathlib import Path
import json

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


st.set_page_config(
    page_title="УрФО: молодежь, инновации и инвестиции",
    layout="wide",
    initial_sidebar_state="expanded",
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

REAL_DATA = PROJECT_ROOT / "data" / "processed" / "urfo_panel.csv"
DEMO_DATA = PROJECT_ROOT / "data" / "processed" / "urfo_panel_demo.csv"

COEF_PATH = PROJECT_ROOT / "reports" / "model_coefficients.csv"
STATS_PATH = PROJECT_ROOT / "reports" / "model_stats.json"

SOURCES_PATHS = [
    PROJECT_ROOT / "data" / "sources" / "sources.csv",
    PROJECT_ROOT / "data" / "sources" / "sources_and_indicators.csv",
]


# =========================
# Helpers
# =========================

def fmt_num(value, digits=0):
    if value is None or pd.isna(value):
        return "—"
    return f"{value:,.{digits}f}".replace(",", " ")


def normalize_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    if "year" in df.columns:
        df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")

    if "region_name" not in df.columns and "region" in df.columns:
        df["region_name"] = df["region"]

    if "region" not in df.columns and "region_name" in df.columns:
        df["region"] = df["region_name"]

    if "region_code" not in df.columns:
        df["region_code"] = df["region_name"] if "region_name" in df.columns else "unknown"

    return df


@st.cache_data
def load_data():
    if REAL_DATA.exists():
        df = pd.read_csv(REAL_DATA)
        return normalize_dataframe(df), False

    df = pd.read_csv(DEMO_DATA)
    return normalize_dataframe(df), True


@st.cache_data
def load_sources():
    for path in SOURCES_PATHS:
        if path.exists():
            return pd.read_csv(path)
    return pd.DataFrame()


def has_columns(data: pd.DataFrame, columns: list[str]) -> bool:
    return all(col in data.columns for col in columns)


def latest_year_value(data: pd.DataFrame):
    if data.empty or "year" not in data.columns:
        return None
    years = data["year"].dropna()
    if years.empty:
        return None
    return int(years.max())


def safe_plotly_chart(fig):
    st.plotly_chart(fig, width="stretch")


# =========================
# Chart functions
# =========================

def latest_year_bar(
    data: pd.DataFrame,
    value_col: str,
    title: str,
    label: str,
    ascending: bool = True,
):
    latest_year = latest_year_value(data)

    if latest_year is None or value_col not in data.columns:
        return None

    latest = (
        data[data["year"] == latest_year]
        .dropna(subset=[value_col])
        .sort_values(value_col, ascending=ascending)
    )

    if latest.empty:
        return None

    fig = px.bar(
        latest,
        x=value_col,
        y="region_name",
        orientation="h",
        text=value_col,
        title=f"{title}, {latest_year}",
        labels={
            value_col: label,
            "region_name": "Регион",
        },
    )

    fig.update_traces(texttemplate="%{text:.2f}", textposition="outside")
    fig.update_layout(
        height=430,
        margin=dict(l=20, r=60, t=60, b=20),
        yaxis_title=None,
    )

    return fig


def time_line(
    data: pd.DataFrame,
    value_col: str,
    title: str,
    label: str,
):
    if value_col not in data.columns:
        return None

    plot_data = data.dropna(subset=[value_col, "year", "region_name"])

    if plot_data.empty:
        return None

    fig = px.line(
        plot_data,
        x="year",
        y=value_col,
        color="region_name",
        markers=True,
        title=title,
        labels={
            "year": "Год",
            value_col: label,
            "region_name": "Регион",
        },
    )

    fig.update_layout(
        height=460,
        margin=dict(l=20, r=20, t=60, b=20),
        xaxis=dict(dtick=1),
    )

    return fig


def index_base_chart(
    data: pd.DataFrame,
    value_col: str,
    title: str,
    label: str,
):
    if value_col not in data.columns:
        return None

    years = data["year"].dropna()

    if years.empty:
        return None

    base_year = int(years.min())

    base = (
        data[data["year"] == base_year][["region_name", value_col]]
        .dropna(subset=[value_col])
        .rename(columns={value_col: "base_value"})
    )

    indexed = data.merge(base, on="region_name", how="left")
    indexed["index_value"] = indexed[value_col] / indexed["base_value"] * 100
    indexed = indexed.dropna(subset=["index_value"])

    if indexed.empty:
        return None

    fig = px.line(
        indexed,
        x="year",
        y="index_value",
        color="region_name",
        markers=True,
        title=f"{title}, {base_year}=100",
        labels={
            "year": "Год",
            "index_value": label,
            "region_name": "Регион",
        },
    )

    fig.add_hline(y=100, line_dash="dash")
    fig.update_layout(
        height=460,
        margin=dict(l=20, r=20, t=60, b=20),
        xaxis=dict(dtick=1),
    )

    return fig


def region_year_heatmap(
    data: pd.DataFrame,
    value_col: str,
    title: str,
    label: str,
):
    if value_col not in data.columns:
        return None

    plot_data = data.dropna(subset=[value_col, "year", "region_name"])

    if plot_data.empty:
        return None

    pivot = (
        plot_data.pivot_table(
            index="region_name",
            columns="year",
            values=value_col,
            aggfunc="mean",
        )
        .sort_index()
    )

    if pivot.empty:
        return None

    fig = px.imshow(
        pivot,
        text_auto=".2f",
        aspect="auto",
        title=title,
        labels={
            "x": "Год",
            "y": "Регион",
            "color": label,
        },
    )

    fig.update_layout(
        height=430,
        margin=dict(l=20, r=20, t=60, b=20),
    )

    return fig


def scatter_relation(
    data: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    x_label: str,
    y_label: str,
    size_col: str | None = None,
):
    if not has_columns(data, [x_col, y_col]):
        return None

    plot_data = data.dropna(subset=[x_col, y_col, "region_name", "year"]).copy()

    if plot_data.empty:
        return None

    size_arg = size_col if size_col and size_col in plot_data.columns else None

    try:
        fig = px.scatter(
            plot_data,
            x=x_col,
            y=y_col,
            color="region_name",
            size=size_arg,
            hover_data=["year"],
            trendline="ols",
            title=title,
            labels={
                x_col: x_label,
                y_col: y_label,
                "region_name": "Регион",
                "year": "Год",
            },
        )
    except Exception:
        fig = px.scatter(
            plot_data,
            x=x_col,
            y=y_col,
            color="region_name",
            size=size_arg,
            hover_data=["year"],
            title=title,
            labels={
                x_col: x_label,
                y_col: y_label,
                "region_name": "Регион",
                "year": "Год",
            },
        )

    fig.update_layout(
        height=500,
        margin=dict(l=20, r=20, t=60, b=20),
    )

    return fig


def migration_diverging_bar(
    data: pd.DataFrame,
    value_col: str = "migration_rate",
):
    latest_year = latest_year_value(data)

    if latest_year is None or value_col not in data.columns:
        return None

    latest = (
        data[data["year"] == latest_year]
        .dropna(subset=[value_col])
        .sort_values(value_col, ascending=True)
    )

    if latest.empty:
        return None

    fig = px.bar(
        latest,
        x=value_col,
        y="region_name",
        orientation="h",
        title=f"Миграционный прирост / отток, {latest_year}",
        labels={
            value_col: "Миграционный показатель",
            "region_name": "Регион",
        },
    )

    fig.add_vline(x=0, line_dash="dash")
    fig.update_layout(
        height=430,
        margin=dict(l=20, r=60, t=60, b=20),
        yaxis_title=None,
    )

    return fig


def slope_chart(
    data: pd.DataFrame,
    value_col: str,
    title: str,
    label: str,
):
    if value_col not in data.columns:
        return None

    years = sorted(data["year"].dropna().astype(int).unique())

    if len(years) < 2:
        return time_line(data, value_col, title, label)

    start_year = years[0]
    end_year = years[-1]

    plot_data = data[
        data["year"].isin([start_year, end_year])
    ].dropna(subset=[value_col, "region_name"])

    if plot_data.empty:
        return None

    fig = px.line(
        plot_data,
        x="year",
        y=value_col,
        color="region_name",
        markers=True,
        title=f"{title}: {start_year} → {end_year}",
        labels={
            "year": "Год",
            value_col: label,
            "region_name": "Регион",
        },
    )

    fig.update_xaxes(tickmode="array", tickvals=[start_year, end_year])
    fig.update_layout(
        height=450,
        margin=dict(l=20, r=20, t=60, b=20),
    )

    return fig


def correlation_heatmap(
    data: pd.DataFrame,
    columns: list[str],
    title: str = "Корреляционная матрица показателей",
):
    existing = [col for col in columns if col in data.columns]

    if len(existing) < 2:
        return None

    corr = data[existing].corr(numeric_only=True)

    if corr.empty:
        return None

    fig = px.imshow(
        corr,
        text_auto=".2f",
        aspect="auto",
        title=title,
        zmin=-1,
        zmax=1,
        labels={
            "color": "Корреляция",
        },
    )

    fig.update_layout(
        height=560,
        margin=dict(l=20, r=20, t=60, b=20),
    )

    return fig


def missingness_heatmap(data: pd.DataFrame):
    if data.empty:
        return None

    missing = data.isna().astype(int)

    fig = px.imshow(
        missing.T,
        aspect="auto",
        title="Карта пропусков: 1 = пропуск, 0 = значение есть",
        labels={
            "x": "Наблюдение",
            "y": "Переменная",
            "color": "Пропуск",
        },
    )

    fig.update_layout(
        height=650,
        margin=dict(l=20, r=20, t=60, b=20),
    )

    return fig


def coefficient_plot(coef: pd.DataFrame):
    required = {"term", "estimate"}

    if not required.issubset(coef.columns):
        return None

    plot_data = coef.copy()
    plot_data = plot_data.sort_values("estimate")

    error_x = None

    if "std_error" in plot_data.columns:
        error_x = plot_data["std_error"]

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=plot_data["estimate"],
            y=plot_data["term"],
            orientation="h",
            error_x=dict(
                type="data",
                array=error_x,
                visible=True,
            ) if error_x is not None else None,
            text=plot_data["estimate"].round(4),
            textposition="outside",
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Коэффициент: %{x:.4f}<br>"
                "<extra></extra>"
            ),
        )
    )

    fig.add_vline(x=0, line_dash="dash")

    fig.update_layout(
        title="Оценки коэффициентов модели",
        xaxis_title="Коэффициент",
        yaxis_title="Фактор",
        height=480,
        margin=dict(l=20, r=60, t=60, b=20),
    )

    return fig


# =========================
# Load data
# =========================

df, is_demo = load_data()
sources = load_sources()

st.title("УрФО: молодежный человеческий капитал, инновационная среда и инвестиции")
st.caption(
    "Панель 6 субъектов УрФО × 2018–2023. "
    "Дашборд показывает динамику показателей, сравнение регионов, связи между факторами "
    "и результаты модели после пересчёта."
)

if is_demo:
    st.error(
        "Открыт синтетический DEMO-набор. "
        "Он нужен только для проверки интерфейса. "
        "Для исследования создайте data/processed/urfo_panel.csv с реальными данными."
    )


# =========================
# Sidebar
# =========================

with st.sidebar:
    st.header("Фильтры")

    years = sorted(df["year"].dropna().astype(int).unique())

    selected_years = st.slider(
        "Период",
        min_value=min(years),
        max_value=max(years),
        value=(min(years), max(years)),
    )

    region_options = sorted(df["region_name"].dropna().unique())

    selected_regions = st.multiselect(
        "Регионы",
        region_options,
        default=region_options,
    )

    st.divider()

    st.markdown("**Режим данных**")
    st.write("DEMO" if is_demo else "REAL")

    st.markdown("**Ключевая оговорка**")
    st.write(
        "Модель не доказывает причинность. "
        "При малой панели результаты интерпретируются как статистические ассоциации."
    )


filtered = df[
    (df["year"].between(selected_years[0], selected_years[1]))
    & (df["region_name"].isin(selected_regions))
].copy()

latest_year = latest_year_value(filtered)
latest = filtered[filtered["year"] == latest_year] if latest_year else pd.DataFrame()


# =========================
# KPI
# =========================

k1, k2, k3, k4 = st.columns(4)

with k1:
    st.metric("Регионов в выборке", filtered["region_code"].nunique())

with k2:
    st.metric("Наблюдений", len(filtered))

with k3:
    st.metric("Последний год", latest_year if latest_year else "—")

with k4:
    if not latest.empty and "inv_pc" in latest.columns:
        st.metric("Медиана инвестиций на душу", fmt_num(latest["inv_pc"].median(), 0))
    else:
        st.metric("Медиана инвестиций на душу", "—")


# =========================
# Tabs
# =========================

tab_overview, tab_economy, tab_youth, tab_innovation, tab_relations, tab_model, tab_data = st.tabs(
    [
        "Обзор",
        "Экономика",
        "Молодежь",
        "Инновации",
        "Связи",
        "Модель",
        "Данные",
    ]
)


# =========================
# Overview
# =========================

with tab_overview:
    st.subheader("1. Обзор инвестиционной активности")

    c1, c2 = st.columns(2)

    with c1:
        fig = latest_year_bar(
            filtered,
            "inv_pc",
            "Инвестиции в основной капитал на душу населения",
            "Инвестиции на душу населения",
        )

        if fig:
            safe_plotly_chart(fig)
        else:
            st.info("Нет данных для графика inv_pc.")

    with c2:
        fig = time_line(
            filtered,
            "inv_pc",
            "Динамика инвестиций на душу населения",
            "Инвестиции на душу населения",
        )

        if fig:
            safe_plotly_chart(fig)
        else:
            st.info("Нет данных для динамики inv_pc.")

    fig = region_year_heatmap(
        filtered,
        "inv_pc",
        "Инвестиции на душу населения: регионы × годы",
        "Инвестиции на душу",
    )

    if fig:
        safe_plotly_chart(fig)


# =========================
# Economy
# =========================

with tab_economy:
    st.subheader("2. Экономический фон регионов")

    c1, c2 = st.columns(2)

    with c1:
        fig = latest_year_bar(
            filtered,
            "grp_pc",
            "ВРП на душу населения",
            "ВРП на душу населения",
        )

        if fig:
            safe_plotly_chart(fig)
        else:
            st.info("Нет данных для grp_pc.")

    with c2:
        fig = index_base_chart(
            filtered,
            "grp_pc",
            "Индекс ВРП на душу населения",
            "Индекс",
        )

        if fig:
            safe_plotly_chart(fig)
        else:
            st.info("Нет данных для индексного графика ВРП.")

    c3, c4 = st.columns(2)

    with c3:
        fig = latest_year_bar(
            filtered,
            "wage",
            "Среднемесячная заработная плата",
            "Заработная плата",
        )

        if fig:
            safe_plotly_chart(fig)
        else:
            st.info("Нет данных для wage.")

    with c4:
        fig = scatter_relation(
            filtered,
            "grp_pc",
            "inv_pc",
            "Связь ВРП на душу населения и инвестиций",
            "ВРП на душу населения",
            "Инвестиции на душу населения",
            size_col="youth_pop_15_29",
        )

        if fig:
            safe_plotly_chart(fig)
        else:
            st.info("Недостаточно данных для scatter grp_pc × inv_pc.")

    fig = index_base_chart(
        filtered,
        "wage",
        "Индекс заработной платы",
        "Индекс",
    )

    if fig:
        safe_plotly_chart(fig)


# =========================
# Youth
# =========================

with tab_youth:
    st.subheader("3. Молодежный рынок труда и демография")

    youth_problem_col = None
    youth_problem_label = None

    if "youth_unemp_rate" in filtered.columns:
        youth_problem_col = "youth_unemp_rate"
        youth_problem_label = "Молодежная безработица, %"
    elif "neet_15_24" in filtered.columns:
        youth_problem_col = "neet_15_24"
        youth_problem_label = "NEET 15–24, %"

    c1, c2 = st.columns(2)

    with c1:
        if youth_problem_col:
            fig = region_year_heatmap(
                filtered,
                youth_problem_col,
                f"{youth_problem_label}: регионы × годы",
                youth_problem_label,
            )

            if fig:
                safe_plotly_chart(fig)
            else:
                st.info(f"Нет данных для {youth_problem_col}.")
        else:
            st.info("Нет молодежного показателя безработицы или NEET.")

    with c2:
        if youth_problem_col:
            fig = latest_year_bar(
                filtered,
                youth_problem_col,
                youth_problem_label,
                youth_problem_label,
                ascending=True,
            )

            if fig:
                safe_plotly_chart(fig)

    c3, c4 = st.columns(2)

    with c3:
        fig = slope_chart(
            filtered,
            "youth_pop_15_29",
            "Изменение численности молодежи 15–29 лет",
            "Численность молодежи 15–29",
        )

        if fig:
            safe_plotly_chart(fig)
        else:
            st.info("Нет данных для youth_pop_15_29.")

    with c4:
        fig = region_year_heatmap(
            filtered,
            "youth_emp_rate",
            "Молодежная занятость: регионы × годы",
            "Уровень занятости молодежи",
        )

        if fig:
            safe_plotly_chart(fig)
        else:
            st.info("Нет данных для youth_emp_rate.")

    if youth_problem_col:
        fig = scatter_relation(
            filtered,
            youth_problem_col,
            "inv_pc",
            f"Связь {youth_problem_label.lower()} и инвестиций",
            youth_problem_label,
            "Инвестиции на душу населения",
            size_col="youth_pop_15_29",
        )

        if fig:
            safe_plotly_chart(fig)


# =========================
# Innovation
# =========================

with tab_innovation:
    st.subheader("4. Инновационная среда и образовательный потенциал")

    c1, c2 = st.columns(2)

    with c1:
        fig = latest_year_bar(
            filtered,
            "innov_index",
            "Индекс инновационной среды",
            "Индекс инновационной среды",
        )

        if fig:
            safe_plotly_chart(fig)
        else:
            st.info("Нет данных для innov_index.")

    with c2:
        fig = region_year_heatmap(
            filtered,
            "innov_index",
            "Индекс инновационной среды: регионы × годы",
            "Индекс",
        )

        if fig:
            safe_plotly_chart(fig)
        else:
            st.info("Нет данных для heatmap innov_index.")

    c3, c4 = st.columns(2)

    with c3:
        fig = scatter_relation(
            filtered,
            "innov_index",
            "inv_pc",
            "Связь инновационной среды и инвестиций",
            "Индекс инновационной среды",
            "Инвестиции на душу населения",
            size_col="youth_pop_15_29",
        )

        if fig:
            safe_plotly_chart(fig)
        else:
            st.info("Недостаточно данных для innov_index × inv_pc.")

    with c4:
        fig = latest_year_bar(
            filtered,
            "educ_index",
            "Индекс образовательного потенциала",
            "Индекс образования",
        )

        if fig:
            safe_plotly_chart(fig)
        else:
            st.info("Нет данных для educ_index.")

    fig = scatter_relation(
        filtered,
        "educ_index",
        "innov_index",
        "Связь образовательного потенциала и инновационной среды",
        "Индекс образования",
        "Индекс инновационной среды",
        size_col="inv_pc",
    )

    if fig:
        safe_plotly_chart(fig)


# =========================
# Relations
# =========================

with tab_relations:
    st.subheader("5. Связи между показателями")

    numeric_candidates = [
        "inv_pc",
        "grp_pc",
        "youth_pop_15_29",
        "youth_emp_rate",
        "youth_unemp_rate",
        "neet_15_24",
        "educ_index",
        "innov_index",
        "wage",
        "migration_rate",
    ]

    available_numeric = [col for col in numeric_candidates if col in filtered.columns]

    if len(available_numeric) >= 2:
        c1, c2 = st.columns(2)

        with c1:
            x_col = st.selectbox(
                "X-показатель",
                available_numeric,
                index=available_numeric.index("innov_index") if "innov_index" in available_numeric else 0,
            )

        with c2:
            y_col = st.selectbox(
                "Y-показатель",
                available_numeric,
                index=available_numeric.index("inv_pc") if "inv_pc" in available_numeric else 1,
            )

        fig = scatter_relation(
            filtered,
            x_col,
            y_col,
            f"Связь показателей: {x_col} × {y_col}",
            x_col,
            y_col,
            size_col="youth_pop_15_29" if "youth_pop_15_29" in filtered.columns else None,
        )

        if fig:
            safe_plotly_chart(fig)

        fig = correlation_heatmap(
            filtered,
            available_numeric,
        )

        if fig:
            safe_plotly_chart(fig)
    else:
        st.info("Недостаточно числовых показателей для анализа связей.")

    if "migration_rate" in filtered.columns:
        fig = migration_diverging_bar(filtered, "migration_rate")

        if fig:
            safe_plotly_chart(fig)


# =========================
# Model
# =========================

with tab_model:
    st.subheader("6. Результаты эконометрической модели")

    if COEF_PATH.exists():
        coef = pd.read_csv(COEF_PATH)

        st.markdown("### Таблица коэффициентов")
        st.dataframe(coef, width="stretch")

        fig = coefficient_plot(coef)

        if fig:
            safe_plotly_chart(fig)

        if STATS_PATH.exists():
            st.markdown("### Статистика модели")

            try:
                stats = json.loads(STATS_PATH.read_text(encoding="utf-8"))
                st.json(stats)
            except Exception as exc:
                st.warning(f"Не удалось прочитать model_stats.json: {exc}")
    else:
        st.warning(
            "Результаты модели пока не найдены. "
            "После сборки реального urfo_panel.csv запустите: "
            "`Rscript model/model_urfo_panel.R`"
        )

    st.info(
        "Важно: при малой панели 6 регионов × 6 лет модель используется как инструмент "
        "проверки статистических ассоциаций, а не как доказательство причинно-следственной связи."
    )


# =========================
# Data quality
# =========================

with tab_data:
    st.subheader("7. Контроль качества данных")

    missing = filtered.isna().sum().reset_index()
    missing.columns = ["column", "missing_count"]
    missing["missing_share"] = missing["missing_count"] / max(len(filtered), 1)

    st.markdown("### Пропуски по переменным")
    st.dataframe(
        missing.sort_values("missing_count", ascending=False),
        width="stretch",
    )

    fig = missingness_heatmap(filtered)

    if fig:
        safe_plotly_chart(fig)

    with st.expander("Исходные данные фильтра"):
        st.dataframe(filtered, width="stretch")

    with st.expander("Источники"):
        if sources.empty:
            st.info("Файл источников не найден или пуст.")
        else:
            st.dataframe(sources, width="stretch")