import pandas as pd
import pytest
from tools.dashboard_prompt import EXAMPLE, margin, parse


def sample():
    return pd.DataFrame(dict(sales=[100, 300], profit=[20, 30], category=["a", "b"],
                             city=["x", "y"], segment=["A", "B"], customer_id=[1, 2]))


def test_dashboard_prompt():
    cards, charts, width = parse(sample(), EXAMPLE)
    assert cards == [("sales", "Sum"), ("profit", "Sum"), ("profit", "Margin")]
    assert [x[3] for x in charts] == ["Columns", "Horizontal bars", "Doughnut"]
    assert width == 2


def test_dashboard_aliases():
    cards, charts, width = parse(sample(), "Create a dashboard showing unique customers, category-wise revenue and 3 charts per row")
    assert cards == [("customer_id", "Distinct")]
    assert charts[0][:3] == ("sales", "Sum", "category")
    assert width == 3


def test_weighted_margin():
    assert margin(sample()) == 12.5
    assert margin(sample().assign(sales=0)) is None
    assert margin(sample().assign(profit=[20, None])) == 20


@pytest.mark.parametrize("text", ["", "total customer_id", "sales by country", "sales for 2024", "drop table sales"])
def test_bad_dashboard_prompt(text):
    with pytest.raises(ValueError):
        parse(sample(), text)


def test_prompt_controls():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_string("""
import pandas as pd
from tools.dashboard_builder import render_builder
render_builder(pd.DataFrame(dict(sales=[100, 300], profit=[20, 30], city=['A','B'])), False)
""", default_timeout=15).run()
    app.text_area[0].set_value("profit margin, profit by city, 1 chart per row")
    next(x for x in app.button if x.label == "Generate dashboard").click().run()
    assert not app.exception and app.metric[0].value == "12.50%"
    assert next(x for x in app.selectbox if x.label == "Charts per row").value == 1
    assert len(app.get("plotly_chart")) == 1


def test_switch_dashboard_requests():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_string("""
import pandas as pd
from tools.dashboard_builder import render_builder
render_builder(pd.DataFrame(dict(sales=[100, 300], profit=[20, 30],
    customer_id=[1, 2], city=['A','B'], category=['X','Y'], segment=['C','D'])), False)
""", default_timeout=15).run()

    def generate(text):
        app.text_area[0].set_value(text).run()
        app.button[0].click().run()
        assert not app.exception
        return [x.value for x in app.selectbox if x.label == "Group by"]

    assert generate(EXAMPLE) == ["category", "city", "segment"]
    query = ("Unique customers, average sales, total profit, sales by segment, "
             "profit by city, doughnut of sales by category")
    assert generate(query) == ["segment", "city", "category"]
    assert [x.value for x in app.metric] == ["2", "200.00", "50.00"]
    assert len(app.get("plotly_chart")) == 3
    assert generate("Total revenue, average sales, maximum sales, category-wise revenue, "
                    "horizontal bars for sales by city, 2 charts per row") == ["category", "city"]
    assert len(app.get("plotly_chart")) == 2
    assert generate(query) == ["segment", "city", "category"]
    assert len(app.get("plotly_chart")) == 3
