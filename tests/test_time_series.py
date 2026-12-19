from io import BytesIO

import pandas as pd
import pytest
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from agents.time_series import (candidates, prepare, parse_dates, periods, seasonal_profile,
                                trend_text, insight, export)


@pytest.fixture
def sales():
    return pd.DataFrame({"order_date": pd.date_range("2023-01-01", periods=36, freq="MS"),
                         "sales": list(range(1, 13))*3})


def test_date_formats():
    d = pd.Series(["2024-03-04", "04/03/2024", "bad", "2024-03-03T23:00:00-02:00"])
    dates = parse_dates(d, True)
    assert dates.isna().sum() == 1
    assert dates.dropna().eq(pd.Timestamp("2024-03-04")).all()
    assert candidates(pd.DataFrame({"value": d, "id": range(4)})) == ["value"]


@pytest.mark.parametrize("freq,expected", [("Daily", 366), ("Weekly", 53), ("Monthly", 12), ("Yearly", 1)])
def test_intervals(freq, expected):
    d = pd.DataFrame({"day": pd.date_range("2024-01-01", "2024-12-31"), "x": 1})
    v = periods(prepare(d, "day", "x"), freq, "Sum", 3)
    assert len(v) == expected and v.Value.sum() == 366
    if freq == "Weekly":
        assert v.Period.iloc[0] == "2024-01-01/2024-01-07"


def test_gaps_and_growth(sales):
    t = periods(prepare(sales.drop(index=22), "order_date", "sales"), "Monthly", "Sum", 3)
    assert pd.isna(t.Value.iloc[22]) and t.Rows.iloc[22] == 0
    assert pd.isna(t["MoM (%)"].iloc[23])
    assert pd.isna(t["Moving average"].iloc[24])
    assert pd.isna(t["YoY (%)"].iloc[34])
    assert t["YoY (%)"].iloc[35] == 0
    assert t["MoM (%)"].iloc[35] == pytest.approx(100/11)


def test_undefined_growth(sales):
    sales.loc[0:2, "sales"] = [0, -2, 10]
    t = periods(prepare(sales, "order_date", "sales"), "Monthly", "Sum", 3)
    assert t["MoM (%)"].iloc[:3].isna().all()


def test_invalid_rows():
    data = pd.DataFrame({"day":["2024-01-02", "bad", "2024-01-02", "2024-01-02"],
                         "amount":[1, 2, float("inf"), 7]})
    rows = prepare(data, "day", "amount")
    assert len(rows) == 2
    assert periods(rows, "Daily", "Average", 2).Value.iloc[0] == 4
    with pytest.raises(ValueError):
        prepare(data.iloc[1:3], "day", "amount")


def test_seasonality(sales):
    m = periods(prepare(sales, "order_date", "sales"), "Monthly", "Sum", 3)
    p = seasonal_profile(m)
    assert p.Index.mean() == pytest.approx(100)
    assert p.Years.iloc[0] == 3
    assert seasonal_profile(m.iloc[:23]).empty
    assert "Dec" in trend_text(m, m, p, 3)["season"]


def test_export(sales):
    m = periods(prepare(sales, "order_date", "sales"), "Monthly", "Sum", 3)
    w = load_workbook(BytesIO(export(m, m, seasonal_profile(m), {"Measure":"=1+1"})))
    assert len(w.sheetnames) == 4
    assert w["Settings"]["B2"].data_type == "s"
    assert w["Monthly growth"]["F14"].value == 0


def test_ai_ranking():
    facts = {"trend":"Checked", "growth":"Verified"}
    assert insight(facts, lambda _: '["growth","trend"]') == ["Verified","Checked"]
    with pytest.raises(ValueError):
        insight(facts, lambda _: '["invented","growth"]')


def test_screen(sales, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER","groq")
    app = AppTest.from_string("""
import streamlit as st
from agents.time_series import render_series
render_series(st.session_state.data, False)
""", default_timeout=30)
    app.session_state["data"] = sales
    app.run()
    assert not app.exception
    assert app.metric[0].value == "12.00"
    assert len(app.get("download_button")) == 1
    app.selectbox[2].select("Weekly").run()
    assert not app.exception
    assert app.metric[0].value == "12.00"
