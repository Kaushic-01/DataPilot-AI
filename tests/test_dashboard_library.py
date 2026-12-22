import pandas as pd
import pytest
from tools.dashboard_library import TEMPLATES, decode, encode, manage, template


def data():
    return pd.DataFrame(dict(sales=[10, 20], profit=[1, 3], category=["A", "B"],
                             city=["Private city", "Y"], customer_id=[1, 2]))


@pytest.mark.parametrize("name", TEMPLATES)
def test_roundtrip(name):
    raw = encode(template(name, data()))
    assert b"Private city" not in raw
    restored = decode(raw, data().rename(columns={"city": "City"}))
    assert "City" in [c[2] for c in restored["charts"]]


def test_incompatible():
    cfg = template("Profitability", data())
    for frame in [data().drop(columns="city"), data().assign(profit="abc")]:
        with pytest.raises(ValueError):
            decode(encode(cfg), frame)
    for raw in [b"bad", b" "*65537, encode(dict(cfg, width=True)), encode(dict(cfg, charts=[])),
                encode(dict(cfg, cards=[["sales", "invalid", ""]]))]:
        with pytest.raises(ValueError):
            decode(raw, data())


def test_manage():
    store = {}
    manage(store, "Save", "", "One", b"layout")
    manage(store, "Duplicate", "One", "Copy")
    with pytest.raises(ValueError):
        manage(store, "Rename", "Copy", "One")
    manage(store, "Rename", "Copy", "New")
    manage(store, "Delete", "One")
    assert store == {"New": b"layout"}


def test_session_reload():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_string("""
import pandas as pd
import streamlit as st
from tools.dashboard_builder import render_builder
df = pd.DataFrame(dict(sales=[10,20],profit=[1,3],category=['A','B'],city=['X','Y']))
render_builder(df.head(1) if st.checkbox('Subset') else df, False)
""", default_timeout=15).run()

    def control(items, label):
        return next(x for x in items if x.label == label)

    def click(label):
        control(app.button, label).click().run()
        assert not app.exception

    control(app.selectbox, "Starter template").select("Profitability").run()
    click("Apply template")
    assert app.metric[2].value == "13.33%"
    control(app.text_input, "Dashboard title").set_value("Retail").run()
    control(app.text_input, "Card 1 label").set_value("Volume").run()
    control(app.text_input, "Save current layout as").set_value("Review").run()
    click("Save dashboard")
    click("Restore suggested dashboard")
    control(app.checkbox, "Subset").check().run()
    click("Load saved dashboard")
    assert control(app.text_input, "Dashboard title").value == "Retail"
    assert app.metric[0].label == "Volume"
    assert app.metric[2].value == "10.00%"
    app.file_uploader[0].upload("bad.json", b"{}", "application/json").run()
    click("Load imported layout")
    assert app.warning and app.metric[0].label == "Volume"
    raw = encode(template("Sales overview", data()))
    app.file_uploader[0].clear().run()
    app.file_uploader[0].upload("sales.json", raw, "application/json").run()
    click("Load imported layout")
    assert control(app.text_input, "Dashboard title").value == "Sales overview"
    assert app.metric[2].value == "10.00"
