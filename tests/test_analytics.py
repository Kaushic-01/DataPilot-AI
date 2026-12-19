import pandas as pd
import pytest

from tools.data_cleaning import clean_column_names, remove_whitespace
from tools.data_analysis import business_kpis, numerical_analysis
from tools.data_quality import quality_metrics
from tools.dashboard_filters import selected_rows


def test_cleaning_and_scores(raw, cleaned):
    before, _ = quality_metrics(raw)
    after, _ = quality_metrics(cleaned)
    assert raw.shape == (13, 6)
    assert (before["Missing cells"], before["Duplicate rows"]) == (7, 2)
    assert before["Score"] == pytest.approx(88.461538)
    assert cleaned.shape == (11, 6)
    assert after["Score"] == 100
    people = cleaned.set_index("customer_id")
    assert people.loc[104, "customer_name"] == "Sneha"
    assert people.loc[105, "profit"] == 4750
    assert people.loc[108, "sales"] == 28000
    assert people.loc[106, "category"] == "Furniture"


def test_blank_text():
    df = pd.DataFrame({"city": ["  ", " Delhi "]})
    result = remove_whitespace(df)
    assert pd.isna(result.city.iloc[0])
    assert result.city.iloc[1] == "Delhi"
    assert df.city.iloc[1] == " Delhi "


@pytest.mark.parametrize("names", [["Order ID", "order_id"], ["!!!"]])
def test_invalid_column_names(names):
    with pytest.raises(ValueError):
        clean_column_names(pd.DataFrame(columns=names))


def test_empty_quality():
    with pytest.raises(ValueError):
        quality_metrics(pd.DataFrame())


def test_full_kpis_and_statistics(cleaned):
    k = business_kpis(cleaned)
    assert k["Total Sales"] == 316000
    assert k["Total Profit"] == 54550
    assert k["Average Sales"] == pytest.approx(316000 / 11)
    assert k["Profit Margin (%)"] == pytest.approx(54550 * 100 / 316000)
    assert k["Unique Customers"] == 11
    stats = numerical_analysis(cleaned)
    assert stats.loc["sales", "median"] == 28000
    assert stats.loc["profit", "variance"] == pytest.approx(2904409.09, abs=0.01, rel=0)


def test_margin_uses_paired_values():
    k = business_kpis(pd.DataFrame({"sales": [100, 200, None], "profit": [20, None, 50]}))
    assert (k["Total Sales"], k["Total Profit"], k["Profit Margin (%)"]) == (300, 70, 20)


@pytest.mark.parametrize("sales", [[0, 0], [5, -5], [float("nan")] * 2])
def test_undefined_margin(sales):
    k = business_kpis(pd.DataFrame({"sales": sales, "profit": [1, 2]}))
    assert "Profit Margin (%)" not in k


def test_multi_filter_and_reset(cleaned):
    chosen = {"category": ["Technology"], "city": ["Chennai", "Delhi"]}
    assert set(selected_rows(cleaned, chosen).customer_id) == {102, 105, 110}
    assert selected_rows(cleaned, {"category": ["Technology"], "city": ["Bangalore"]}).empty
    assert selected_rows(cleaned, {"removed_column": ["x"]}).empty
    assert len(selected_rows(cleaned, {})) == 11


def test_missing_label_collision_and_repeated_index():
    df = pd.DataFrame({"city": ["(Missing)", None, "  "]}, index=[1, 1, 2])
    assert len(selected_rows(df, {"city": ["(Missing)*"]})) == 2
    assert len(selected_rows(df, {"city": ["(Missing)"]})) == 1
