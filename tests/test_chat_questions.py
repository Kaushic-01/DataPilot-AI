from pathlib import Path
import pytest
from tools.chat_questions import questions


def test_multiline_context_and_decimals():
    for text in ("Compare sales\nby category", "1.5 times sales\n2.5 times profit"):
        assert questions(text) == [text]


def test_limit():
    with pytest.raises(ValueError, match="five"):
        questions("\n".join(f"{i}) Total sales?" for i in range(6)))


def test_numbered_chat(monkeypatch):
    from streamlit.testing.v1 import AppTest
    import pandas as pd
    calls = []

    def answer(df, question):
        calls.append(question)
        if question == "Fail":
            raise RuntimeError("private detail")
        return {"result": pd.DataFrame({"answer": [1]}), "agent": "Test"}

    monkeypatch.setattr("agents.master_agent.run_master_agent", answer)
    monkeypatch.setattr("agents.driver_agent.chat_driver", lambda *_: None)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                            default_timeout=30).run()
    next(b for b in app.button if b.label == "Try Sample Dataset").click().run()
    app.sidebar.selectbox[0].set_value("SQL & AI").run()
    app.sidebar.radio[0].set_value("AI analyst").run()
    pair = ["Which product category generates the highest revenue?",
            "Identify missing values in the dataset."]
    app.chat_input[0].set_value(f"2. {pair[0]}\n3. {pair[1]}").run()
    assert calls == pair
    assert [item["question"] for item in app.session_state["chat_history"]] == pair
    app.chat_input[0].set_value("1) Fail\n2) Total sales?").run()
    assert calls == pair + ["Fail", "Total sales?"]
    assert app.session_state["chat_history"][-1]["question"] == "Total sales?"
    assert any("Question 1 failed" in w.value for w in app.warning)
    assert not app.exception and not app.error
