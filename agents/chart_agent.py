import pandas as pd
import plotly.express as px
import re


# Function 1: Detect chart type
def detect_chart_type(question):

    question = question.lower()

    chart_patterns = {

        "donut": r"\b(donut|doughnut)\b",

        "pie": r"\bpie\s*(chart|graph)?\b",

        "bar": r"\b(bar|column)\s*(chart|graph|plot)\b",

        "line": r"\bline\s*(chart|graph|plot)\b",

        "scatter": r"\bscatter\s*(plot|chart|graph)?\b",

        "histogram": r"\bhistogram\b",

        "box": r"\bbox\s*(plot|chart)\b",

        "area": r"\barea\s*(chart|graph|plot)\b"
    }

    for chart_type, pattern in chart_patterns.items():

        if re.search(pattern, question):

            return chart_type

    if re.search(
        r"\b(visualize|visualise|plot|chart|graph)\b",
        question
    ):

        return "auto"

    return None


# Function 2: Detect references to previous results
def use_previous_result(question):

    question = question.lower()

    patterns = [
        r"\bthis\b",
        r"\bthese\b",
        r"\bprevious result",
        r"\babove result",
        r"\bconvert it\b",
        r"\bplot it\b",
        r"\bvisualize it\b",
        r"\bvisualise it\b",
        r"\bshow it\b",
        r"\bsame data\b"
    ]

    return any(
        re.search(pattern, question)
        for pattern in patterns
    )


# Function 3: Identify suitable columns
def identify_columns(df):

    numerical = df.select_dtypes(
        include="number"
    ).columns.tolist()

    numerical = [

        col for col in numerical

        if not str(col).lower().endswith(
            ("_id", " id")
        )

        and str(col).lower() != "id"
    ]

    categorical = df.select_dtypes(
        include=[
            "object",
            "string",
            "category",
            "datetime"
        ]
    ).columns.tolist()

    return numerical, categorical


# Function 4: Recommend chart automatically
def recommend_chart(df):

    numerical, categorical = identify_columns(df)

    if categorical and numerical:

        return "bar"

    if len(numerical) >= 2:

        return "scatter"

    if len(numerical) == 1:

        return "histogram"

    return None


# Function 5: Generate interactive chart
def generate_chart(df, chart_type):

    if df.empty:

        raise ValueError(
            "No records available for visualisation."
        )

    numerical, categorical = identify_columns(df)

    if chart_type == "auto":

        chart_type = recommend_chart(df)

    if not numerical:

        raise ValueError(
            "A numerical measure is required."
        )

    if chart_type is None:

        raise ValueError(
            "Unable to identify a suitable chart."
        )

    x = categorical[0] if categorical else None

    y = numerical[0]

    fig = None

    # Bar Chart
    if chart_type == "bar":

        if x is None:

            raise ValueError(
                "Bar chart requires a category column."
            )

        fig = px.bar(
            df,
            x=x,
            y=y,
            color=x,
            text_auto=True,
            title=f"{y} by {x}"
        )

        fig.update_layout(
            showlegend=False
        )

    # Line Chart
    elif chart_type == "line":

        if x is None:

            raise ValueError(
                "Line chart requires an ordered "
                "dimension or date column."
            )

        data = df.sort_values(x)

        fig = px.line(
            data,
            x=x,
            y=y,
            markers=True,
            title=f"{y} by {x}"
        )

    # Pie and Donut Charts
    elif chart_type in ["pie", "donut"]:

        if x is None:

            raise ValueError(
                "A category column is required."
            )

        if (df[y] < 0).any() or df[y].sum() <= 0:

            raise ValueError(
                "Pie charts require non-negative "
                "values with a positive total."
            )

        hole_size = (
            0.5 if chart_type == "donut"
            else 0
        )

        fig = px.pie(
            df,
            names=x,
            values=y,
            hole=hole_size,
            title=f"{y} contribution by {x}"
        )

        fig.update_traces(
            textinfo="percent+label"
        )

    # Scatter Plot
    elif chart_type == "scatter":

        if len(numerical) < 2:

            raise ValueError(
                "Scatter plot requires two "
                "numerical columns."
            )

        fig = px.scatter(
            df,
            x=numerical[0],
            y=numerical[1],
            color=x,
            title=(
                f"{numerical[0]} vs "
                f"{numerical[1]}"
            )
        )

        fig.update_traces(
            marker=dict(size=10)
        )

    # Histogram
    elif chart_type == "histogram":

        fig = px.histogram(
            df,
            x=y,
            nbins=20,
            marginal="box",
            title=f"Distribution of {y}"
        )

    # Box Plot
    elif chart_type == "box":

        fig = px.box(
            df,
            x=x,
            y=y,
            color=x,
            points="outliers",
            title=f"Outlier Analysis of {y}"
        )

    # Area Chart
    elif chart_type == "area":

        if x is None:

            raise ValueError(
                "Area chart requires an "
                "ordered dimension."
            )

        fig = px.area(
            df.sort_values(x),
            x=x,
            y=y,
            title=f"{y} by {x}"
        )

    if fig is None:

        raise ValueError(
            "Unsupported chart type."
        )

    fig.update_layout(
        height=500,
        title_font_size=20,
        margin=dict(
            l=40,
            r=40,
            t=80,
            b=40
        )
    )

    return fig


# Function 6: Convert chart request
# into a data retrieval question
def prepare_chart_question(question):

    return f"""
    Retrieve the data required to create
    the following visualisation:

    {question}

    Return only the necessary columns.

    For category comparisons, calculate
    the requested aggregation by category.

    For sales, profit and revenue comparisons,
    use SUM unless another aggregation is requested.

    For histograms and box plots,
    return individual observations.

    For scatter plots,
    return the requested numerical columns.

    For time trends, return the date
    and requested measure in chronological order.

    Do not generate chart code.
    Generate SQL to retrieve the chart data.
    """
# Function 7: Prepare aggregated chart data
def prepare_aggregated_chart_data(df, question):

    question = question.lower().strip()

    columns = {
        str(col).strip().lower(): col
        for col in df.columns
    }

    # Supported business measures
    measures = {
        "sales": "sales",
        "profit": "profit",
        "revenue": "revenue",
        "quantity": "quantity",
        "discount": "discount"
    }

    # Supported dimensions
    dimensions = {
        "categories": "category",
        "category": "category",
        "cities": "city",
        "city": "city",
        "regions": "region",
        "region": "region",
        "products": "product",
        "product": "product",
        "customers": "customer_name",
        "customer": "customer_name",
        "states": "state",
        "state": "state"
    }

    # Leave complex requests to SQL Agent
    if re.search(
        r"\b(margin|percentage|ratio|growth|top|bottom|"
        r"where|excluding|between|above|below|only|"
        r"greater|less|filter|monthly|yearly|"
        r"january|february|march|april|may|june|"
        r"july|august|september|october|november|"
        r"december)\b",
        question
    ):

        return None

    # Identify measure
    selected_measures = [

        columns[value]

        for key, value in measures.items()

        if re.search(
            rf"\b{re.escape(key)}\b",
            question
        )

        and value in columns
    ]

    # Identify dimension
    selected_dimensions = [

        columns[value]

        for key, value in dimensions.items()

        if re.search(
            rf"\b{re.escape(key)}\b",
            question
        )

        and value in columns
    ]

    # Require exactly one measure and dimension
    if (
        len(selected_measures) != 1
        or len(selected_dimensions) != 1
    ):

        return None

    measure = selected_measures[0]

    dimension = selected_dimensions[0]

    # Validate numerical measure
    if not pd.api.types.is_numeric_dtype(df[measure]):

        return None

    # Identify aggregation
    if re.search(r"\b(average|mean)\b", question):

        aggregation = "mean"

    elif "median" in question:

        aggregation = "median"

    elif "maximum" in question:

        aggregation = "max"

    elif "minimum" in question:

        aggregation = "min"

    elif "count" in question:

        aggregation = "count"

    else:

        aggregation = "sum"

    # Group the dataset
    grouped = df.groupby(
        dimension,
        dropna=False,
        observed=True
    )[measure]

    # Calculate results
    if aggregation == "sum":

        result = grouped.sum(
            min_count=1
        ).reset_index()

    else:

        result = grouped.agg(
            aggregation
        ).reset_index()

    # Sort and rename
    result = result.sort_values(
        measure,
        ascending=False
    ).reset_index(drop=True)

    result = result.rename(
        columns={
            measure: f"{aggregation}_{measure}"
        }
    )

    return {

        "result": result,

        "sql": None,

        "warnings": [],

        "truncated": False,

        "explanation": (
            f"Calculated {aggregation} of "
            f"{measure} grouped by {dimension} "
            "using Pandas."
        )
    }