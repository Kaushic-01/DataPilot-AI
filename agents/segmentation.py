"""Customer segmentation from transaction lines."""
from io import BytesIO

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


def segment(df, customer, date, amount, order=None):
    cols = [customer, date, amount] + ([] if order is None else [order])
    if len(set(cols)) != len(cols):
        raise ValueError("Choose distinct columns for each role.")
    x = df[cols].copy()
    x.columns = ["Customer", "Date", "Amount"] + ([] if order is None else ["Order"])
    if pd.api.types.is_numeric_dtype(x.Date):
        raise ValueError("Use calendar dates instead of numeric date codes.")
    for c in ["Customer"] + ([] if order is None else ["Order"]):
        x[c] = x[c].astype("string").str.strip().replace("", pd.NA)
    x["Date"] = pd.to_datetime(x.Date, format="mixed", utc=True, errors="coerce").dt.normalize()
    x["Amount"] = pd.to_numeric(x.Amount, errors="coerce").replace([np.inf, -np.inf], np.nan)
    x = x.dropna()
    if x.empty:
        raise ValueError("No complete transactions. Check the columns and filters.")
    ref = x.Date.max()
    r = x.groupby("Customer").agg(
        Recency=("Date", lambda s: (ref - s.max()).days),
        Frequency=("Amount", "size") if order is None else ("Order", "nunique"),
        Monetary=("Amount", "sum"))
    if len(r) < 6 or len(r.drop_duplicates()) < 3:
        raise ValueError("Use at least six customers and three distinct RFM profiles.")
    z = StandardScaler().fit_transform(r)
    scores = {}
    labels = {}
    with threadpool_limits(limits=1):
        for k in range(2, min(6, len(r)//2, len(r.drop_duplicates())) + 1):
            y = KMeans(n_clusters=k, random_state=42, n_init=10).fit_predict(z)
            if len(set(y)) != k:
                continue
            idx = np.arange(len(y))
            if len(y) > 2000:
                idx = np.random.default_rng(42).choice(len(y), 2000, replace=False)
            if len(set(y[idx])) < 2:
                continue
            scores[k] = silhouette_score(z[idx], y[idx])
            labels[k] = y
    if not scores:
        raise ValueError("No usable clustering for this selection.")
    best = max(scores, key=scores.get)
    r["Segment"] = labels[best] + 1
    profiles = r.groupby("Segment").agg(
        Customers=("Frequency", "size"), Mean_days=("Recency", "mean"),
        Mean_frequency=("Frequency", "mean"), Mean_value=("Monetary", "mean"),
        Total_value=("Monetary", "sum")).reset_index()
    return {"Customers": r.reset_index(), "Profiles": profiles,
            "Comparison": pd.DataFrame(list(scores.items()), columns=["Clusters", "Silhouette"]),
            "Settings": pd.DataFrame([dict(Reference_UTC=str(ref.date()), Excluded=len(df)-len(x),
                                           Frequency="Rows" if order is None else "Distinct orders",
                                           Selected_k=best, Scored_rows=len(x))])}


def workbook(tables):
    buf = BytesIO()
    options = dict(strings_to_formulas=False, strings_to_urls=False)
    with pd.ExcelWriter(buf, engine="xlsxwriter", engine_kwargs={"options": options}) as writer:
        for name, table in tables.items():
            table.to_excel(writer, sheet_name=name, index=False)
            sheet = writer.sheets[name]
            sheet.freeze_panes(1, 0)
            sheet.set_column(0, len(table.columns)-1, 21)
            sheet.autofilter(0, 0, len(table), len(table.columns)-1)
    return buf.getvalue()


def render_segments(active, cleaned):
    import streamlit as st
    import plotly.express as px
    from tools.dashboard_filters import selected_rows

    selection = st.session_state.get("dp_selection", {})
    use = st.checkbox("Use dashboard filters", disabled=not selection)
    df = selected_rows(active, selection) if use and selection else active
    st.caption(f"{len(df):,} of {len(active):,} rows. Use ISO dates. Ambiguous dates default to month first.")
    if cleaned:
        st.warning("Cleaning may change customer identifiers and amounts. Check original records.")
    names = {str(c).strip().lower().replace(" ", "_"): c for c in df}
    if len(names) < 3:
        st.info("Provide a customer ID, date and transaction amount.")
        return
    boxes = st.columns(4)

    def pick(i, title, keys):
        options = [None, *df.columns]
        default = next((names[k] for k in keys if k in names), None)
        return boxes[i].selectbox(title, options, index=options.index(default),
                                  format_func=lambda x: str(x) if x is not None else ("Count rows" if i == 3 else "Choose column"))

    customer = pick(0, "Customer ID", ["customer_id", "customerid"])
    date = pick(1, "Transaction date", ["order_date", "date", "transaction_date"])
    amount = pick(2, "Line amount", ["sales", "amount", "revenue"])
    order = pick(3, "Order ID (optional)", ["order_id", "invoice_id"])
    st.caption("Recency counts days since the last purchase relative to the latest valid date. "
               "Frequency counts distinct orders per customer, or rows if no order ID is selected. "
               "Monetary value sums all valid lines, including negative amounts.")
    if None in (customer, date, amount):
        return
    try:
        tables = segment(df, customer, date, amount, order)
    except ValueError as exc:
        st.warning(str(exc))
        return
    r, p, scores, settings = tables.values()
    info = settings.iloc[0]
    st.caption(f"Reference date {info.Reference_UTC} UTC · {info.Excluded} incomplete or invalid rows excluded.")
    a, b, c = st.columns(3)
    a.metric("Customers", f"{len(r):,}")
    b.metric("Segments", len(p))
    c.metric("Best silhouette", f"{scores.Silhouette.max():.3f}")
    st.caption("K-Means uses standardised RFM values. The highest silhouette score wins "
               "(up to 2,000 sampled customers). Scores near zero suggest overlap. "
               "Segment numbers can change with filters and do not imply rank.")
    st.subheader("Segment profiles")
    st.dataframe(p.round(2), hide_index=True)
    chart = r.assign(Segment=r.Segment.astype(str))
    st.plotly_chart(px.scatter(chart, x="Recency", y="Monetary", color="Segment",
                               hover_data=["Frequency"], labels={"Recency":"Days since last purchase",
                                                                "Monetary":"Total customer value"}))
    with st.expander("Compare cluster counts"):
        st.dataframe(scores, hide_index=True)
    with st.expander("Review customer assignments"):
        st.dataframe(r, hide_index=True)
    st.download_button("Download segmentation report", workbook(tables), "DataPilot_Segments.xlsx")
    from agents.llm_provider import LLM_PROVIDER
    with st.expander("Review segment averages shared with " + LLM_PROVIDER):
        st.dataframe(p.round(2), hide_index=True)
    if p.Customers.min() < 5:
        st.caption("AI suggestions disabled for groups smaller than five customers.")
    elif st.button("Suggest experiments with AI"):
        from agents.analyst_agent import ask_llm
        try:
            choices = choose_experiments(p, info.Frequency, ask_llm)
        except Exception:
            st.warning("Could not match an experiment to every segment. Try again or check Settings.")
            return
        st.caption("Within each segment, randomly assign eligible customers to the test or control group. "
                   "Keep the original segment assignments and compare both groups over the same 30 days.")
        for number, (experiment, metric) in choices.items():
            with st.container(border=True):
                st.subheader(f"Segment {number}")
                st.write(experiment)
                st.markdown("**Measure**")
                st.write(metric)


EXPERIMENTS = {
    "return": ("Test a reminder featuring a previously purchased product against no reminder.",
               "Compare the percentage of assigned customers who purchase again within 30 days."),
    "bundle": ("Test a complementary product bundle against the usual product display.",
               "Compare net sales per assigned customer over 30 days, including customers with no purchases."),
    "loyalty": ("Test a loyalty invitation against the usual customer experience.",
                "Compare the percentage of assigned customers who make a purchase within 30 days."),
    "discovery": ("Test a curated product collection against the standard catalogue.",
                  "Compare sales per assigned customer over 30 days, counting non-buyers as zero."),
}


def choose_experiments(profiles, frequency, ask):
    import json

    prompt = (
        "Choose one experiment for each segment based on the supplied averages. "
        "Mean_days is days since the last purchase at the reference date. "
        f"Frequency counts {frequency}. Mean_value is total spend averaged across customers. "
        "Return only a JSON object mapping every segment number as a string to an experiment key. "
        "Options " + json.dumps({k: v[0] for k, v in EXPERIMENTS.items()}) +
        " Profiles " + profiles.round(2).to_json(orient="records")
    )
    raw = ask(prompt).strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    result = json.loads(raw)
    ids = profiles.Segment.astype(str).tolist()
    if not isinstance(result, dict) or set(result) != set(ids):
        raise ValueError("Unexpected segments")
    if any(not isinstance(v, str) or v not in EXPERIMENTS for v in result.values()):
        raise ValueError("Unknown experiment")
    return {i: EXPERIMENTS[result[i]] for i in ids}
