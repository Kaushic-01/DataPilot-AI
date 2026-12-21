from pathlib import Path
import tomllib

import pytest

from agents.llm_provider import GroqClientAdapter


def test_streamlit_production_settings():
    path = Path(__file__).resolve().parents[1] / ".streamlit" / "config.toml"
    config = tomllib.loads(path.read_text(encoding="utf-8"))
    assert config["client"]["showErrorDetails"] == "none"
    assert config["server"]["enableCORS"] is True
    assert config["server"]["enableXsrfProtection"] is True
    assert config["browser"]["gatherUsageStats"] is False


def test_missing_groq_key_fails_before_network(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    client = GroqClientAdapter()
    with pytest.raises(ValueError, match="GROQ_API_KEY is missing"):
        client.get_client()
