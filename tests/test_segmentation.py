from io import BytesIO

import openpyxl
import pandas as pd
import pytest

from agents.segmentation import segment, workbook


def sample():
    return pd.DataFrame({"id": ["=1+1", "=1+1", "b", "c", "d", "e", "f"],
                         "date": pd.date_range("2025-01-01", periods=7),
                         "sales": [11.0, -1, 12, 14, 101, 102, 103], "order": ["o"]*7})


def run(df, order=None):
    return segment(df, "id", "date", "sales", order)


def test_rfm():
    df = sample()
    r = run(df, "order")["Customers"].iloc[0]
    assert (r.Recency, r.Frequency, r.Monetary) == (5, 1, 10)
    assert run(df)["Customers"].iloc[0].Frequency == 2
    pd.testing.assert_frame_equal(df, sample())


@pytest.mark.parametrize("col,bad", [("id", " "), ("sales", float("inf")), ("date", pd.NaT)])
def test_exclusions(col, bad):
    df = sample()
    df.loc[0, col] = bad
    assert run(df)["Settings"].iloc[0].Excluded == 1


def test_selection():
    t = run(sample())
    assert len(t["Profiles"]) == t["Comparison"].set_index("Clusters").Silhouette.idxmax()
    assert t["Profiles"].Customers.sum() == 6
    pd.testing.assert_frame_equal(t["Customers"], run(sample().iloc[::-1])["Customers"])


def test_small():
    with pytest.raises(ValueError):
        run(sample().head(4))


def test_identical():
    with pytest.raises(ValueError):
        run(sample().iloc[1:].assign(date="2025-01-01", sales=10))


def test_export():
    book = openpyxl.load_workbook(BytesIO(workbook(run(sample()))))
    assert book["Customers"]["A2"].data_type == "s"
    assert book["Customers"].max_row == 7


def test_experiment_cards():
    from agents.segmentation import choose_experiments
    p = pd.DataFrame({"Segment": [1, 2]})
    cards = choose_experiments(p, "Rows", lambda _: '```json\n{"1":"return","2":"bundle"}\n```')
    assert "30 days" in cards["1"][1]
    assert "net sales" in cards["2"][1]


@pytest.mark.parametrize("reply", ['{}', '{"1":"**Mean_days**"}', 'plain text'])
def test_invalid_experiment(reply):
    from agents.segmentation import choose_experiments
    with pytest.raises(ValueError):
        choose_experiments(pd.DataFrame({"Segment": [1]}), "Rows", lambda _: reply)
