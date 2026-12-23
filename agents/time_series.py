"""Calendar-aware descriptive analysis for the active DataPilot selection."""
import calendar
import json
import re
from io import BytesIO

import numpy as np
import pandas as pd

from tools.dashboard_filters import selected_rows
from tools.data_analysis import get_numeric_data

FREQ = {"Daily": "D", "Weekly": "W-SUN", "Monthly": "M", "Quarterly": "Q-DEC", "Yearly": "Y"}


def candidates(df):
    found = []
    for c in df:
        s = df[c]
        if pd.api.types.is_datetime64_any_dtype(s):
            found.append(c)
        elif not pd.api.types.is_numeric_dtype(s):
            sample = s.dropna().head(100).astype(str)
            if re.search("date|time|month|day", str(c), re.I) or (
                len(sample) and sample.str.contains(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}").mean() >= .5
            ):
                found.append(c)
    return found


def parse_dates(series, day_first=False):
    if pd.api.types.is_numeric_dtype(series):
        raise ValueError("Use calendar dates rather than numeric codes.")
    raw = series.astype("string").str.strip()
    # Protect year-first dates from day/month reversal.
    iso = raw.str.match(r"^\d{4}[-/]").fillna(False)
    dates = pd.to_datetime(raw, format="mixed", errors="coerce", utc=True, dayfirst=day_first)
    if day_first and iso.any():
        dates.loc[iso] = pd.to_datetime(raw[iso], format="mixed", errors="coerce", utc=True)
    return dates.dt.tz_localize(None).dt.normalize()


def prepare(df, date, metric, day_first=False):
    dates = parse_dates(df[date], day_first)
    values = df[metric].astype(float).replace([np.inf, -np.inf], np.nan)
    rows = pd.DataFrame({"date": dates, "amount": values}).dropna().sort_values("date")
    if rows.empty:
        raise ValueError("No rows have both a valid calendar date and a finite measure.")
    return rows


def growth(values, lag):
    base = values.shift(lag)
    return (values / base.where(base > 0) - 1) * 100


def periods(rows, frequency, operation, window):
    keys = rows.date.dt.to_period(FREQ[frequency])
    if keys.max().ordinal - keys.min().ordinal > 50000:
        raise ValueError("Date span too wide. Verify the dates or choose a coarser interval.")
    index = pd.period_range(keys.min(), keys.max(), freq=FREQ[frequency])
    grouped = rows.groupby(keys).amount
    values = grouped.agg({"Sum": "sum", "Average": "mean", "Median": "median"}[operation]).reindex(index)
    out = pd.DataFrame({"Period": index.astype(str), "Value": values.to_numpy(),
                        "Rows": grouped.size().reindex(index, fill_value=0).to_numpy()})
    out["Moving average"] = out.Value.rolling(window, min_periods=window).mean()
    if frequency == "Monthly":
        out["MoM (%)"] = growth(out.Value, 1)
        out["YoY (%)"] = growth(out.Value, 12)
    elif frequency == "Quarterly":
        out["QoQ (%)"] = growth(out.Value, 1)
        out["YoY (%)"] = growth(out.Value, 4)
    return out


def seasonal_profile(monthly):
    """Compare months relative to each year's mean across complete positive years."""
    values = monthly.set_index("Period").Value
    years = values.groupby(values.index.str[:4])
    profiles = []
    for _, group in years:
        if len(group) == 12 and group.notna().all() and group.min() >= 0 and group.mean() > 0:
            profiles.append(group.to_numpy() / group.mean() * 100)
    if len(profiles) < 2:
        return pd.DataFrame()
    return pd.DataFrame({"Month": list(calendar.month_abbr)[1:],
                         "Index": np.mean(profiles, axis=0), "Years": len(profiles)})


def num(value, unit=""):
    return "N/A" if pd.isna(value) else f"{value:,.2f}{unit}"


def trend_text(view, monthly, profile, window):
    current = monthly.iloc[-1]
    facts = {"growth": f"{current.Period} compared with the previous month: {num(current['MoM (%)'], '%')}. "
                       f"Compared with the same month last year: {num(current['YoY (%)'], '%')}."}
    smooth = view["Moving average"]
    if len(smooth) > 1 and smooth.tail(2).notna().all():
        change = smooth.iloc[-1] - smooth.iloc[-2]
        facts["trend"] = (f"The trailing {window}-period average changed by {change:+,.2f} "
                          f"from {smooth.iloc[-2]:,.2f} to {smooth.iloc[-1]:,.2f}.")
    if not profile.empty:
        peak = profile.loc[profile.Index.idxmax()]
        if profile.Index.max() - profile.Index.min() > .01:
            facts["season"] = (f"{peak.Month} has the highest average seasonal index "
                               f"({peak.Index:.1f}, annual mean 100) across {int(peak.Years)} qualifying years.")
    return facts


def insight(facts, ask):
    # Let the model order verified statements without generating new figures.
    prompt = ("Rank the supplied observations for a short trend briefing. Return a JSON list "
              "of the supplied keys in priority order, no other text. " + json.dumps(facts))
    order = json.loads(ask(prompt))
    if not isinstance(order, list) or not all(isinstance(k, str) for k in order) or sorted(order) != sorted(facts):
        raise ValueError("Unexpected ranking")
    return [facts[k] for k in order]


def export(view, monthly, profile, settings):
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="xlsxwriter", engine_kwargs={"options": {
            "strings_to_formulas": False, "strings_to_urls": False}}) as writer:
        for title, table in [("Series", view), ("Monthly growth", monthly),
                             ("Seasonality", profile), ("Settings", pd.DataFrame(
                                 list(settings.items()), columns=["Setting", "Value"]))]:
            if table.empty:
                continue
            table.to_excel(writer, sheet_name=title, index=False)
            ws = writer.sheets[title]
            ws.freeze_panes(1, 1)
            ws.set_column(0, len(table.columns)-1, 25)
            if title == "Settings":
                ws.set_column(1, 1, 65)
            ws.autofilter(0, 0, len(table), len(table.columns)-1)
            for j, col in enumerate(table):
                if col in ("Value", "Moving average", "MoM (%)", "QoQ (%)", "YoY (%)", "Index") and title != "Settings":
                    fmt = '#,##0.00' + ('"%"' if "(%)" in col else '')
                    ws.set_column(j, j, 22, writer.book.add_format({"num_format": fmt}))
    return buf.getvalue()


def render_series(active, cleaned):
    import streamlit as st
    import plotly.express as px
    from tools.ui_helpers import label

    selection = st.session_state.get("dp_selection", {})
    use = st.checkbox("Use dashboard filters", disabled=not selection) and bool(selection)
    df = selected_rows(active, selection) if use else active
    if df.empty or not df.columns.is_unique:
        st.info("Choose a nonempty selection with unique column names.")
        return
    dates = candidates(df)
    metrics = list(get_numeric_data(df).columns)
    if not dates or not metrics:
        st.info("Upload a dataset with a calendar date such as order_date and a numeric measure such as sales.")
        return
    a, b, c, d = st.columns(4)
    date = a.selectbox("Date", dates, format_func=label)
    metrics.sort(key=lambda col: str(col).lower() != "sales")
    metric = b.selectbox("Measure", metrics, format_func=label)
    frequency = c.selectbox("Interval", list(FREQ), index=2)
    operation = d.selectbox("Calculation", ["Sum", "Average", "Median"])
    a, b = st.columns(2)
    window = a.slider("Trailing average in periods", 2, 30, 3)
    day_first = b.checkbox("Read ambiguous dates as day/month/year")
    try:
        rows = prepare(df, date, metric, day_first)
        view = periods(rows, frequency, operation, window)
        monthly = view if frequency == "Monthly" else periods(rows, "Monthly", operation, window)
    except (ValueError, OverflowError) as exc:
        st.warning(str(exc))
        return
    profile = seasonal_profile(monthly)
    start, end = rows.date.min().date(), rows.date.max().date()
    st.caption(f"{start} to {end} UTC · {len(rows):,} of {len(df):,} selected rows used · "
               f"{len(df)-len(rows):,} invalid date or measure rows excluded · {view.Value.isna().sum()} empty intervals.")
    if cleaned:
        st.caption("Cleaning is active. Filled values may affect growth and moving averages.")
    st.caption("Weeks run Monday to Sunday. Missing periods stay blank. Calendar periods may be incomplete.")
    if start.day != 1 or end.day != calendar.monthrange(end.year, end.month)[1]:
        st.warning("The observed date range starts or ends partway through a month. Check coverage before comparing growth.")
    quarterly = frequency == "Quarterly"
    last = (view if quarterly else monthly).iloc[-1]
    unit, change = ("quarter", "QoQ (%)") if quarterly else ("month", "MoM (%)")
    st.subheader(f"Latest calendar {unit} · {last.Period}")
    labels = [f"{operation} of {label(metric)}", f"{unit.title()} over {unit}", "Year over year"]
    for box, name, value in zip(st.columns(3), labels,
                                [num(last.Value), num(last[change], "%"), num(last["YoY (%)"], "%")]):
        box.metric(name, value)
    st.caption(f"Growth compares the preceding {unit} and the same {unit} last year. Missing or nonpositive bases show N/A.")
    if quarterly and not rows.date.max().is_quarter_end:
        st.warning("The latest quarter may be incomplete. Check coverage before interpreting growth.")
    from tools.colour_theme import palette
    st.subheader(f"{frequency} trend")
    fig = px.line(view, x="Period", y=["Value", "Moving average"],
                  color_discrete_sequence=palette()[::2],
                  labels={"value": f"{operation} of {label(metric)}", "variable": "Series"})
    fig.update_xaxes(type="category", nticks=12)
    fig.update_traces(connectgaps=False, mode="lines+markers" if len(view) < 80 else "lines")
    fig.update_layout(height=355, legend_title_text="", margin=dict(t=20))
    st.plotly_chart(fig, width="stretch")
    st.caption(f"The trailing mean requires {window} consecutive populated intervals. Each interval has equal weight.")
    facts = trend_text(view, monthly, profile, window)
    if "trend" in facts:
        st.text(facts["trend"])
    st.subheader("Monthly seasonality")
    if profile.empty:
        st.info("Requires at least two years with all 12 months populated, nonnegative monthly values and a positive annual average.")
    else:
        fig = px.bar(profile, x="Month", y="Index", text_auto=".1f", color_discrete_sequence=["#5499EF"])
        fig.add_hline(y=100, line_dash="dot")
        fig.update_layout(height=290, margin=dict(t=20))
        st.plotly_chart(fig, width="stretch")
        st.caption(f"Each year’s monthly mean is 100. The index averages relative levels across {profile.Years.iloc[0]} qualifying years. "
                   "Month length, missing days and underlying growth can affect this pattern.")
    with st.expander("Review intervals and monthly growth"):
        st.dataframe(view.round(3), hide_index=True, width="stretch")
        if frequency != "Monthly":
            st.dataframe(monthly.round(3), hide_index=True, width="stretch")
    settings = {"Date field": str(date), "Measure": str(metric), "Interval": frequency,
                "Calculation": operation, "Window": window, "Day first": day_first,
                "Cleaned": cleaned, "Dashboard filters applied": use, "Rows used": len(rows),
                "Rows excluded": len(df)-len(rows), "UTC range": f"{start} to {end}",
                "Coverage": "Periods may be incomplete. Empty periods stay blank.",
                "Growth": "Missing or nonpositive bases are excluded."}
    st.download_button("Download time-series report", export(view, monthly, profile, settings),
                       "DataPilot_Time_Series.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       on_click="ignore")
    if len(facts) > 1:
        from agents.llm_provider import LLM_PROVIDER
        with st.expander("Review observations shared with " + LLM_PROVIDER):
            st.json(facts)
        if st.button("Prioritise insights with AI"):
            from agents.analyst_agent import ask_llm
            try:
                ordered = insight(facts, ask_llm)
            except Exception:
                st.caption("AI ranking unavailable. Showing the local observations.")
                ordered = list(facts.values())
            for sentence in ordered:
                st.text(sentence)
