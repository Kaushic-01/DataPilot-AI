from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_colour_preserves_answer():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                            default_timeout=30).run()
    next(b for b in app.button if b.label == "Try Sample Dataset").click().run()
    app.sidebar.selectbox[0].set_value("SQL & AI").run()
    app.sidebar.radio[0].set_value("AI analyst").run()
    app.chat_input[0].set_value("What is the total sales?").run()
    result = app.session_state["chat_history"][0]["result"].copy()
    for name in app.selectbox(key="dp_colour").options:
        app.selectbox(key="dp_colour").set_value(name).run()
        assert not app.error and not app.exception
        assert len(app.session_state["chat_history"]) == 1
        assert app.session_state["chat_history"][0]["result"].equals(result)
