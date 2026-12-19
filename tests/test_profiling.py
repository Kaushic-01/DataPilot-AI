from io import BytesIO
import json

import numpy as np
import pandas as pd
import pytest

from agents.profiling import profile, evidence
from agents.evaluation import report


def test_missing():
    d = pd.DataFrame({"x":[" ",None,"abc"]})
    t = profile(d)
    assert t["Overview"]["Missing cells"][0] == 2
    assert t["Overview"]["Duplicate rows"][0] == 1
    assert d.x.iloc[0] == " "


def test_empty_column():
    assert "Empty" in profile(pd.DataFrame({"a":[None,None]}))["Checks"].Finding.tolist()


def test_id():
    t = profile(pd.DataFrame({"customer_id":range(10)}))
    assert t["Columns"]["Possible ID"][0] and t["Statistics"].empty


def test_constant():
    t = profile(pd.DataFrame({"x":[1]*20,"y":[1]*19+[2]}))
    assert {"Constant","Near constant"} <= set(t["Checks"].Finding)


def test_outlier():
    t = profile(pd.DataFrame({"x":[1,2,3,4,100,np.inf]}))
    assert t["Statistics"]["IQR flags"][0] == 1
    assert t["Columns"].Infinite[0] == 1


def test_corr():
    t = profile(pd.DataFrame({"Measure":[1,2,3,4],"y":[4,3,2,1]}))
    assert t["Correlation"].y[0] == pytest.approx(-1)


def test_boolean():
    t = profile(pd.DataFrame({"x":[True,False]}))
    assert t["Columns"].Type[0] == "Boolean"


def test_date():
    t = profile(pd.DataFrame({"x":["2025-01-01","2025-02-01"]}))
    assert t["Columns"].Type[0] == "Likely ISO date"


def test_private():
    s = json.dumps(evidence(profile(pd.DataFrame({"secret":["private"]}))))
    assert "private" not in s and "secret" not in s


def test_export():
    from openpyxl import load_workbook
    t = profile(pd.DataFrame({"col":["=1+1"]}))
    w = load_workbook(BytesIO(report(t)))
    assert len(w.sheetnames)==6
    assert w["Top values"]["B2"].data_type=="s"


@pytest.mark.parametrize("df",[pd.DataFrame(),pd.DataFrame([[1,2]],columns=["x","x"])])
def test_bad(df):
    with pytest.raises(ValueError):
        profile(df)
