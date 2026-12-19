from io import BytesIO
from unittest.mock import Mock

import pandas as pd
import pytest

from tools import session_data
from tools.session_data import read_upload


def test_repeat_read_is_isolated():
    state = {}
    reader = Mock(side_effect=pd.read_csv)
    args = (state, ("a.csv", "one"), BytesIO(b"x\n1\n"), reader)
    first = read_upload(*args)
    first.loc[0, "x"] = 9
    assert first.loc[0, "x"] == 9
    second = read_upload(*args)
    assert second.loc[0, "x"] == 1
    second.loc[0, "x"] = 8
    assert second.loc[0, "x"] == 8
    assert first.loc[0, "x"] == 9
    assert read_upload(*args).iloc[0, 0] == 1
    reader.assert_called_once()


def test_session_and_content_changes():
    reader = Mock(side_effect=pd.read_csv)
    state = {}
    for session, digest, value in [(state, "a", 1), ({}, "a", 1), (state, "b", 2)]:
        frame = read_upload(session, ("x.csv", digest), BytesIO(f"x\n{value}\n".encode()), reader)
        assert frame.iloc[0, 0] == value
    assert reader.call_count == 3
    assert state["dp_parsed"][0] == ("x.csv", "b")


def test_cache_limit(monkeypatch):
    monkeypatch.setattr(session_data, "MAX_FRAME_BYTES", 1)
    state = {}
    assert len(read_upload(state, "a", BytesIO(b"x\n1\n"), pd.read_csv)) == 1
    assert not state


def test_failed_replacement_discards_old_data():
    state = {}
    read_upload(state, "a", BytesIO(b"x\n1\n"), pd.read_csv)
    with pytest.raises(pd.errors.EmptyDataError):
        read_upload(state, "b", BytesIO(), pd.read_csv)
    assert not state
