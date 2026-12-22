import pandas as pd
import pytest
from tools.dashboard_builder import calculate, breakdown, figure, export


def test_builder_measures():
    s = pd.Series([1, 3, None])
    assert [calculate(s, op) for op in ["Sum", "Mean", "Rows", "Distinct"]] == [4, 2, 3, 2]
    assert calculate(s.tail(1), "Sum") is None


def test_builder_groups():
    df = pd.DataFrame(dict(city=["A", "A", None], sales=[1, 2, 6]))
    assert breakdown(df, "city", "sales", "Sum").to_dict() == {"A": 3, "(Missing)": 6}
    with pytest.raises(ValueError):
        figure(pd.Series([-1, 3]), "Doughnut", ["#123456"])


def test_builder_export():
    fig = figure(pd.Series([4], index=["A"]), "Columns", ["#123456"])
    html = export("<test>", "City = A", [("Orders", "4")], [("Sales", fig)], 2, "#123456")
    assert "&lt;test&gt;" in html and "City = A" in html and 'Plotly.newPlot("p0"' in html
