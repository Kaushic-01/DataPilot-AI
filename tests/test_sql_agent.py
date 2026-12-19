from unittest.mock import Mock

import pandas as pd
import pytest

from agents import sql_agent as agent


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(agent, "client", None)


@pytest.mark.parametrize("query", [None, "", "  ", "DELETE FROM dataset", "UPDATE dataset SET sales=0"])
def test_invalid_query(query):
    with pytest.raises(ValueError):
        agent.validate_sql(query)


def test_query_execution(cleaned, monkeypatch):
    query = "SELECT SUM(sales) AS total FROM dataset WHERE category = 'Technology'"
    monkeypatch.setattr(agent, "generate_sql", Mock(return_value={"sql": query}))
    answer = agent.run_sql_agent(cleaned, "Find Technology sales")
    assert answer["result"].iloc[0]["total"] == 145000
    assert not answer["truncated"]
    assert not answer["warnings"]


def test_one_correction(cleaned, monkeypatch):
    monkeypatch.setattr(agent, "generate_sql", Mock(return_value={"sql": "SELECT total_sales FROM dataset"}))
    fix = Mock(return_value={"sql": "SELECT SUM(sales) FROM dataset"})
    monkeypatch.setattr(agent, "correct_sql", fix)
    answer = agent.run_sql_agent(cleaned, "Find total sales")
    fix.assert_called_once()
    assert answer["result"].iloc[0, 0] == 316000


def test_no_query(cleaned, monkeypatch):
    monkeypatch.setattr(agent, "generate_sql", Mock(return_value={"sql": None}))
    with pytest.raises(agent.InsufficientDataError):
        agent.run_sql_agent(cleaned, "What was last year's market share?")


@pytest.mark.parametrize("values, warn", [([0.3, 0.7], True), ([30, 70], False), ([30, 40], True)])
def test_contributions(values, warn):
    result = pd.DataFrame({"sales_contribution": values})
    assert bool(agent.validate_percentage_results(result)) == warn
