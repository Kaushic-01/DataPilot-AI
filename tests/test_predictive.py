from io import BytesIO

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from agents.predictive import CLASS, REG, candidates, export, predict, train


@pytest.fixture
def data():
    n = np.arange(120)
    df = pd.DataFrame(dict(customer_id=n, x=n.astype(float), group=np.where(n%2, "A", "B"),
                           target=np.where(n>60, "yes", "no")))
    df.loc[0, "x"] = np.nan
    df.loc[3, "group"] = None
    return df


@pytest.fixture
def fitted(data):
    return train(data, "target", ["x", "group"], CLASS)


def test_class(fitted):
    assert len(fitted["board"]) == 4
    assert fitted["metrics"]["Accuracy"] > .8
    assert fitted["training"] == 96 and len(fitted["test"]) == 24
    assert fitted["board"]["Macro F1"].is_monotonic_decreasing


def test_reg(data):
    data["target"] = np.arange(120)*3.0
    fit = train(data, "target", ["x", "group"], REG)
    assert fit["board"].MAE.is_monotonic_increasing
    assert fit["metrics"]["MAE"] < 10


def test_features(data):
    data["copy"] = data.target
    assert candidates(data, "target") == ["x", "group"]


@pytest.mark.parametrize("cols", [[], ["target"], ["customer_id"], ["missing"]])
def test_reject(data, cols):
    with pytest.raises(ValueError):
        train(data, "target", cols, CLASS)


def test_unknown(fitted):
    out, unknown = predict(fitted, pd.DataFrame({"group":["C","A"],"x":[1,115]}))
    assert unknown == ["group"]
    assert out.Prediction.tolist() == ["no","yes"]
    assert out["Input row"].tolist() == [1,2]


@pytest.mark.parametrize("row", [{"x":1},{"x":"bad","group":"A"},{"x":None,"group":None}])
def test_invalid_score(fitted,row):
    with pytest.raises(ValueError):
        predict(fitted, pd.DataFrame([row]))


def test_excel_text():
    book = load_workbook(BytesIO(export(pd.DataFrame({"Prediction":["=1+1"]}))))
    assert book.active["A2"].data_type == "s"


def test_labels(data):
    data.loc[0,"target"] = None
    fit = train(pd.concat([data,data]), "target", ["x","group"], CLASS)
    assert fit["missing"] == 2 and fit["removed"] == 119


def test_small(data):
    with pytest.raises(ValueError):
        train(data.head(25),"target",["x"],CLASS)


def test_numeric_copy(data):
    data["target"] = np.arange(len(data))
    data["leak"] = data.target.astype(float)
    with pytest.raises(ValueError, match="copy"):
        train(data, "target", ["leak"], REG)
