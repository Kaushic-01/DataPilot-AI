from io import BytesIO
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest
from tools.relationships import audit, join, export, read_table, suggestions


@pytest.mark.parametrize("how,expected", [("left",6), ("inner",4), ("right",6), ("outer",8)])
def test_nulls_and_multiplication(how, expected):
    l = pd.DataFrame({"id":["a","a","b",None], "val":[1,2,3,4]})
    r = pd.DataFrame({"id":["a"," a ","c"," "], "val":[1,2,3,4]})
    summary = audit(l,r,"id","id",how)
    assert summary["relation"] == "many-to-many"
    assert summary["rows"] == expected and summary["left_only"] == summary["right_only"] == 2
    result = join(l,r,"id","id",how)
    assert len(result) == expected and list(result) == ["id","val","val_right"]
    if how == "outer":
        assert "c" in result.id.values and result.id.isna().sum() == 2


def test_limit_before_merge():
    big = pd.DataFrame({"k":["same"]*500})
    with pytest.raises(OverflowError):
        join(big,big,"k","k","inner")


def test_csv_and_xlsx():
    csv = BytesIO(b"Customer ID,Sales\n001,20\n002,30\n")
    csv.name = "Orders.csv"
    left = read_table(csv)
    right = pd.DataFrame({"customer_id":["001"],"segment":["=1+1"]})
    file = BytesIO(export(right))
    file.name = "Lookup.xlsx"
    assert load_workbook(file).active["B2"].data_type == "s"
    right = read_table(file)
    assert suggestions(left,right) == [("Customer ID","customer_id")]
    result = join(left,right,"Customer ID","customer_id","left")
    assert result.Sales.sum() == 50 and result.segment.iloc[0] == "=1+1"
    assert result["Customer ID"].iloc[0] == "001"


def test_workspace_join():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=30).run()
    app.checkbox(key="dp_join_mode").check().run()
    uploader = app.file_uploader[0]
    uploader.upload("Orders.csv", b"customer_id,product_id,sales\n1,A,10\n2,B,50\n1,B,40", "text/csv")
    uploader.upload("Customers.csv", b"customer_id,segment\n1,Consumer\n2,Corporate", "text/csv")
    uploader.upload("Products.csv", b"product_id,category\nA,Desk\nB,PC", "text/csv").run()
    assert not app.warning and not app.exception
    next(b for b in app.button if b.label=="Use merged dataset").click().run()
    assert not app.error and not app.exception
    df = app.session_state["dp_join_result"][1]
    assert df.groupby("segment").sales.sum().to_dict() == {"Consumer":50,"Corporate":50}
    assert df.category.tolist() == ["Desk","PC","PC"]
    app.sidebar.radio[0].set_value("Data explorer").run()
    assert not app.error and not app.exception and app.session_state["source_id"][0]=="Merged.xlsx"
    app.checkbox(key="dp_join_mode").uncheck().run()
    assert "dp_join_result" not in app.session_state and "source_id" not in app.session_state
