from io import BytesIO

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from agents.forecasting import scores, required_months, lead_errors, workbook
from agents.time_series import periods


def test_quarter_gaps():
    rows = pd.DataFrame({"date": pd.to_datetime(["2024-01-01", "2024-03-01", "2024-10-01", "2025-01-01"]),
                         "amount": [2, 3, 8, 10]})
    table = periods(rows, "Quarterly", "Sum", 2)
    assert len(table) == 5 and table.Period.iloc[-1] == "2025Q1"
    assert table["YoY (%)"].iloc[-1] == 100
    assert table["QoQ (%)"].iloc[-1] == 25
    assert np.isnan(table["QoQ (%)"].iloc[3])
    assert table["Moving average"].iloc[-1] == 9


def test_mape():
    stats = scores([0, -10, 20], [7, -11, 16])
    assert stats["MAPE count"] == 2
    assert stats["MAPE (%)"] == pytest.approx(15)
    assert np.isnan(scores([0], [1])["MAPE (%)"])


def test_by_lead():
    result = {"Model comparison": pd.DataFrame({"Model": ["A"]}),
              "Validation": pd.DataFrame({"Actual": [1, 2, 0], "A": [3, 0, 5], "Lead": [1, 2, 1]}),
              "Forecast": pd.DataFrame({"Month": ["2026-01"], "Forecast": [1], "Lower": [0], "Upper": [2]})}
    table = lead_errors(result)
    assert list(table.Bias) == [3.5, -2]
    assert list(table["MAPE count"]) == [1, 1]
    buf = workbook({**result, "Error by lead": table}, {"Model": "A"})
    assert pd.read_excel(BytesIO(buf), sheet_name="Error by lead").Bias.tolist() == [3.5, -2]


def test_history_check():
    assert required_months(1) == 32 and required_months(12) == 43
    app = AppTest.from_string("""
import pandas as pd
from agents.forecasting import render_forecast
render_forecast(pd.DataFrame({"date":pd.date_range("2024-01-01", periods=365), "sales":1}),False)
""").run()
    assert not app.exception and "37 months" in app.info[0].value


def test_quarter_screen():
    app = AppTest.from_string("""
import pandas as pd
from agents.time_series import render_series
render_series(pd.DataFrame({"date":pd.date_range("2024-01-01", periods=24, freq="ME"), "sales":1}), False)
""", default_timeout=20).run()
    app.selectbox[2].select("Quarterly").run()
    assert not app.exception and app.metric[1].label == "Quarter over quarter"
    assert app.metric[0].value == "3.00"
