import pandas as pd
from tools.chat_brief import describe, quality, report


def test_ranked():
    chat = dict(question="Rank cities", sql="SELECT ...",
                result=pd.DataFrame(dict(city=["Delhi", "Chennai"], total_sales=[73000,127000])))
    summary, _, _, axes = describe(chat)
    assert "Chennai" in summary and "127,000" in summary
    assert axes == ("city", "total_sales")
    assert describe(dict(chat, truncated=True))[3] is None
    assert describe(dict(chat, chart_type="bar"))[3] is None
    assert report([chat]*8, "Sample").startswith(b"%PDF")


def test_quality(raw, cleaned):
    assert "7 originally" in quality(raw, cleaned, "Cleaned")
    assert "0 missing" in quality(raw, cleaned, "Cleaned")


def test_no_spurious_comparison():
    result = pd.DataFrame(dict(city=["X","X"], profit=[3,3]))
    assert describe(dict(result=result, sql="SELECT ..."))[3] is None
    result.city = ["X","Y"]
    assert "tie" in describe(dict(result=result))[0]
    assert "Partial" in describe(dict(result=result, truncated=True))[0]
