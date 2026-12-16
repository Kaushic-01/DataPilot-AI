import pandas as pd


# Tool 1: Dataset overview
def dataset_overview(df):

    return pd.DataFrame({

        "Metric": [
            "Total Rows",
            "Total Columns",
            "Missing Values",
            "Duplicate Rows"
        ],

        "Value": [
            len(df),
            df.shape[1],
            int(df.isnull().sum().sum()),
            int(df.duplicated().sum())
        ]
    })


# Tool 2: Missing value analysis
def missing_analysis(df):

    result = pd.DataFrame({

        "Column": df.columns,

        "Missing Values": df.isnull().sum().values,

        "Missing Percentage": (
            df.isnull().mean() * 100
        ).round(2).values
    })

    return result.sort_values(
        "Missing Values",
        ascending=False
    )


# Tool 3: Numerical aggregation
def calculate_metric(df, column, aggregation):

    if column not in df.columns:
        raise ValueError("Invalid column selected.")

    if not pd.api.types.is_numeric_dtype(df[column]):
        raise ValueError("Select a numerical column.")

    operations = {
        "sum": lambda s: s.sum(min_count=1),
        "mean": lambda s: s.mean(),
        "median": lambda s: s.median(),
        "max": lambda s: s.max(),
        "min": lambda s: s.min(),
        "count": lambda s: s.count()
    }

    if aggregation not in operations:
        raise ValueError("Invalid aggregation.")

    value = operations[aggregation](df[column])

    return pd.DataFrame({

        "Column": [column],

        "Aggregation": [aggregation],

        "Result": [value]
    })


# Tool 4: Group-wise analysis
def group_analysis(
    df,
    group_by,
    column,
    aggregation
):

    if group_by not in df.columns:
        raise ValueError("Invalid grouping column.")

    if column not in df.columns:
        raise ValueError("Invalid measure.")

    if group_by == column:
        raise ValueError(
            "Grouping and measure columns must differ."
        )

    if not pd.api.types.is_numeric_dtype(df[column]):
        raise ValueError("Measure must be numerical.")

    allowed = [
        "sum",
        "mean",
        "median",
        "max",
        "min",
        "count"
    ]

    if aggregation not in allowed:
        raise ValueError("Invalid aggregation.")

    grouped = df.groupby(
        group_by,
        dropna=False,
        observed=True
    )[column]

    if aggregation == "sum":

        result = grouped.sum(
            min_count=1
        ).reset_index()

    else:

        result = grouped.agg(
            aggregation
        ).reset_index()

    result = result.sort_values(
        column,
        ascending=False
    )

    return result.reset_index(drop=True)


# Tool 5: Top records
def top_records(df, column, limit=5):

    if column not in df.columns:
        raise ValueError("Invalid column.")

    if not pd.api.types.is_numeric_dtype(df[column]):
        raise ValueError("Select a numerical column.")

    limit = max(1, min(int(limit), 100))

    return df.nlargest(limit, column)


# Tool 6: Bottom records
def bottom_records(df, column, limit=5):

    if column not in df.columns:
        raise ValueError("Invalid column.")

    if not pd.api.types.is_numeric_dtype(df[column]):
        raise ValueError("Select a numerical column.")

    limit = max(1, min(int(limit), 100))

    return df.nsmallest(limit, column)


# Tool 7: Correlation
def correlation_tool(df, column, second_column):

    if column not in df.columns:
        raise ValueError("Invalid first column.")

    if second_column not in df.columns:
        raise ValueError("Invalid second column.")

    if column == second_column:
        raise ValueError("Choose two different columns.")

    for col in [column, second_column]:

        if not pd.api.types.is_numeric_dtype(df[col]):

            raise ValueError(
                "Both columns must be numerical."
            )

    pairs = df[
        [column, second_column]
    ].dropna()

    correlation = pairs[column].corr(
        pairs[second_column]
    )

    return pd.DataFrame({

        "First Column": [column],

        "Second Column": [second_column],

        "Correlation": [round(correlation, 4)],

        "Valid Pairs": [len(pairs)]
    })


# Tool 8: Duplicate records
def duplicate_analysis(df):

    return df[
        df.duplicated(keep=False)
    ].copy()


# Tool 9: Unique values
def unique_analysis(df, column):

    if column not in df.columns:

        raise ValueError("Invalid column.")

    return pd.DataFrame({

        "Column": [column],

        "Unique Values": [df[column].nunique()]
    })