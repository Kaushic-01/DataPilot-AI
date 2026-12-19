from io import BytesIO

import numpy as np
import pandas as pd
import pytest

from agents.predictive import CLASS, REG, train
from agents.scenarios import compare, evidence, report


@pytest.fixture(scope="module")
def fit():
    i = np.arange(100)
    df = pd.DataFrame(dict(x=i, plan=np.where(i%2, "A", "B"), y=np.where(i>50,"Yes","No")))
    return train(df, "y", ["x","plan"], CLASS)


def first(fit):
    return fit["test"]["Upload row"].iloc[0]


def test_original(fit):
    out, _, _ = compare(fit, first(fit), [{}], "Yes")
    assert out.Prediction.iloc[0] == fit["test"].Prediction.iloc[0]
    assert out["Change (pp)"].eq(0).all()


def test_cutoff(fit):
    original = fit["holdout"].copy()
    out, _, _ = compare(fit, first(fit), [{"x":5},{"x":90},{"plan":"B"}], "No", .7)
    assert out.Prediction.eq("No").equals(out["P(No)"].ge(.7))
    np.testing.assert_allclose(out["Change (pp)"], 100*(out["P(No)"]-out["P(No)"].iloc[0]))
    pd.testing.assert_frame_equal(original, fit["holdout"])


@pytest.mark.parametrize("edits", [[], [{}]*4, [{"plan":"C"}], [{"bad":2}], [{"x":np.inf}]])
def test_invalid(fit,edits):
    with pytest.raises(ValueError):
        compare(fit,first(fit),edits,"Yes")


def test_warning_and_payload(fit):
    out, _, notes = compare(fit,first(fit),[{"x":120}],"Yes")
    assert notes and "Yes" not in evidence(out) and "plan" not in evidence(out)


def test_regression():
    i = np.arange(100)
    f = train(pd.DataFrame(dict(x=i,y=2*i+1)), "y", ["x"], REG)
    out, inputs, _ = compare(f,first(f),[{"x":10},{"x":20}])
    assert out.Prediction.iloc[2]-out.Prediction.iloc[1] == pytest.approx(20)
    np.testing.assert_allclose(out.Change,out.Prediction-out.Prediction.iloc[0])
    book = pd.read_excel(BytesIO(report({"Comparison":out,"Inputs":inputs})),sheet_name=None)
    assert len(book["Comparison"])==3 and book["Inputs"]["Scenario 2"].iloc[0]==20
