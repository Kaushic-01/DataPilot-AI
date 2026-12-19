import os

# Use the lazy provider adapter during collection. Tests replace model calls.
os.environ["LLM_PROVIDER"] = "groq"

from pathlib import Path

import pandas as pd
import pytest

from tools.data_cleaning import (
    clean_column_names, remove_whitespace, remove_duplicates,
    fill_numerical_missing, fill_categorical_missing,
)


@pytest.fixture
def raw():
    return pd.read_csv(Path(__file__).resolve().parents[1] / "data" / "dirty_sales.csv")


@pytest.fixture
def cleaned(raw):
    return (raw.pipe(clean_column_names)
            .pipe(remove_whitespace)
            .pipe(remove_duplicates)
            .pipe(fill_numerical_missing, "Median")
            .pipe(fill_categorical_missing, "Mode"))
