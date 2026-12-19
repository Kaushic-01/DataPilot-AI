"""Presentation shared by the PDF and Excel report builders."""
import re
from datetime import datetime
from textwrap import wrap
from xml.sax.saxutils import escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, Spacer, Table, TableStyle
from reportlab.graphics.shapes import Drawing, Rect, String, Line

NAVY, TEAL, MINT, PALE = "#17365D", "#007F86", "#DDF4EF", "#EDF4FA"
HEADINGS = ("Executive Summary", "Key Business Insights", "Data Quality and Limitations", "Recommended Actions")


def review_text(raw):
    lines = []
    for line in raw.splitlines():
        line = re.sub(r"^#{1,6}\s+", "", line.strip()).replace("**", "").replace("`", "")
        line = re.sub(r"\(?\s*\b(?:cleaning_enabled|missing_value_filling_enabled)\s*:\s*(?:true|false)\)?", "", line, flags=re.I)
        line = line.translate(str.maketrans({"‑": "-", "‐": "-", "\u202f": " ", "\xa0": " "}))
        if re.search(r"customer acquisition|diversified customer base|limited market reach|low exposure risk", line, re.I):
            continue
        if re.search(r"no estimates were|filling was applied|filling was enabled|no null values to fill", line, re.I):
            line = "- Check the cleaning history before treating filled values as observed."
        if line:
            lines.append(line)
    return "\n".join(lines)


def cards(df, tables):
    kpi = dict(tables["Business KPIs"].values)
    entries = [(k, float(v)) for k, v in kpi.items() if pd.notna(v)]
    if not entries:
        entries = [("Records", len(df)), ("Columns", len(df.columns)),
                   ("Missing cells", int(df.isna().sum().sum())), ("Duplicate rows", int(df.duplicated().sum()))]
    return entries[:5]


def chart_data(tables):
    for name in ("Category performance", "City performance"):
        t = tables.get(name)
        if t is not None and "Sales" in t:
            t = t.dropna(subset=["Sales"]).nlargest(6, "Sales")
            if len(t):
                return "Sales by " + name.split()[0].lower() + "  /  up to six groups", list(zip(t.iloc[:, 0], t.Sales))
    t = tables["Missing Values"]
    return "Missing cells by column  /  up to six fields", list(zip(t.iloc[:6, 0], t.iloc[:6, 1])) if not t.empty else []


def count_metric(key):
    return key in ("Records", "Columns", "Unique Customers", "Missing cells", "Duplicate rows")


def excel_front(book, df, tables, name, cleaned, info, summary):
    ws = book.add_worksheet("Executive dashboard")
    ws.hide_gridlines(2)
    ws.set_tab_color(TEAL)
    ws.set_landscape()
    ws.fit_to_pages(1, 1)
    ws.set_column("A:O", 9)
    ws.set_default_row(19)

    def fmt(bg, ink, size, **extra):
        return book.add_format(dict(bg_color=bg, font_color=ink, font_size=size,
                                    valign="vcenter", indent=1, **extra))

    band = fmt(NAVY, "white", 11, bold=True)
    note = fmt(PALE, NAVY, 10, text_wrap=True)
    ws.merge_range("A1:O1", "DATAPILOT AI     /     BUSINESS REPORT", band)
    ws.merge_range("A2:O3", "Executive overview", fmt(NAVY, "white", 23, bold=True))
    ws.merge_range("A4:O4", f"{name}   |   {'Cleaned' if cleaned else 'Original'}   |   {info.get('Scope','Active rows')}   |   {info.get('Selected / active rows',len(df))} records", note)
    ws.merge_range("A5:O6", "Filters   /   " + str(info.get("Filters", "None")), note)
    for i, (key, value) in enumerate(cards(df, tables)):
        col = 3*i
        ws.merge_range(7, col, 7, col+2, key, fmt(MINT, TEAL, 10, bold=True))
        mask = '#,##0' if count_metric(key) else '#,##0.00' + ('"%"' if "(%)" in key else '')
        ws.merge_range(8, col, 9, col+2, value, fmt(PALE, NAVY, 16, bold=True, num_format=mask, shrink=True))
    title, pairs = chart_data(tables)
    ws.merge_range("A12:O12", title, band)
    if pairs:
        for i, (label, value) in enumerate(pairs):
            ws.write_string(i, 16, str(label))
            ws.write_number(i, 17, value)
        ws.set_column("Q:R", 15, None, {"hidden": True})
        chart = book.add_chart({"type": "bar"})
        chart.show_hidden_data()
        chart.add_series({"categories": [ws.name, 0, 16, len(pairs)-1, 16],
                          "values": [ws.name, 0, 17, len(pairs)-1, 17],
                          "fill": {"color": TEAL}, "border": {"none": True},
                          "data_labels": {"value": True, "num_format": "#,##0.00"}})
        chart.set_y_axis({"reverse": True, "label_position": "low"})
        chart.set_legend({"none": True})
        chart.set_size({"width": 920, "height": 265})
        ws.insert_chart("A13", chart)
    ws.merge_range("A25:O25", "Data quality    /    " + str(info.get("Selection score", "See Report Information")), band)
    ws.merge_range("A26:O27", "Margins use paired sales and profit. Filled cells count as present. " +
                   ("Cleaning may have introduced estimates." if cleaned else "Check source values for accuracy."), note)
    ws.print_area("A1:O27")
    if summary:
        page = book.add_worksheet("Executive summary")
        page.hide_gridlines(2)
        page.set_column("A:A", 108)
        page.fit_to_pages(1, 0)
        page.write(0, 0, "AI EXECUTIVE SUMMARY    /    Verify before use", band)
        page.set_row(0, 32)
        r = 1
        for line in summary.splitlines():
            for part in wrap(line, 720):
                heading = part in HEADINGS
                page.write_string(r, 0, part, band if heading else note)
                page.set_row(r, 27 if heading else 18*(1+len(wrap(part, 82))))
                r += 1


def pdf_front(df, tables, name, cleaned, info, summary):
    def para(text, size=11, bold=False, ink=NAVY):
        style = ParagraphStyle("report", fontName="Helvetica-Bold" if bold else "Helvetica",
                               fontSize=size, leading=size+4, textColor=colors.HexColor(ink),
                               spaceAfter=5, keepWithNext=bold)
        return Paragraph(escape(str(text)), style)

    def panel(rows, widths, bg):
        return Table(rows, colWidths=widths, style=TableStyle([
            ("BACKGROUND", (0,0), (-1,-1), colors.HexColor(bg)),
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
            ("LEFTPADDING", (0,0), (-1,-1), 12),
            ("TOPPADDING", (0,0), (-1,-1), 7),
            ("BOTTOMPADDING", (0,0), (-1,-1), 7)]))

    header = panel([[para("DATAPILOT AI     /     BUSINESS REPORT    |    " +
                          datetime.now().strftime("%d %b %Y   %H:%M"), 10, True, "#91EAD7")],
                    [para("Executive overview", 25, True, "#FFFFFF")]], [756], NAVY)
    items = cards(df, tables)
    labels, values = [], []
    for key, value in items:
        labels.append(para(key, 10, True, TEAL))
        display = f"{value:,.0f}" if count_metric(key) else f"{value:,.2f}" + ("%" if "(%)" in key else "")
        values.append(para(display, 16 if len(display)<14 else 11, True))
    out = [header, Spacer(1,10), para(f"{str(name)[:75]}   /   {'Cleaned' if cleaned else 'Original'}   /   {info.get('Scope','Active rows')}   /   {info.get('Selected / active rows',len(df))} records"),
           para("Filters   /   " + str(info.get("Filters", "None"))[:105], 10),
           panel([labels, values], [756/len(items)]*len(items), MINT), Spacer(1,12)]
    title, pairs = chart_data(tables)
    if pairs:
        out.append(para(title, 13, True))
        plot = Drawing(756, 154)
        low = min([0]+[float(v) for _,v in pairs])
        high = max([0]+[float(v) for _,v in pairs])
        step = 460 / (high-low or 1)
        zero = 160-low*step
        plot.add(Line(zero, 4, zero, 152, strokeColor=colors.lightgrey))
        for i, (label, value) in enumerate(pairs):
            y = 74 + (len(pairs)-1-2*i)*min(22, 72/len(pairs))
            plot.add(String(0, y, str(label)[:24], fontSize=10))
            end = zero+float(value)*step
            plot.add(Rect(min(zero,end), y-5, abs(end-zero), 18, fillColor=colors.HexColor(TEAL), strokeColor=None))
            plot.add(String(744, y, f"{value:,.2f}", textAnchor="end", fontName="Helvetica-Bold", fontSize=10))
        out.append(plot)
    out.append(panel([[para("Selection score    " + str(info.get("Selection score","See details")) +
                            "      /      Full data before and after cleaning    " + str(info.get("Full data score before / after","N/A")), 10, True)],
                      [para("Margins use paired values. Filled cells count as present. " +
                            ("Results may include estimates." if cleaned else "Check source accuracy."), 10)]], [756], PALE))
    out.append(PageBreak())
    if summary:
        out.append(para("AI executive summary   /   Verify before use", 17, True))
        for line in summary.splitlines():
            if line.strip():
                heading = line in HEADINGS
                out.append(para(line, 13 if heading else 10, heading, TEAL if heading else NAVY))
        out.append(PageBreak())
    out.append(para("Report details", 17, True))
    out.append(para(name, 10))
    for key, value in info.items():
        out.append(para(f"{key}     {value}", 9))
    return out
