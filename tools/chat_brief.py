"""Result-based analysis. Never send result rows to a model."""
import re
import numpy as np
import pandas as pd

from tools.ui_helpers import label


def quality(raw, active, mode):
    before = int(raw.isna().sum().sum())
    after = int(active.isna().sum().sum())
    note = (f"{mode} data · {len(active):,} of {len(raw):,} rows · "
            f"{after:,} missing cells ({before:,} originally).")
    if after:
        note += " Missing values can change group totals and averages."
    if before > after:
        note += " Cleaning filled or removed missing data. Compare with original results before acting."
    return note


def describe(chat):
    data = chat["result"]
    count = len(data)
    default = (f"{count:,} rows returned.", "Review the filters and calculation before acting.",
               "Give me a dataset overview", None)
    if chat.get("truncated"):
        return ("Partial results. Overall rankings may differ.", "Narrow the selection.",
                "Give me a dataset overview", None)
    if not count or not data.columns.is_unique:
        return default
    if {"Missing Values", "Missing Percentage", "Column"} <= set(data):
        n = data["Missing Values"].sum()
        return (f"{n:,} missing cells across {len(data)} columns.",
                "Review affected rows before filling gaps." if n else "Check for duplicate records next.",
                "Identify duplicate rows", None)
    names = {c: str(c).lower().replace("_", " ").strip() for c in data}
    measures = [c for c in data if data[c].dtype.kind in "iuf" and
                re.fullmatch(r"(?:(?:total|sum|average|avg) )?(?:sales|revenue|profit|quantity|cost|profit margin|percentage contribution)", names[c])]
    if not measures:
        return default
    metric = measures[0]
    dims = [c for c in data if data[c].dtype.kind in "OUS" and
            names[c] in {"category", "product category", "city", "region", "customer name", "product",
                         "segment", "customer segment"}]
    unit = "%" if names[metric] in {"profit margin", "percentage contribution"} else ""
    title = label(metric)
    follow = "Identify missing values in the dataset."
    if "sales" in names[metric] and dims and names[dims[0]] in {"category", "product category"}:
        follow = "Calculate the profit margin percentage for each product category."
    values = data[metric]
    if values.isna().any() or not np.isfinite(values).all():
        return ("Some figures are missing or non-finite.", "Check the source values.", follow, None)
    if count == 1:
        prefix = f"{data[dims[0]].iloc[0]} · " if dims else ""
        return (f"{prefix}{title} = {values.iloc[0]:,.2f}{unit}.",
                "Check the underlying rows for unusually large transactions.", follow, None)
    if len(dims) != 1:
        return default
    dim = dims[0]
    if data[dim].isna().any() or not data[dim].astype(str).is_unique:
        return default
    ranked = data.sort_values(metric, ascending=False, kind="stable")
    first, second = ranked[metric].iloc[:2]
    who = ranked[dim].iloc[0]
    ties = int(values.eq(first).sum())
    summary = (f"{ties} groups tie at {first:,.2f}{unit}." if ties > 1 else
               f"{who} leads at {first:,.2f}{unit}, followed by {ranked[dim].iloc[1]} at {second:,.2f}{unit}.")
    action = ("Compare profit margins before allocating more budget to higher sales groups."
              if names[metric].endswith(("sales", "revenue")) else
              "Compare transaction counts to see how much evidence supports each figure.")
    chart = (dim, metric) if count <= 15 and chat.get("sql") and not chat.get("chart_type") else None
    return f"{title} among displayed rows — {summary}", action, follow, chart


def report(history, note):
    """Printable transcript of saved answers with bounded table previews."""
    from io import BytesIO
    from textwrap import wrap
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.pagesizes import A4

    out = BytesIO()
    pdf = Canvas(out, pagesize=A4)
    pdf.setTitle("DataPilot AI | Analysis transcript")
    navy, teal = "#142D49", "#00776D"

    def page():
        pdf.setFillColor(navy)
        pdf.rect(0, 780, 596, 62, fill=1, stroke=0)
        pdf.setFillColorRGB(1, 1, 1)
        pdf.setFont("Helvetica-Bold", 15)
        pdf.drawString(36, 804, "DataPilot AI   /   Analysis transcript")
        pdf.setFont("Helvetica", 10)
        pdf.drawRightString(558, 805, f"Page {pdf.getPageNumber()}")
        pdf.setFillColor(teal)
        pdf.rect(36, 40, 522, 1, fill=1, stroke=0)
        pdf.drawString(36, 24, "Review before sharing    /    Tables preview up to 20 rows per answer")
        return 750

    y = page()

    def line(text, bold=False, mono=False):
        nonlocal y
        font = "Courier" if mono else ("Helvetica-Bold" if bold else "Helvetica")
        size = 9 if mono else (12 if bold else 10)
        for part in str(text).splitlines():
            for row in wrap(part, 94 if mono else 86):
                if y < 62:
                    pdf.showPage()
                    y = page()
                pdf.setFillColor(teal if bold else navy)
                pdf.setFont(font, size)
                pdf.drawString(36, y, row)
                y -= 15 if not mono else 12
        y -= 5

    line(note)
    for i, chat in enumerate(history, 1):
        if y < 170:
            pdf.showPage()
            y = page()
        line(f"{i:02}   /   {chat.get('agent_name') or 'Analyst'}", True)
        line(chat["question"], True)
        if chat.get("resolved_question") and chat["resolved_question"] != chat["question"]:
            line("Interpreted as " + chat["resolved_question"])
        for warning in chat.get("warnings", []):
            line(warning)
        summary, action, follow, _ = describe(chat)
        line(summary)
        line("Next step  /  " + action)
        line("Follow-up  /  " + follow)
        if chat.get("sql"):
            line(chat["sql"], mono=True)
        data = chat["result"]
        line(f"Results   /   {min(len(data),20)} of {len(data)} saved rows", True)
        line(data.head(20).to_string(index=False, max_colwidth=36, line_width=92), mono=True)
        y -= 10
    pdf.save()
    return out.getvalue()
