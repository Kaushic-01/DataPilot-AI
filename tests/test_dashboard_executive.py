import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from tools.dashboard_executive import brief, chart_note, report_pdf
from tools.dashboard_builder import figure
from tools.advanced_charts import KINDS, advanced


@pytest.mark.parametrize("kind", KINDS)
def test_chart_facts(kind):
    df = pd.DataFrame(dict(sales=[10, 20, 30], profit=[1, 2, 3], city=["A","B","C"], region=["X","X","Y"]))
    colours = ["#205CC3"] * 4
    if kind in KINDS[:3]:
        fig = figure(df.set_index("city").sales, kind, colours)
    else:
        axis = "profit" if kind in ("Line","Area","Scatter") else "city"
        _, fig = advanced(df, "sales", "Sum", axis, kind, colours, "region")
    note = chart_note(fig)
    assert ("1.00" if kind == "Scatter" else "30.00") in note
    if kind in ("Line","Area"):
        assert "+20.00" in note


def test_loss_scope_and_pdf():
    df = pd.DataFrame(dict(sales=[10, 30, None], profit=[6, -2, 10]))
    result = brief(df, [], [], 1)
    assert "10.00 in profit" in str(result)
    assert "1 of 3" in str(result) and "above median" in str(result)
    assert "omitted" in str(result)
    assert report_pdf("<b> & test", "All", result, "#205CC3").startswith(b"%PDF")
    assert "non-positive" in str(brief(df.assign(sales=0), [], [], 0))


def test_ai_scope_and_failure(monkeypatch):
    from agents import analyst_agent
    prompts = []
    def reply(prompt):
        prompts.append(prompt)
        return "Check the numbers."
    monkeypatch.setattr(analyst_agent, "ask_llm", reply)
    app = AppTest.from_string("""
import streamlit as st
import pandas as pd
from tools.dashboard_executive import executive_panel
executive_panel(pd.DataFrame({"name":["private person"]}), "Title", st.text_input("Scope"),
                [("Rows","1")], [], "#205CC3", 0)
""").run()
    assert not app.exception and not prompts
    app.button[0].click().run()
    assert "private person" not in prompts[0]
    assert app.text[-1].value == "Check the numbers."
    app.text_input[0].set_value("New selection").run()
    assert "dp_executive_note" not in app.session_state
    monkeypatch.setattr(analyst_agent, "ask_llm", lambda prompt: 1/0)
    app.button[0].click().run()
    assert app.warning and not app.exception and app.get("download_button")


def test_pdf_punctuation():
    from tools.dashboard_executive import pdf_text
    assert pdf_text("city‑category · negative‐profit · loss‑making −4 204.52") == (
        "city-category · negative-profit · loss-making -4 204.52")
