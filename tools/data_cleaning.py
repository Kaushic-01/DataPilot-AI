import pandas as pd
import re


# Standardise column names
def clean_column_names(df):

    df = df.copy()

    names = [
        re.sub(r"\W+", "_", str(col).strip().lower()).strip("_")
        for col in df.columns
    ]

    if len(names) != len(set(names)) or "" in names:
        raise ValueError(
            "Column cleaning creates duplicate or empty names."
        )

    df.columns = names

    return df


# Remove unnecessary spaces
def remove_whitespace(df):

    df = df.copy()

    text_columns = df.select_dtypes(
        include=["object", "string"]
    ).columns

    for col in text_columns:

        df[col] = df[col].map(
            lambda value: value.strip()
            if isinstance(value, str)
            else value
        )

        df[col] = df[col].replace("", pd.NA)

    return df


# Remove duplicate records
def remove_duplicates(df):

    return df.drop_duplicates().reset_index(drop=True)


# Handle numerical missing values
def fill_numerical_missing(df, method):

    df = df.copy()

    numerical_columns = df.select_dtypes(
        include="number"
    ).columns

    for col in numerical_columns:

        if not df[col].isna().any():
            continue

        if method == "Mean":
            df[col] = df[col].fillna(df[col].mean())

        elif method == "Median":
            df[col] = df[col].fillna(df[col].median())

        elif method == "Zero":
            df[col] = df[col].fillna(0)

    return df


# Handle categorical missing values
def fill_categorical_missing(df, method):

    df = df.copy()

    categorical_columns = df.select_dtypes(
        include=["object", "string"]
    ).columns

    for col in categorical_columns:

        if method == "Mode":

            mode = df[col].mode()

            if not mode.empty:
                df[col] = df[col].fillna(mode.iloc[0])

        elif method == "Unknown":

            df[col] = df[col].fillna("Unknown")

    return df


# Remove rows containing missing values
def remove_missing_rows(df):

    return df.dropna().reset_index(drop=True)


# Generate cleaning report
def cleaning_report(original_df, cleaned_df):

    report = pd.DataFrame({

        "Parameter": [
            "Total Rows",
            "Total Columns",
            "Missing Values",
            "Duplicate Rows"
        ],

        "Before Cleaning": [
            original_df.shape[0],
            original_df.shape[1],
            original_df.isnull().sum().sum(),
            original_df.duplicated().sum()
        ],

        "After Cleaning": [
            cleaned_df.shape[0],
            cleaned_df.shape[1],
            cleaned_df.isnull().sum().sum(),
            cleaned_df.duplicated().sum()
        ]
    })

    return report