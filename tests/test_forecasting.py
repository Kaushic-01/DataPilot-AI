from io import BytesIO

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from agents.forecasting import evaluate, monthly, predict, scores, workbook, MODELS


@pytest.fixture(scope="module")
def history():
    return pd.Series(np.tile(np.arange(1., 13.), 4),
                     index=pd.period_range("2022-01", periods=48, freq="M"))


@pytest.fixture(scope="module")
def result(history):
    return evaluate(history, 12)


def test_horizon_and_model_selection(result):
    f = result["Forecast"]
    assert len(f) == 12
    assert (f.Month.iloc[0], f.Month.iloc[-1]) == ("2026-01", "2026-12")
    assert result["Model comparison"].Model.iloc[0] == "Seasonal naive"
    assert (f.Lower <= f.Forecast).all() and (f.Upper >= f.Forecast).all()
    assert (f.Forecast == np.arange(1, 13)).all()


def test_validation_dates(result):
    t = result["Validation"]
    assert t.Through.nunique() == 12
    assert len(t) == 144
    assert (t.Through < t.Target).all()
    assert t.Target.max() == "2025-12"


def test_no_future_input(history, result):
    altered = history.copy()
    altered.iloc[-12:] = 99999
    t = result["Validation"].tail(12)
    for model, values in predict(altered.iloc[:-12].to_numpy(), 12).items():
        np.testing.assert_allclose(t[model], values)


@pytest.mark.parametrize("h", [0, 13])
def test_bad_horizon(history, h):
    with pytest.raises(ValueError):
        evaluate(history, h)


def test_short_and_gapped(history):
    with pytest.raises(ValueError, match="43 months"):
        evaluate(history[:42], 12)
    with pytest.raises(ValueError, match="consecutive"):
        evaluate(history.drop(history.index[10]), 6)


def test_monthly_coverage():
    rows = pd.DataFrame({"date": pd.to_datetime(["2024-01-01", "2024-02-02", "2024-04-01", "2024-05-01"]),
                         "amount": [1, 2, 4, 5]})
    s = monthly(rows, True, True)
    assert len(s) == 3 and pd.isna(s.iloc[1])
    with pytest.raises(ValueError, match="Missing"):
        evaluate(s, 1)


def test_error_metrics():
    m = scores([0, 10], [3, 6])
    assert m["MAE"] == 3.5
    assert m["RMSE"] == pytest.approx(np.sqrt(12.5))
    assert m["WAPE (%)"] == 70
    assert np.isnan(scores([0], [1])["WAPE (%)"])


def test_constant_baselines():
    for key, values in predict(np.ones(30), 1).items():
        assert key in MODELS
        np.testing.assert_allclose(values, [1])


def test_export(result):
    w = load_workbook(BytesIO(workbook(result, {"Measure": "=1+1"})))
    assert len(w.sheetnames) == 6
    assert w["Forecast"].max_row == 13
    assert len(w["Forecast"]._charts) == 1
    assert w["Settings"]["B2"].data_type == "s"


def test_screen(history):
    app = AppTest.from_string("""
import streamlit as st
from agents.forecasting import render_forecast
render_forecast(st.session_state.rows, False)
""", default_timeout=40)
    app.session_state["rows"] = pd.DataFrame({"order_date": history.index.to_timestamp(),
                                              "sales": history.values})
    app.run()
    app.checkbox[-1].uncheck().run()
    app.button[0].click().run()
    assert not app.exception
    assert app.metric[0].value == "Seasonal naive"
    assert len(app.get("download_button")) == 1
    app.slider[0].set_value(3).run()
    assert not app.get("download_button")
