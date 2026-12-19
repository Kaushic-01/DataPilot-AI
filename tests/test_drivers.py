import pandas as pd
import pytest
from agents.driver_agent import analyze, chat_driver, SALES, LOSS, CHANGE, MARGIN


def test_gap(cleaned):
    table, col, _, _ = analyze(cleaned, MARGIN, "city", "Technology")
    assert table[col].sum() == pytest.approx(100*(22250/145000-32300/171000))
    assert table.iloc[0]["Group"] == "Delhi"
    assert table.set_index("Group").loc["Chennai", col] > 0


def test_sales(cleaned):
    table, col, _, _ = analyze(cleaned, SALES, "customer_id")
    assert table[col].sum() == 316000
    assert table["Share (%)"].sum() == pytest.approx(100)


def test_losses():
    df = pd.DataFrame({"category":["A","A","B"], "profit":[-50,100,-10]})
    table, col, _, _ = analyze(df, LOSS, "category")
    assert table[col].tolist() == [50,10]
    assert table["Net profit"].tolist() == [50,-10]


def test_dates():
    df = pd.DataFrame({"date":["2026-01-01","2026-02-01","bad"],
                       "city":["A","B","C"],"sales":[100,60,55]})
    table, col, _, _ = analyze(df, CHANGE, "city", date="date")
    assert table[col].tolist() == [-100,60]


def test_invalid_focus(cleaned):
    with pytest.raises(ValueError):
        analyze(cleaned[cleaned.category=="Technology"], MARGIN, "city", "Technology")


def test_missing_sales():
    df = pd.DataFrame({"city":["A","B","C"],"sales":[100,100,None],"profit":[10,20,900]})
    t, key, _, _ = analyze(df, MARGIN, "city")
    assert t[key].sum() == pytest.approx(0)
    assert len(t) == 2


def test_chat(cleaned):
    response = chat_driver(cleaned, "Why is profit margin lower in Technology?")
    assert response["result"].iloc[0]["Group"] == "Delhi"
    assert chat_driver(cleaned, "Show a pie chart") is None
    with pytest.raises(ValueError):
        chat_driver(cleaned, "What factors are associated with declining sales?")


def test_driver_screen(cleaned, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    app = AppTest.from_string("""
import streamlit as st
from agents.driver_agent import render_drivers
render_drivers(st.session_state.rows)
""", default_timeout=20)
    app.session_state["rows"] = cleaned
    app.run()
    assert not app.exception
    app.selectbox[1].select("Technology").run()
    assert not app.exception
    assert len(app.dataframe[0].value) == 3


def test_plain_explanation():
    from agents.driver_agent import explanation_text
    text = explanation_text("Sales ₹45k, profit INR 4,750. Gap −2.59 pp.\n**Follow-up check:** Verify.")
    assert text == "Sales 45k, profit 4,750. Gap −2.59 pp.\nFollow-up check: Verify."


def test_unverified_unit():
    from agents.driver_agent import explanation_text
    with pytest.raises(ValueError):
        explanation_text("Sales were 45,000 rupees.")
