"""Exercise the real login gate without a signed-in fixture or network calls."""
from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_guest_demo_stays_separate_from_workspace():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                            default_timeout=30).run()
    assert not app.exception
    assert not app.file_uploader
    assert not any(b.label == "Try Sample Dataset" for b in app.button)
    app.button(key="dp_demo_start").click().run()
    assert not app.exception
    assert not app.file_uploader
    assert not any(b.label == "Try Sample Dataset" for b in app.button)
    assert [t.label for t in app.tabs] == [
        "Profit planner", "Customer segments", "Sales forecast"
    ]
    next(b for b in app.button if b.label == "Exit demo").click().run()
    assert not app.exception
    assert app.button(key="dp_demo_start").label
    assert not app.file_uploader
