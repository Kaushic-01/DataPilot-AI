from pathlib import Path

import plotly.graph_objects as go
from streamlit.testing.v1 import AppTest

from tools.ui_helpers import chart_ink, style_chart


def test_chart_labels():
    assert chart_ink("#FFFFFF") == "#000000"
    assert chart_ink("#6236BB") == "#FFFFFF"
    fig = style_chart(go.Figure([go.Bar(x=[1], y=["A"], orientation="h"),
                                 go.Pie(labels=["A", "B"], values=[1, 2])]))
    assert fig.data[0].insidetextfont.color == "#FFFFFF"
    assert fig.data[1].insidetextfont.color[0] == "#FFFFFF"


def test_quick_switch_and_filters():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                            default_timeout=30).run()
    next(b for b in app.button if b.label == "Try Sample Dataset").click().run()
    widget = app.multiselect(key="dp_filter_0")
    widget.select(widget.options[0]).run()
    assert app.session_state["dp_selection"]
    next(b for b in app.button if b.label == "Reset filters").click().run()
    assert not app.session_state["dp_selection"]
    app.toggle(key="dp_quick").set_value(True).run()
    assert len(app.selectbox(key="dp_jump").options) == 16
    app.selectbox(key="dp_jump").set_value("Time series").run()
    app.run()
    assert app.title[0].value == "Time series"
    app.toggle(key="dp_quick").set_value(False).run()
    assert app.sidebar.radio[0].value == "Time series"
    assert not app.exception and not app.error
