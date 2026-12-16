import pandas as pd


# Function 1: Load the dataset
def load_data(file):

    file_name = file.name.lower()

    if file_name.endswith(".csv"):
        df = pd.read_csv(file)

    elif file_name.endswith(".xlsx"):
        df = pd.read_excel(file)

    else:
        raise ValueError("Unsupported file format")

    return df


# Function 2: Understand the dataset
def get_data_overview(df):

    overview = {
        "Total Rows": df.shape[0],
        "Total Columns": df.shape[1],
        "Missing Values": int(df.isnull().sum().sum()),
        "Duplicate Rows": int(df.duplicated().sum()),
        "Numerical Columns": df.select_dtypes(
            include="number"
        ).columns.tolist(),
        "Categorical Columns": df.select_dtypes(
            include=["object", "string", "category"]
        ).columns.tolist()
    }

    return overview


# Function 3: Generate column-level information
def get_column_info(df):

    column_info = pd.DataFrame({
        "Column Name": df.columns,
        "Data Type": df.dtypes.astype(str).values,
        "Non Null Count": df.count().values,
        "Missing Values": df.isnull().sum().values,
        "Missing Percentage": (
            df.isnull().mean() * 100
        ).round(2).values,
        "Unique Values": df.nunique().values
    })

    return column_info


# Function 4: Generate statistical summary
def get_statistics(df):

    return df.describe(include="all").T