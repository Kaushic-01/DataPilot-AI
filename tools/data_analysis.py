import pandas as pd
import numpy as np


# Function 1: Identify numerical measures
def get_numeric_data(df):

    numeric_df = df.select_dtypes(
        include="number"
    ).copy()

    # Exclude common identifier columns
    id_columns = [
        col for col in numeric_df.columns
        if str(col).lower().strip().endswith(
            ("_id", " id")
        )
        or str(col).lower().strip() == "id"
    ]

    return numeric_df.drop(columns=id_columns)


# Function 2: Numerical analysis
def numerical_analysis(df):

    numeric_df = get_numeric_data(df)

    if numeric_df.empty:
        return pd.DataFrame()

    summary = numeric_df.describe().T

    summary["median"] = numeric_df.median()
    summary["variance"] = numeric_df.var()
    summary["skewness"] = numeric_df.skew()
    summary["kurtosis"] = numeric_df.kurt()

    return summary.round(2)


# Function 3: Categorical analysis
def categorical_analysis(df):

    categorical_df = df.select_dtypes(
        include=["object", "string", "category"]
    )

    results = []

    for col in categorical_df.columns:

        counts = df[col].value_counts()

        if counts.empty:
            continue

        results.append({

            "Column": col,

            "Unique Values": df[col].nunique(),

            "Most Frequent": counts.index[0],

            "Frequency": counts.iloc[0],

            "Percentage": round(
                counts.iloc[0] / len(df) * 100,
                2
            )
        })

    return pd.DataFrame(results)


# Function 4: Outlier detection using IQR
def detect_outliers(df):

    numeric_df = get_numeric_data(df)

    results = []

    for col in numeric_df.columns:

        values = numeric_df[col].dropna()

        if values.empty:
            continue

        Q1 = values.quantile(0.25)

        Q3 = values.quantile(0.75)

        IQR = Q3 - Q1

        lower_bound = Q1 - 1.5 * IQR

        upper_bound = Q3 + 1.5 * IQR

        outliers = values[
            (values < lower_bound) |
            (values > upper_bound)
        ]

        results.append({

            "Column": col,

            "Q1": round(Q1, 2),

            "Q3": round(Q3, 2),

            "IQR": round(IQR, 2),

            "Lower Bound": round(lower_bound, 2),

            "Upper Bound": round(upper_bound, 2),

            "Outlier Count": len(outliers),

            "Outlier Percentage": round(
                len(outliers) / len(values) * 100,
                2
            )
        })

    return pd.DataFrame(results)


# Function 5: Skewness analysis
def skewness_analysis(df):

    numeric_df = get_numeric_data(df)

    results = []

    for col in numeric_df.columns:

        values = numeric_df[col].dropna()

        if len(values) < 3 or values.nunique() < 2:

            interpretation = "Insufficient variation"
            skew = np.nan

        else:

            skew = values.skew()

            if skew > 1:

                interpretation = "Highly Right Skewed"

            elif skew >= 0.5:

                interpretation = "Moderately Right Skewed"

            elif skew < -1:

                interpretation = "Highly Left Skewed"

            elif skew <= -0.5:

                interpretation = "Moderately Left Skewed"

            else:

                interpretation = "Approximately Symmetric"

        results.append({

            "Column": col,

            "Skewness": round(skew, 3),

            "Interpretation": interpretation
        })

    return pd.DataFrame(results)


# Function 6: Correlation analysis
def correlation_analysis(df):

    numeric_df = get_numeric_data(df)

    if numeric_df.shape[1] < 2:
        return pd.DataFrame()

    return numeric_df.corr().round(3)


# Function 7: Automatic business KPIs
def business_kpis(df):

    kpis = {}

    data = df.copy()

    data.columns = [
        str(col).strip().lower().replace(" ", "_")
        for col in data.columns
    ]

    if data.columns.duplicated().any():
        return kpis

    numeric = data.select_dtypes(include="number")

    if "sales" in numeric.columns:

        total_sales = numeric["sales"].sum(min_count=1)

        if pd.notna(total_sales):

            kpis["Total Sales"] = total_sales

            kpis["Average Sales"] = numeric["sales"].mean()

    if "profit" in numeric.columns:

        total_profit = numeric["profit"].sum(min_count=1)

        if pd.notna(total_profit):

            kpis["Total Profit"] = total_profit

    if "sales" in numeric.columns and "profit" in numeric.columns:

        complete = numeric[["sales", "profit"]].dropna()

        total_sales = complete["sales"].sum()

        if total_sales != 0:

            kpis["Profit Margin (%)"] = (
                complete["profit"].sum() /
                total_sales
            ) * 100

    if "quantity" in numeric.columns:

        quantity = numeric["quantity"].sum(min_count=1)

        if pd.notna(quantity):
            kpis["Total Quantity"] = quantity

    if "customer_id" in data.columns:

        kpis["Unique Customers"] = (
            data["customer_id"].nunique()
        )

    return kpis


# Function 8: Generate automated observations
def generate_insights(df):

    insights = []

    numeric_df = get_numeric_data(df)

    insights.append(
        f"The dataset contains {len(df):,} rows "
        f"and {df.shape[1]} columns."
    )

    missing = int(df.isnull().sum().sum())

    insights.append(
        f"There are {missing:,} missing values."
    )

    duplicates = int(df.duplicated().sum())

    insights.append(
        f"There are {duplicates:,} duplicate rows."
    )

    # Outlier observations
    outliers = detect_outliers(df)

    if not outliers.empty:

        for _, row in outliers.iterrows():

            if row["Outlier Count"] > 0:

                insights.append(
                    f"{row['Column']} contains "
                    f"{int(row['Outlier Count'])} "
                    f"potential outliers."
                )

    # Correlation observations
    correlation = numeric_df.corr()

    columns = correlation.columns

    for i in range(len(columns)):

        for j in range(i + 1, len(columns)):

            value = correlation.iloc[i, j]

            if pd.notna(value) and abs(value) >= 0.7:

                direction = (
                    "positive" if value > 0
                    else "negative"
                )

                insights.append(
                    f"{columns[i]} and {columns[j]} "
                    f"have a strong {direction} "
                    f"correlation of {value:.2f}."
                )

    return insights
