from pathlib import Path

from streamlit.testing.v1 import AppTest


def demo():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                            default_timeout=30).run()
    next(b for b in app.button if b.label == "Try Sample Dataset").click().run()
    assert not app.exception and "source_id" in app.session_state
    return app


def test_sample_navigation():
    app = demo()
    visited = []
    for section in app.sidebar.selectbox[0].options:
        app.sidebar.selectbox[0].set_value(section).run()
        for page in app.sidebar.radio[0].options:
            app.sidebar.radio[0].set_value(page).run()
            assert not app.exception and not app.error, page
            assert page in [title.value for title in app.title]
            visited.append(page)
    assert len(set(visited)) == len(visited) == 15


def test_exit_demo_from_settings():
    app = demo()
    app.sidebar.selectbox[0].set_value("Reports & settings").run()
    app.sidebar.radio[0].set_value("Settings").run()
    keys = ("dp_fit", "forecast_run", "dp_summary", "dp_new_test", "dp_scenario_open")
    for key in keys:
        app.session_state[key] = "old"
    app.session_state["exports"] = {"old": b"data"}
    next(b for b in app.sidebar.button if b.label == "Exit Demo Mode").click().run()
    assert not app.exception
    assert not [k for k in (*keys, "dp_parsed", "source_id", "recipe") if k in app.session_state]
    assert not app.session_state["exports"]


def test_replace_and_remove_upload():
    app = demo()
    data = b"quantity,sales\n1,10\n2,20\n"
    app.sidebar.radio[0].set_value("Data profiling").run()
    app.file_uploader[0].upload("sales.csv", data, "text/csv").run()
    assert app.session_state["source_id"][0] == "sales.csv"
    app.session_state["forecast_run"] = "old"
    app.run()
    assert app.session_state["forecast_run"] == "old"
    app.file_uploader[0].clear().upload("sales.csv", data + b"3,30\n", "text/csv").run()
    assert not app.exception and "source_id" in app.session_state
    assert "forecast_run" not in app.session_state
    app.session_state["dp_fit"] = "old"
    app.file_uploader[0].clear().run()
    assert not app.exception and "source_id" not in app.session_state
    assert "dp_fit" not in app.session_state
    assert "dp_parsed" not in app.session_state
