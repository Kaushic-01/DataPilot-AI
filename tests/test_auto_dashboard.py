from io import BytesIO
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest
from tools.auto_dashboard import inspect, analyse, workbook


def test_sales(cleaned):
    measures, groups, dates = inspect(cleaned)
    assert measures[0] == "sales" and groups[0] == "category" and not dates
    assert "customer_id" not in measures
    cards, facts, _, tables = analyse(cleaned, "sales", "category", operation="Total")
    assert cards["Total · Sales"] == 316000
    assert tables["Groups"].Value.sum() == 316000
    assert any("Technology" in line for line in facts)


def test_temporal():
    df = pd.DataFrame({"Date": ["2025-01-01"]*4+["2025-03-01", None],
                       "Score": [1, 1, 1, 1, 88, float("inf")]})
    assert inspect(df) == (["Score"], [], ["Date"])
    cards, facts, _, tables = analyse(df, "Score", date="Date", operation="Median")
    assert cards["Valid observations"] == 5
    assert tables["Monthly"].Value.tolist() == [1, 88]
    assert tables["Review"].Value.tolist() == [88]
    assert any("+87" in line for line in facts)


def test_text_and_safe_export():
    df = pd.DataFrame({"Plan":["=1+1", "=1+1", "Plus"]})
    result = analyse(df, group="Plan")
    book = load_workbook(BytesIO(workbook(*result, "Original")))
    assert book["Groups"]["A2"].data_type == "s"
    assert len(book["Groups"]._charts) == 1
    assert "Coverage" in analyse(df)[3]


def test_app(monkeypatch):
    calls = []
    def respond(prompt):
        calls.append(prompt)
        return "**Test commentary** $54,550"
    monkeypatch.setattr("agents.analyst_agent.ask_llm", respond)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
    next(b for b in app.button if b.label == "Try Sample Dataset").click().run()
    app.toggle(key="dp_auto_dashboard").set_value(True).run()
    assert not app.error and not app.exception and not calls
    assert len(app.get("plotly_chart")) >= 2
    next(b for b in app.button if b.label == "Generate AI commentary").click().run()
    assert len(calls) == 1 and any(t.value == "Test commentary 54,550" for t in app.text)
    scope, note = app.session_state.dp_auto_note
    assert "Date None" not in scope
    result = analyse(pd.DataFrame({"Profit": [54550]}), "Profit", operation="Total")
    sheet = load_workbook(BytesIO(workbook(*result, "Original", note)))["Overview"]
    assert sheet.cell(sheet.max_row, 2).value == "Test commentary 54,550"
    app.toggle(key="dp_auto_dashboard").set_value(False).run()
    assert not app.error and not app.exception
