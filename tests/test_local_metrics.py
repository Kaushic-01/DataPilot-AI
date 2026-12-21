import pandas as pd
import pytest

from tools.chat_questions import questions
from tools.local_metrics import answer_metric


def test_five_questions_offline(monkeypatch, cleaned):
    from agents import master_agent
    monkeypatch.setattr(master_agent, "run_sql_agent", lambda *_: pytest.fail("SQL called"))
    monkeypatch.setattr(master_agent, "get_history", lambda: [])
    batch = questions("""1. What is the total sales?
2. Which product category generates the highest revenue?
3. Identify missing values in the dataset.
4. Show a bar chart of sales by category.
5. Which city generates the highest profit?""")
    results = [master_agent.run_master_agent(cleaned, q) for q in batch]
    total, category, missing, chart, city = [r["result"] for r in results]
    assert total.iloc[0, 0] == cleaned.sales.sum()
    assert category.iloc[0].tolist() == ["Technology", cleaned.loc[
        cleaned.category == "Technology", "sales"].sum()]
    assert missing["Missing Values"].sum() == 0
    assert results[3]["chart_type"] == "bar" and len(chart) == 3
    assert city.iloc[0].tolist() == ["Chennai", cleaned.loc[
        cleaned.city == "Chennai", "profit"].sum()]


def test_exact_revenue_and_ties():
    df = pd.DataFrame({"City": ["A", "B", "B", "C"], "Sales": [1, 2, 3, 4],
                       "Revenue": [-5, -2, -3, None]})
    result = answer_metric(df, "Which city has the highest revenue?")
    assert result.values.tolist() == [["A", -5], ["B", -5]]


def test_sql_fallback(raw):
    for question in ("Total sales in Chennai?", "Which city has the highest margin?",
                     "Total quantity?", "Total sales and profit?"):
        assert answer_metric(raw, question) is None
    assert answer_metric(raw.assign(sales=1), "Total sales?") is None
    assert answer_metric(raw, "Total sales?").iloc[0, 0] == 320000
