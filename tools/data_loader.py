import pandas as pd


from tools.upload_limits import read_frame as load_data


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