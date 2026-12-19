"""Row-level review signals. No rows are removed from the active dataset."""
import json
from io import BytesIO

import numpy as np
import pandas as pd

from tools.data_analysis import get_numeric_data
from tools.dashboard_filters import selected_rows

METHODS = ["IQR", "Z-score", "Isolation Forest"]
LEVELS = ["Unflagged", "Low", "Medium", "High"]
COLORS = dict(zip(LEVELS, ["#8599AA", "#23AD99", "#EFA845", "#E56B69"]))
MIN_FOREST = 30


def detect(frame, columns, methods=METHODS, fence=1.5, threshold=3.0):
    """Return positional results for complete rows and per-measure limits."""
    if not columns or not methods or not set(methods).issubset(METHODS):
        raise ValueError("Select at least one measure and method.")
    x = frame[columns].astype(float).reset_index(drop=True)
    x = x.replace([np.inf, -np.inf], np.nan).dropna()
    if len(x) < 4:
        raise ValueError("At least four complete rows are needed. Try fewer measures or reset filters.")
    varying = x.columns[x.nunique() > 1]
    if not len(varying):
        raise ValueError("All selected measures are constant on complete rows.")
    q1, q3 = x.quantile(.25), x.quantile(.75)
    low, high = q1 - fence*(q3-q1), q3 + fence*(q3-q1)
    mean, sd = x.mean(), x.std(ddof=0)
    z = (x-mean)/sd.replace(0, np.nan)
    limits = pd.DataFrame({"Measure": list(columns), "IQR lower": low.values,
                           "IQR upper": high.values, "Mean": mean.values,
                           "Population SD": sd.values})
    out = pd.DataFrame({"Selection row": x.index+1}, index=x.index)
    reasons = pd.Series("", index=x.index)
    used = []
    for method in methods:
        if method == "Isolation Forest":
            if len(x) < MIN_FOREST:
                continue
            from sklearn.ensemble import IsolationForest
            model = IsolationForest(n_estimators=100, contamination="auto", random_state=42, n_jobs=1)
            scores = model.fit(x[varying]).decision_function(x[varying])
            out["Forest score"] = scores
            out[method] = scores < 0
            reasons.loc[out[method]] += "Isolation Forest: negative decision score. "
        else:
            hits = ((x < low) | (x > high)) if method == "IQR" else z.abs() > threshold
            out[method] = hits.any(axis=1)
            for col in columns:
                reasons.loc[hits[col]] += f"{method}: {col}. "
        used.append(method)
    if not used:
        raise ValueError(f"Isolation Forest needs {MIN_FOREST} complete rows here. Select IQR or Z-score.")
    out["Votes"] = out[used].sum(axis=1).astype(int)
    out["Priority"] = out.Votes.map(dict(enumerate(LEVELS)))
    out["Reasons"] = reasons.str.strip()
    return out, limits, used


def workbook(frame, flags, limits, info):
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="xlsxwriter", engine_kwargs={"options": {
            "strings_to_formulas": False, "strings_to_urls": False}}) as writer:
        for title, data in [
            ("Review", flags.reset_index(drop=True)),
            ("Flagged records", frame.iloc[flags.index].reset_index(drop=True)),
            ("Reference values", limits),
            ("Run settings", pd.DataFrame(list(info.items()), columns=["Setting", "Value"])),
        ]:
            data.to_excel(writer, sheet_name=title, index=False)
            sheet = writer.sheets[title]
            sheet.freeze_panes(1, 1)
            sheet.autofilter(0, 0, len(data), len(data.columns)-1)
            sheet.set_column(0, len(data.columns)-1, 20)
            for i, col in enumerate(data.columns):
                if col in ("Reasons", "Value"):
                    sheet.set_column(i, i, 65)
    return buffer.getvalue()


def detection_summary(out, excluded, used, cleaned):
    return {
        "scored": len(out), "excluded": excluded, "cleaned": bool(cleaned),
        "unique_flagged_rows": int((out.Votes > 0).sum()),
        "one_method": int((out.Votes == 1).sum()),
        "two_methods": int((out.Votes == 2).sum()),
        "three_methods": int((out.Votes == 3).sum()),
        "method_counts": {m: int(out[m].sum()) for m in used},
    }


def explain_counts(stats):
    cleaning = ("Cleaning was enabled. Check whether filled values affected the flags."
                if stats["cleaned"] else "Cleaning was disabled.")
    return (
        f"Of {stats['scored']:,} scored rows, {stats['unique_flagged_rows']:,} distinct rows "
        f"were flagged ({stats['unique_flagged_rows']/stats['scored']:.1%}). "
        f"Excluded from scoring: {stats['excluded']:,}. {cleaning}\n\n"
        f"Exactly one method flagged {stats['one_method']:,} rows, two methods flagged "
        f"{stats['two_methods']:,}, and three methods flagged {stats['three_methods']:,}. "
        "Each row counts once in the flagged total. Agreement across methods does not "
        "indicate duplicate records or prove an error."
    )


def review_suggestion(stats, ask):
    checks = {"source": "Compare the flagged amounts with the original source records."}
    if stats["two_methods"] or stats["three_methods"]:
        checks["agreement"] = "Start with the highest-vote rows. Check which measures triggered each method and verify the amounts against the source."
    if stats["one_method"]:
        checks["single"] = "Inspect rows flagged by only one method and compare them with similar unflagged records."
    if stats["cleaned"]:
        checks["cleaning"] = "Compare the flagged records before and after cleaning for changes to the selected measures."
    prompt = ("Choose the most useful next review step from these options. Return just its key. "
              "Counts overlap across methods. " + json.dumps({"options": checks, "counts": stats}))
    key = str(ask(prompt)).strip().lower()
    return checks.get(key)


def render_anomalies(active, cleaned):
    import streamlit as st
    import plotly.express as px

    st.caption("Find unusual records for review. The active dataset stays unchanged.")
    selection = st.session_state.get("dp_selection", {})
    subset = st.checkbox("Use dashboard filters", disabled=not selection) and bool(selection)
    frame = selected_rows(active, selection) if subset else active
    if frame.empty or not frame.columns.is_unique:
        st.info("Check dashboard filters and make sure column names are unique.")
        return
    options = list(get_numeric_data(frame).columns)
    if not options:
        st.info("Select a dataset with numeric measures. Common ID fields are excluded.")
        return
    defaults = [c for c in options if str(c).strip().lower() in ("sales", "profit")]
    cols = st.multiselect("Measures", options, default=defaults or options[:2])
    methods = st.multiselect("Detection methods", METHODS, default=METHODS)
    with st.expander("Thresholds and interpretation"):
        fence = st.slider("IQR multiplier", 1.0, 4.0, 1.5, .25)
        threshold = st.slider("Absolute Z-score threshold", 1.5, 5.0, 3.0, .25)
        st.write("IQR flags values outside the quartile fences. Z-score uses population standard deviation. "
                 "Isolation Forest flags negative decision scores using its automatic threshold. "
                 "Each method votes once per row, even when several measures trigger it.")
        st.caption("Low = one vote, Medium = two, High = three. Priority measures agreement only. "
                   "It does not measure financial impact, fraud probability or data accuracy.")
    try:
        out, limits, used = detect(frame, cols, methods, fence, threshold)
    except ValueError as exc:
        st.info(str(exc))
        return
    flags = out[out.Votes > 0].sort_values("Votes", ascending=False, kind="stable")
    if len(out) < MIN_FOREST:
        st.warning("Small sample. Interpret flags cautiously. Isolation Forest is skipped below 30 complete rows.")
    if cleaned:
        st.caption("Cleaning is active. Filled values and removed duplicates can change the results.")
    st.caption(f"{len(frame):,} selected rows from {len(active):,} active rows. Selection row starts at 1 within this view. "
               "Missing or infinite selected values exclude the row from all methods.")
    for box, (name, count) in zip(st.columns(4), [
        ("Scored", len(out)), ("Excluded", len(frame)-len(out)),
        ("Flagged", len(flags)), ("Multiple methods", int((out.Votes >= 2).sum()))]):
        box.metric(name, f"{count:,}")
    st.caption("Flagged rows by method   •   " + "   |   ".join(f"{m} {out[m].sum():,}" for m in used))
    axis = st.selectbox("Measure to plot", cols)
    plot = out[["Selection row", "Priority", "Votes", "Reasons"]].copy()
    plot["Value"] = frame.iloc[out.index][axis].to_numpy()
    fig = px.scatter(plot, x="Selection row", y="Value", color="Priority",
                     color_discrete_map=COLORS, category_orders={"Priority": LEVELS},
                     labels={"Value": str(axis)}, hover_data=["Votes", "Reasons"])
    fig.update_layout(height=360, margin=dict(t=15))
    st.plotly_chart(fig, width="stretch")
    st.caption("Colour reflects all selected measures. Hover over a point to see the reasons.")
    with st.expander("Reference values"):
        st.dataframe(limits, hide_index=True, width="stretch")
    if flags.empty:
        st.info("No rows crossed the selected thresholds. This does not establish that every value is correct.")
        return
    st.subheader("Records to review")
    display = flags[["Selection row", "Priority", "Votes", "Reasons"]].copy()
    for c in cols:
        display[f"Value · {c}"] = frame.iloc[flags.index][c].to_numpy()
    st.dataframe(display, hide_index=True, width="stretch")
    info = {"Selected": len(frame), "Scored": len(out), "Flagged": len(flags),
            "Cleaned": cleaned, "Dashboard filters applied": bool(subset),
            "Methods": ", ".join(used), "IQR multiplier": fence,
            "Absolute Z threshold": threshold, "Forest": "Automatic threshold, seed 42",
            "Priority": "Low 1 vote, Medium 2 votes, High 3 votes",
            "Row order": "Review and Flagged records sheets use the same order."}
    st.caption("The Excel file includes all original columns of flagged records in the current view.")
    st.download_button("Download anomaly report", workbook(frame, flags, limits, info),
                       "DataPilot_Anomalies.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       on_click="ignore")
    from agents.llm_provider import LLM_PROVIDER
    summary = detection_summary(out, len(frame)-len(out), used, cleaned)
    st.subheader("How to read the results")
    st.text(explain_counts(summary))
    with st.expander("Review counts shared with " + LLM_PROVIDER):
        st.json(summary)
    if st.button("Suggest a review step with AI"):
        from agents.analyst_agent import ask_llm
        try:
            with st.spinner("Selecting a review step"):
                suggestion = review_suggestion(summary, ask_llm)
        except Exception:
            suggestion = None
        if suggestion:
            st.text(suggestion)
        else:
            st.info("Local suggestion: compare the flagged amounts with original source records.")
