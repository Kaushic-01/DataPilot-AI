import pandas as pd
import plotly.express as px

from tools.data_analysis import get_numeric_data


# Function 1: Aggregate data
def aggregate_data(df, x, y, aggregation):

    methods = {
        "Sum": "sum",
        "Average": "mean",
        "Median": "median",
        "Count": "count",
        "Maximum": "max",
        "Minimum": "min"
    }

    method = methods[aggregation]

    grouped = (
        df.dropna(subset=[x, y])
        .groupby(x, observed=True)[y]
        .agg(method)
        .reset_index()
    )

    return grouped


# Function 2: Bar Chart
def bar_chart(df, x, y, aggregation):

    data = aggregate_data(df, x, y, aggregation)

    data = data.sort_values(
        by=y,
        ascending=False
    )

    fig = px.bar(
        data,
        x=x,
        y=y,
        color=x,
        text_auto=".2s",
        title=f"{aggregation} of {y} by {x}"
    )

    fig.update_layout(
        showlegend=False,
        height=500
    )

    return fig


# Function 3: Line Chart
def line_chart(df, x, y, aggregation):

    data = aggregate_data(df, x, y, aggregation)

    data = data.sort_values(by=x)

    fig = px.line(
        data,
        x=x,
        y=y,
        markers=True,
        title=f"{aggregation} of {y} by {x}"
    )

    fig.update_traces(
        line=dict(width=3)
    )

    return fig


# Function 4: Pie Chart
def pie_chart(df, x, y, aggregation):

    data = aggregate_data(df, x, y, aggregation)

    validate_proportions(data, y)

    fig = px.pie(
        data,
        names=x,
        values=y,
        title=f"{y} contribution by {x}"
    )

    fig.update_traces(
        textinfo="percent+label"
    )

    return fig


# Function 5: Donut Chart
def donut_chart(df, x, y, aggregation):

    data = aggregate_data(df, x, y, aggregation)

    validate_proportions(data, y)

    fig = px.pie(
        data,
        names=x,
        values=y,
        hole=0.5,
        title=f"{y} contribution by {x}"
    )

    fig.update_traces(
        textinfo="percent+label"
    )

    return fig


# Function 6: Histogram
def histogram(df, column, bins):

    fig = px.histogram(
        df,
        x=column,
        nbins=bins,
        marginal="box",
        title=f"Distribution of {column}",
        color_discrete_sequence=["#00B4D8"]
    )

    return fig


# Function 7: Scatter Plot
def scatter_plot(df, x, y, color=None):

    fig = px.scatter(
        df,
        x=x,
        y=y,
        color=color,
        opacity=0.8,
        title=f"{x} vs {y}"
    )

    fig.update_traces(
        marker=dict(size=10)
    )

    return fig


# Function 8: Box Plot
def box_plot(df, y, x=None):

    fig = px.box(
        df,
        x=x,
        y=y,
        color=x,
        points="outliers",
        title=f"Distribution and Outliers of {y}"
    )

    return fig


# Function 9: Correlation Heatmap
def correlation_heatmap(df):

    numerical_df = get_numeric_data(df)

    if numerical_df.shape[1] < 2:

        raise ValueError(
            "At least two numerical measures are required."
        )

    correlation = numerical_df.corr()

    fig = px.imshow(
        correlation,
        text_auto=".4f",
        color_continuous_scale="RdBu_r",
        zmin=-1,
        zmax=1,
        aspect="auto",
        title="Correlation Heatmap"
    )

    return fig


# Function 10: Treemap
def treemap(df, x, y, aggregation):

    data = aggregate_data(df, x, y, aggregation)

    validate_proportions(data, y)

    fig = px.treemap(
        data,
        path=[x],
        values=y,
        color=y,
        color_continuous_scale="Blues",
        title=f"{aggregation} of {y} by {x}"
    )

    return fig


# Function 11: Area Chart
def area_chart(df, x, y, aggregation):

    data = aggregate_data(df, x, y, aggregation)

    data = data.sort_values(by=x)

    fig = px.area(
        data,
        x=x,
        y=y,
        title=f"{aggregation} of {y} by {x}"
    )

    return fig


# Function 12: Validate proportional charts
def validate_proportions(data, column):

    if data.empty or data[column].sum() <= 0:

        raise ValueError(
            "A positive total is required for this chart."
        )

    if (data[column] < 0).any():

        raise ValueError(
            "This chart does not support negative values."
        )


# Function 13: Automatic chart recommendations
def recommend_charts(df):

    numerical = get_numeric_data(df).columns.tolist()

    categorical = df.select_dtypes(
        include=["object", "string", "category"]
    ).columns.tolist()

    recommendations = []

    for col in categorical:

        unique_count = df[col].nunique()

        if 2 <= unique_count <= 10 and numerical:

            recommendations.append(
                f"Bar Chart: Compare {numerical[0]} by {col}"
            )

        if 2 <= unique_count <= 6 and numerical:

            if (df[numerical[0]].dropna() >= 0).all():

                recommendations.append(
                    f"Pie Chart: Explore {numerical[0]} "
                    f"contribution by {col}"
                )

    for col in numerical:

        recommendations.append(
            f"Histogram: Understand the distribution of {col}"
        )

        recommendations.append(
            f"Box Plot: Identify potential outliers in {col}"
        )

    if len(numerical) >= 2:

        recommendations.append(
            f"Scatter Plot: Explore {numerical[0]} "
            f"vs {numerical[1]}"
        )

        recommendations.append(
            "Heatmap: Analyse numerical correlations"
        )

    return recommendations