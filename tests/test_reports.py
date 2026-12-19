from io import BytesIO

import pytest
from openpyxl import load_workbook
from pypdf import PdfReader

from agents.report_agent import generate_excel_report, generate_pdf_report
from agents.report_layout import review_text
from tools.dashboard_filters import selected_rows


@pytest.mark.parametrize("filtered,n,sales,profit", [(False, 11, 316000, 54550), (True, 4, 145000, 22250)])
def test_exports(cleaned, filtered, n, sales, profit):
    rows = selected_rows(cleaned, {"category": ["Technology"]} if filtered else {})
    details = {"Selected / active rows": f"{n} / 11", "Filters": "Technology" if filtered else "None"}
    marker = "Edited summary for this selection"
    if filtered:
        details["AI summary"] = marker
    book = load_workbook(BytesIO(generate_excel_report(rows, "sample.csv", True, details)))
    dashboard = book["Executive dashboard"]
    assert dashboard["A9"].value == sales
    assert dashboard["G9"].value == profit
    assert dashboard["J9"].value == pytest.approx(100 * profit / sales)
    assert len(dashboard._charts) == 1
    data = list(book["Dataset"].values)[3:]
    assert len(data) == n
    assert sum(row[3] for row in data) == sales
    assert ("Executive summary" in book.sheetnames) == filtered
    if filtered:
        assert all(row[5] == "Technology" for row in data)
        assert book["Executive summary"]["A2"].value == marker
    pdf = PdfReader(BytesIO(generate_pdf_report(rows, "sample.csv", True, details)))
    pages = [page.extract_text() for page in pdf.pages]
    assert "Executive overview" in pages[0]
    assert f"{n} / 11" in pages[0]
    assert f"{sales:,.2f}" in pages[0]
    assert f"{profit:,.2f}" in pages[0]
    assert any("2. Business KPIs" in p and "Unique Customers" in p for p in pages)
    assert (marker in "\n".join(pages)) == filtered


def test_clean_summary():
    draft = "### Executive Summary\n**Sales** 145,000\nCleaned (cleaning_enabled: true)"
    text = review_text(draft)
    assert "Sales 145,000" in text
    assert all(token not in text for token in ("###", "**", "cleaning_enabled"))
