from io import BytesIO

import numpy as np
import pandas as pd
import pytest

from agents.predictive import train, CLASS, REG
from agents.evaluation import diagnostics, enrich, importance, probabilities, report, sensitivity


@pytest.fixture(scope="module")
def binary():
    i = np.arange(100)
    return train(pd.DataFrame(dict(x=i, group=i%3, y=np.where(i>45,"Yes","No"))),
                 "y", ["x","group"], CLASS)


def test_defaults(binary):
    t, metrics = enrich(binary,"Yes",None)
    assert t.Prediction.equals(binary["test"].Prediction)
    np.testing.assert_allclose(t["P(Yes)"]+t["P(No)"],1)
    assert metrics == binary["metrics"]


@pytest.mark.parametrize("focus", ["Yes","No"])
def test_cutoff(binary,focus):
    t, scores = enrich(binary,focus,0.)
    assert t.Prediction.eq(focus).all()
    assert scores["Accuracy"] == t.Actual.eq(focus).mean()
    assert binary["test"].Prediction.nunique() == 2


def test_curves(binary):
    a,b = [diagnostics(enrich(binary,"Yes",v)[0],["No","Yes"],"Yes") for v in [None,0.]]
    pd.testing.assert_frame_equal(a["Ranking"],b["Ranking"])
    assert a["ROC"].iloc[-1].eq(1).all()
    assert a["Class report"].Support.sum() == 20
    assert a["Confusion"].iloc[:,1:].values.sum() == 20


def test_importance(binary):
    a = importance(binary)
    pd.testing.assert_frame_equal(a, importance(binary))
    assert set(a.Feature) == {"x","group"}


def test_local(binary):
    s = sensitivity(binary,0,"Yes")
    assert s.Difference.abs().le(1).all()
    assert binary["holdout"].notna().all().all()


def test_regression():
    i = np.arange(100)
    fit = train(pd.DataFrame(dict(x=i,y=i*2+i%5)), "y", ["x"], REG)
    t,m = enrich(fit,None,None)
    np.testing.assert_allclose(t.Actual-t.Prediction,t.Residual)
    assert t["Absolute error"].mean() == pytest.approx(m["MAE"])
    top = diagnostics(t, [], None)["Largest errors"]
    assert len(top)==10 and top["Absolute error"].is_monotonic_decreasing
    assert importance(fit)["Performance loss"].iloc[0]>0
    assert len(sensitivity(fit,1,None))==1


def test_multiclass():
    i = np.arange(120)
    fit = train(pd.DataFrame(dict(x=i,y=i//40)), "y", ["x"], CLASS)
    t,_ = enrich(fit,"2",None)
    assert len(diagnostics(t,["0","1","2"],"2")["Class report"])==3
    with pytest.raises(ValueError):
        enrich(fit,"2",.4)


def test_export(binary):
    t,_ = enrich(binary,"Yes",.65)
    result = pd.read_excel(BytesIO(report({"Test predictions": t})))
    pd.testing.assert_frame_equal(result,t,check_dtype=False)
