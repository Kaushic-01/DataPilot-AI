import pandas as pd
import pytest
from tools.advanced_charts import advanced, KINDS
from tools.dashboard_builder import export
from tools.dashboard_library import template, encode, decode
from tools.dashboard_prompt import parse

COLOURS = ["#6236BB", "#205CC3", "#087C79", "#C34D36"]


def sample():
    return pd.DataFrame(dict(sales=[10, 15, 30], profit=[2, -1, 4],
                             category=["A", "B", "A"], city=["X", "Y", "X"],
                             order_date=["2025-02-01", "2025-01-01", "2025-02-01"]))


@pytest.mark.parametrize("kind", KINDS[3:])
def test_chart(kind):
    group = {"Scatter": "profit", "Line": "order_date", "Area": "order_date"}.get(kind, "city")
    title, fig = advanced(sample(), "sales", "Sum", group, kind, COLOURS, "category")
    trace = fig.data[0]
    if kind in ("Line", "Area"):
        assert list(trace.y) == [15, 40]
    if kind == "Heatmap":
        assert trace.z[0][0] == 40
    if kind == "Box plot":
        assert trace.median[0] == 20
    if kind == "Scatter":
        assert list(trace.y) == [2, -1, 4]
    assert 'Plotly.newPlot("p0"' in export("Test", "3 rows", [], [(title, fig)], 1, COLOURS[0])


def test_advanced_config():
    df = sample()
    layout = template("Retail comparisons", df)
    assert decode(encode(layout), df)["charts"][1][-1] == "category"
    assert len(parse(df, "line of sales by order date, area of profit by order date, "
                     "funnel of sales by city, waterfall of profit by category")[1]) == 4
    with pytest.raises(ValueError):
        decode(encode(layout), df.drop(columns="category"))
    with pytest.raises(ValueError):
        advanced(df, "profit", "Sum", "category", "Treemap", COLOURS)


def test_template_ui():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_string("""
import pandas as pd
from tools.dashboard_builder import render_builder
render_builder(pd.DataFrame(dict(sales=[2,4],profit=[1,2],category=['a','b'],city=['x','y'])),False)
""", default_timeout=15).run()
    next(x for x in app.selectbox if x.label == "Starter template").select("Retail comparisons").run()
    next(x for x in app.button if x.label == "Apply template").click().run()
    assert not app.exception
    assert len(app.get("plotly_chart")) == 4
