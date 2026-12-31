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
def workspace_app():
    """Seed a fresh signed-in session before the first Streamlit run."""
    import time
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                            default_timeout=30)
    app.session_state["_dp_email"] = "workspace@example.invalid"
    app.session_state["_dp_until"] = time.time() + 3600
    return app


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
