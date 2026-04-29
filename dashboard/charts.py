import pandas as pd
import plotly.express as px


def latest_year_bar(
    df: pd.DataFrame,
    value_col: str,
    title: str,
    label: str,
):
    latest_year = int(df["year"].max())
    latest = (
        df[df["year"] == latest_year]
        .dropna(subset=[value_col])
        .sort_values(value_col, ascending=True)
    )

    fig = px.bar(
        latest,
        x=value_col,
        y="region",
        orientation="h",
        text=value_col,
        title=f"{title}, {latest_year}",
        labels={
            value_col: label,
            "region": "Регион",
        },
    )

    fig.update_traces(texttemplate="%{text:.2f}", textposition="outside")
    fig.update_layout(height=420, margin=dict(l=20, r=40, t=60, b=20))
    return fig


def time_line(
    df: pd.DataFrame,
    value_col: str,
    title: str,
    label: str,
):
    fig = px.line(
        df.dropna(subset=[value_col]),
        x="year",
        y=value_col,
        color="region",
        markers=True,
        title=title,
        labels={
            "year": "Год",
            value_col: label,
            "region": "Регион",
        },
    )

    fig.update_layout(height=460, margin=dict(l=20, r=20, t=60, b=20))
    return fig


def index_2018_chart(
    df: pd.DataFrame,
    value_col: str,
    title: str,
):
    base_year = int(df["year"].min())

    base = (
        df[df["year"] == base_year][["region", value_col]]
        .rename(columns={value_col: "base_value"})
    )

    indexed = df.merge(base, on="region", how="left")
    indexed["index_2018"] = indexed[value_col] / indexed["base_value"] * 100

    fig = px.line(
        indexed.dropna(subset=["index_2018"]),
        x="year",
        y="index_2018",
        color="region",
        markers=True,
        title=f"{title}, {base_year} = 100",
        labels={
            "year": "Год",
            "index_2018": f"Индекс, {base_year}=100",
            "region": "Регион",
        },
    )

    fig.add_hline(y=100, line_dash="dash")
    fig.update_layout(height=460, margin=dict(l=20, r=20, t=60, b=20))
    return fig


def region_year_heatmap(
    df: pd.DataFrame,
    value_col: str,
    title: str,
    label: str,
):
    pivot = (
        df.pivot_table(
            index="region",
            columns="year",
            values=value_col,
            aggfunc="mean",
        )
        .sort_index()
    )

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

    fig.update_layout(height=430, margin=dict(l=20, r=20, t=60, b=20))
    return fig


def scatter_relation(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    x_label: str,
    y_label: str,
    size_col: str | None = None,
):
    data = df.dropna(subset=[x_col, y_col]).copy()

    fig = px.scatter(
        data,
        x=x_col,
        y=y_col,
        color="region",
        size=size_col if size_col and size_col in data.columns else None,
        hover_data=["year"],
        trendline="ols",
        title=title,
        labels={
            x_col: x_label,
            y_col: y_label,
            "region": "Регион",
            "year": "Год",
        },
    )

    fig.update_layout(height=500, margin=dict(l=20, r=20, t=60, b=20))
    return fig


def migration_diverging_bar(
    df: pd.DataFrame,
    value_col: str = "migration_rate",
):
    latest_year = int(df["year"].max())
    latest = (
        df[df["year"] == latest_year]
        .dropna(subset=[value_col])
        .sort_values(value_col, ascending=True)
    )

    fig = px.bar(
        latest,
        x=value_col,
        y="region",
        orientation="h",
        title=f"Миграционный прирост / отток, {latest_year}",
        labels={
            value_col: "Миграция",
            "region": "Регион",
        },
    )

    fig.add_vline(x=0, line_dash="dash")
    fig.update_layout(height=420, margin=dict(l=20, r=40, t=60, b=20))
    return fig


def slope_2018_2023(
    df: pd.DataFrame,
    value_col: str,
    title: str,
    label: str,
):
    years = sorted(df["year"].dropna().unique())
    if len(years) < 2:
        return time_line(df, value_col, title, label)

    start_year = int(min(years))
    end_year = int(max(years))

    data = df[df["year"].isin([start_year, end_year])].dropna(subset=[value_col])

    fig = px.line(
        data,
        x="year",
        y=value_col,
        color="region",
        markers=True,
        title=f"{title}: {start_year} → {end_year}",
        labels={
            "year": "Год",
            value_col: label,
            "region": "Регион",
        },
    )

    fig.update_xaxes(tickmode="array", tickvals=[start_year, end_year])
    fig.update_layout(height=450, margin=dict(l=20, r=20, t=60, b=20))
    return fig


def correlation_heatmap(
    df: pd.DataFrame,
    columns: list[str],
    title: str = "Корреляционная матрица показателей",
):
    existing = [col for col in columns if col in df.columns]
    corr = df[existing].corr(numeric_only=True)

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

    fig.update_layout(height=520, margin=dict(l=20, r=20, t=60, b=20))
    return fig