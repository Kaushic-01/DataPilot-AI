import numpy as np
import pandas as pd
import pytest

from agents.predictive import CLASS, REG, suggest_task, train, predict


def test_suggestions():
    assert suggest_task(pd.Series(["yes", None, "no"]))[0] == CLASS
    assert suggest_task(pd.Series([0, 1]))[0] == CLASS
    assert suggest_task(pd.Series(range(15)))[0] == REG
    with pytest.raises(ValueError):
        suggest_task(pd.Series(["", None, "only"]))
    with pytest.raises(ValueError):
        suggest_task(pd.Series(list("abcdefghijkl")))


@pytest.mark.parametrize("task,size", [(CLASS, 10), (REG, 8)])
def test_training_only_search(task, size):
    x = np.arange(100)
    df = pd.DataFrame({"x": x, "y": x % 2 if task == CLASS else x * 2})
    fit = train(df, "y", ["x"], task, tune=True)
    board = fit["board"]
    assert len(board) == size and (board.Setting == "Standard").sum() == 4
    changed = df.copy()
    idx = fit["test"]["Upload row"] - 1
    changed.loc[idx, "y"] = 1 - changed.loc[idx, "y"] if task == CLASS else -999
    other = train(changed, "y", ["x"], task, tune=True)
    if task == REG:
        pd.testing.assert_frame_equal(board, other["board"])
    assert len(predict(fit, df.head())[0]) == 5
    assert len(fit["test"]) == 20
