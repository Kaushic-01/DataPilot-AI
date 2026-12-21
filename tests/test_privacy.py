from pathlib import Path
from unittest.mock import Mock

from streamlit.testing.v1 import AppTest


def start():
    return AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                             default_timeout=30).run()


def test_connection_failure_keeps_provider_details_private(monkeypatch):
    check = Mock(side_effect=RuntimeError("private-provider-detail"))
    monkeypatch.setattr("agents.analyst_agent.get_available_models", check)
    app = start()
    app.sidebar.selectbox[0].set_value("Reports & settings").run()
    app.sidebar.radio[0].set_value("Settings").run()
    next(b for b in app.button if b.label == "Check AI Connection").click().run()
    check.assert_called_once()
    assert not app.exception
    assert [e.value for e in app.error] == [
        "Connection failed. Check the AI provider settings and credentials."
    ]


def test_reader_failure_keeps_file_details_private(monkeypatch):
    reader = Mock(side_effect=ValueError("private-row-value"))
    monkeypatch.setattr("tools.data_loader.load_data", reader)
    app = start()
    app.file_uploader[0].upload("demo.csv", b"sales\n1\n", "text/csv").run()
    reader.assert_called_once()
    assert not app.exception
    assert [e.value for e in app.error] == [
        "Could not display Dashboard. Check the file format and selected columns."
    ]


def test_cloud_notice(monkeypatch):
    monkeypatch.setattr("agents.llm_provider.LLM_PROVIDER", "groq")
    app = start()
    assert any("Groq (cloud)" in c.value for c in app.sidebar.caption)
