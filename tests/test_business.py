from io import BytesIO
import pandas as pd
import pytest
from openpyxl import load_workbook
from agents.business import scenarios, portfolio, rfm, workbook


def test_cost_model():
    t = scenarios(1000, 200, 300, 1200, 10, 0, 0, 5)
    assert t.Profit.tolist() == pytest.approx([200, 146.25, 250, 361.25])
    assert t.iloc[2]["Break-even sales"] == 600
    assert t.iloc[2]["Sales gap"] == pytest.approx(-100)


def test_nonpositive_contribution():
    row = scenarios(100, -50, 0, 0, 0, 0, 0, 5).iloc[2]
    assert pd.isna(row["Break-even sales"]) and pd.isna(row["Attainment (%)"])


def test_invalid_cost():
    with pytest.raises(ValueError):
        scenarios(100, 20, 81, 100, 0, 0, 0, 5)


def test_pareto_and_losses():
    df = pd.DataFrame(dict(s=[6,2,2,None], p=[1,-1,1,99], g=["x","y","z","w"]))
    t, flags, idx = portfolio(df, "s","p","g")
    assert len(idx) == 3 and flags.Position.tolist() == [2]
    assert t["To 80%"].tolist() == [True,True,False]
    df.loc[0,"s"] = -1
    assert "Share (%)" not in portfolio(df,"s","p","g")[0]


def test_outlier():
    df = pd.DataFrame(dict(s=[1]*9+[100], p=[1]*10, g=["x"]*10))
    assert portfolio(df,"s","p","g")[1].Position.tolist() == [10]


def test_rfm_order_and_safe_workbook():
    df = pd.DataFrame(dict(c=["=1+1","=1+1","b"], d=["2025-01-01"]*2+["2025-01-05"],
                           s=[5,6,11], o=["x","x","y"]))
    t, anchor, n = rfm(df,"c","d","s","o")
    assert t.Frequency.tolist() == [1,1] and t.M.tolist() == [3,3]
    assert t.R.iloc[0] < t.R.iloc[1] and anchor == "2025-01-05" and n == 3
    book = load_workbook(BytesIO(workbook({"RFM":t},"#205cc3")))
    assert book["RFM"]["A2"].data_type == "s"
