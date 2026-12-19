from io import BytesIO

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from agents.anomaly_agent import detect, workbook, METHODS


@pytest.fixture
def sample():
    rng = np.random.default_rng(42)
    data = pd.DataFrame(rng.normal(size=(100, 2)), columns=["sales", "profit"])
    data.iloc[20] = [90, -80]
    return data


def test_forest_repeatable(sample):
    first, _, used = detect(sample, ["sales", "profit"])
    second, _, _ = detect(sample, ["sales", "profit"])
    pd.testing.assert_frame_equal(first, second)
    assert used == METHODS
    assert first.loc[20, "Priority"] == "High"
    assert first.loc[20, "Votes"] == 3


def test_demo_small(cleaned):
    out, _, used = detect(cleaned, ["sales", "profit"])
    assert used == METHODS[:2]
    assert out.Votes.sum() == 0


def test_missing_and_repeated_indices(sample):
    sample.index = [4]*100
    sample.iloc[0, 0] = np.inf
    sample.iloc[1, 1] = np.nan
    out, _, _ = detect(sample, ["sales", "profit"])
    assert len(out) == 98 and out.iloc[0]["Selection row"] == 3
    assert out.loc[20, "Selection row"] == 21


@pytest.mark.parametrize("values", [[1, 2, 3], [5]*50])
def test_insufficient(values):
    with pytest.raises(ValueError):
        detect(pd.DataFrame({"x": values}), ["x"])


def test_small_forest(cleaned):
    with pytest.raises(ValueError, match="30"):
        detect(cleaned, ["sales"], ["Isolation Forest"])


def test_zero_iqr():
    out, _, _ = detect(pd.DataFrame({"x": [1]*10+[9]}), ["x"], ["IQR"])
    assert out.Votes.sum() == 1
    assert out.iloc[-1].Priority == "Low"


def test_export(sample):
    sample["label"] = "=1+2"
    out, limits, _ = detect(sample, ["sales", "profit"])
    flags = out[out.Votes > 0].sort_values("Votes", ascending=False)
    book = load_workbook(BytesIO(workbook(sample, flags, limits, {})))
    assert book["Flagged records"].max_row == 1 + len(flags)
    assert book["Flagged records"]["C2"].data_type == "s"
    assert book["Flagged records"]["A2"].value == pytest.approx(sample.iloc[flags.index[0]].sales)


def test_ui(sample, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    app = AppTest.from_string("""
import streamlit as st
from agents.anomaly_agent import render_anomalies
render_anomalies(st.session_state.data, False)
""", default_timeout=30)
    app.session_state["data"] = sample
    app.run()
    assert not app.exception
    assert app.metric[0].value == "100"
    assert len(app.get("download_button")) == 1
    from agents import analyst_agent
    prompts = []
    def explain(prompt):
        prompts.append(prompt)
        return "source"
    monkeypatch.setattr(analyst_agent, "ask_llm", explain)
    app.button[0].click().run()
    assert not app.exception
    assert "original source records" in app.text[-1].value
    assert '"method_counts"' in prompts[0] and 'sales' not in prompts[0]


def test_distinct_flags():
    from agents.anomaly_agent import detection_summary, explain_counts
    out = pd.DataFrame({"Votes": [3, 3, 2] + [1]*8 + [0]*109,
                        "Isolation Forest": [True]*11 + [False]*109,
                        "IQR": [True]*3 + [False]*117,
                        "Z-score": [True]*2 + [False]*118})
    stats = detection_summary(out, 0, METHODS, False)
    assert stats["unique_flagged_rows"] == 11
    assert (stats["one_method"], stats["two_methods"], stats["three_methods"]) == (8, 1, 2)
    assert "11 distinct rows" in explain_counts(stats)
    assert "Cleaning was disabled" in explain_counts(stats)


def test_invalid_ai_response():
    from agents.anomaly_agent import review_suggestion
    stats = dict(one_method=2, two_methods=0, three_methods=0, cleaned=False)
    assert review_suggestion(stats, lambda _: "**Unknown** duplicate count") is None
    assert review_suggestion(stats, lambda _: "agreement") is None
