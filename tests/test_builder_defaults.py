import pandas as pd
from tools.dashboard_builder import recommendations


def test_sales_schema():
    df = pd.DataFrame({"Customer ID": [101], "City": ["Delhi"], "Sales": [10],
                       "Profit": [2], "Category": ["Furniture"], "Segment": ["Corporate"]})
    cards, charts = recommendations(df)
    assert cards[:3] == [("Sales", "Sum"), ("Profit", "Sum"), ("Customer ID", "Distinct")]
    assert charts[:4] == [("Sales", "Sum", "Category"), ("Profit", "Sum", "City"),
                          ("Sales", "Sum", "Segment"), ("Profit", "Sum", "Category")]
    assert len(set(charts)) == len(charts) == 6


def test_identifiers():
    df = pd.DataFrame(dict(order_id=[1], CustomerID=[2], product_code=[3],
                           quantity=[5], Revenue=[20], City=["A"]))
    cards, charts = recommendations(df)
    assert cards[:2] == [("Revenue", "Sum"), ("quantity", "Sum")]
    for field, op in cards + [c[:2] for c in charts]:
        assert op in ("Distinct", "Rows") or field in ("Revenue", "quantity")


def test_sparse_defaults():
    for col in ("customer_id", "city", "sales"):
        cards, charts = recommendations(pd.DataFrame({col: [1]}))
        assert cards and charts and len(set(charts)) == len(charts)
        assert charts[0][1] == "Rows"
