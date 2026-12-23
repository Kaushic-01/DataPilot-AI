"""Monthly sum forecasts with expanding-window, multi-step validation."""
from io import BytesIO

import numpy as np
import pandas as pd

from agents.time_series import candidates, prepare
from tools.dashboard_filters import selected_rows
from tools.data_analysis import get_numeric_data

MODELS = ["Naive", "Seasonal naive", "Damped Holt", "Random Forest"]
MIN_TRAIN = 24
MIN_ORIGINS = 8
BAND_NOTE = ("Bands use the 80th percentile of absolute validation errors at each lead. "
             "Overlapping windows and model selection limit reliability. Future coverage is not guaranteed.")


def monthly(rows, skip_first=False, skip_last=False):
    dates = rows.date.dt.to_period("M")
    totals = rows.groupby(dates).amount.sum().sort_index()
    if totals.empty:
        raise ValueError("No dated amounts available.")
    idx = pd.period_range(totals.index.min(), totals.index.max(), freq="M")
    return totals.reindex(idx).iloc[int(skip_first): -1 if skip_last else None]


def holt(y, horizon):
    # Fixed level, trend and damping parameters keep short histories reproducible.
    level, trend = y[0], 0.0
    alpha, beta, phi = .35, .1, .9
    for point in y[1:]:
        prev = level
        level = alpha * point + (1-alpha) * (prev + phi * trend)
        trend = beta * (level-prev) + (1-beta) * phi * trend
    return level + trend * np.cumsum(phi ** np.arange(1, horizon+1))


def features(history, i):
    return [history[i-1], history[i-2], history[i-3], history[i-12],
            np.mean(history[i-3:i]), np.mean(history[i-12:i]),
            np.sin(2*np.pi*i/12), np.cos(2*np.pi*i/12)]


def predict(y, horizon):
    from sklearn.ensemble import RandomForestRegressor
    x = [features(y, i) for i in range(12, len(y))]
    forest = RandomForestRegressor(n_estimators=64, random_state=42, n_jobs=1)
    forest.fit(x, y[12:])
    path = list(y)
    for _ in range(horizon):
        path.append(forest.predict([features(path, len(path))])[0])
    return dict(zip(MODELS, [np.repeat(y[-1], horizon), y[-12:][:horizon],
                             holt(y, horizon), np.array(path[-horizon:])]))


def scores(actual, estimate):
    actual = np.asarray(actual, dtype=float)
    errors = np.asarray(estimate) - actual
    valid = actual != 0
    mape = np.abs(errors[valid] / actual[valid]).mean() * 100 if valid.any() else np.nan
    denominator = np.abs(actual).sum()
    return {"MAE": np.abs(errors).mean(), "RMSE": np.sqrt(np.mean(errors**2)),
            "MAPE (%)": mape, "MAPE count": int(valid.sum()),
            "WAPE (%)": 100*np.abs(errors).sum()/denominator if denominator else np.nan}


def required_months(horizon):
    return MIN_TRAIN + horizon + MIN_ORIGINS - 1


def lead_errors(results):
    winner = results["Model comparison"].Model.iloc[0]
    return pd.DataFrame([
        {"Months ahead": lead, "Windows": len(group), **scores(group.Actual, group[winner]),
         "Bias": (group[winner] - group.Actual).mean()}
        for lead, group in results["Validation"].groupby("Lead")
    ])


def evaluate(series, horizon):
    if not 1 <= horizon <= 12:
        raise ValueError("Choose a horizon from 1 to 12 months.")
    y = series.to_numpy(dtype=float)
    if not len(y) or not isinstance(series.index, pd.PeriodIndex) or not series.index.equals(
            pd.period_range(series.index[0], periods=len(y), freq="M")):
        raise ValueError("Provide consecutive monthly totals.")
    if not np.isfinite(y).all():
        raise ValueError("Missing or invalid monthly totals. Review gaps or filters before forecasting.")
    minimum = required_months(horizon)
    if len(y) < minimum:
        raise ValueError(f"Need {minimum} months for this horizon. You have {len(y)}. "
                         "Use more history or a shorter horizon.")
    stop = len(y)-horizon+1
    records = []
    for cut in range(max(MIN_TRAIN, stop-12), stop):
        estimates = predict(y[:cut], horizon)
        for lead in range(horizon):
            records.append({"Through": str(series.index[cut-1]), "Target": str(series.index[cut+lead]),
                            "Lead": lead+1, "Actual": y[cut+lead],
                            **{name: values[lead] for name, values in estimates.items()}})
    backtest = pd.DataFrame(records)
    ranking = pd.DataFrame([{"Model": name, **scores(backtest.Actual, backtest[name])}
                            for name in MODELS]).sort_values("MAE", kind="stable", ignore_index=True)
    winner = ranking.Model.iloc[0]
    residual = (backtest.Actual - backtest[winner]).abs()
    width = residual.groupby(backtest.Lead).quantile(.80, interpolation="higher").to_numpy()
    future = pd.period_range(series.index[-1]+1, periods=horizon, freq="M")
    fitted = predict(y, horizon)
    point = fitted[winner]
    forecast = pd.DataFrame({"Month": future.astype(str), "Forecast": point,
                             "Lower": point-width, "Upper": point+width})
    return {"Forecast": forecast, "Model comparison": ranking, "Validation": backtest,
            "History": pd.DataFrame({"Month": series.index.astype(str), "Actual": y}),
            "All forecasts": pd.DataFrame({"Month": future.astype(str), **fitted})}


def workbook(results, settings):
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="xlsxwriter", engine_kwargs={"options": {
            "strings_to_formulas": False, "strings_to_urls": False}}) as writer:
        book = writer.book
        heading = book.add_format({"bold": True, "bg_color": "#17365D", "font_color": "white"})
        amount = book.add_format({"num_format": "#,##0.00"})
        note = book.add_format({"text_wrap": True, "valign": "vcenter"})
        info = pd.DataFrame(list(settings.items()), columns=["Setting", "Value"])
        for name, t in {**results, "Settings": info}.items():
            t.to_excel(writer, sheet_name=name, index=False)
            ws = writer.sheets[name]
            ws.freeze_panes(1, 1)
            ws.hide_gridlines(2)
            ws.autofilter(0, 0, len(t), len(t.columns)-1)
            for i, key in enumerate(t):
                ws.write(0, i, key, heading)
                fmt = amount if t[key].dtype.kind == "f" else None
                ws.set_column(i, i, 21, fmt)
            if name == "Settings":
                ws.set_column(0, 0, 26)
                ws.set_column(1, 1, 74, note)
                ws.set_default_row(46)
        chart = book.add_chart({"type": "line"})
        for i, color in enumerate(["#007F86", "#96A5B8", "#96A5B8"], 1):
            chart.add_series({"name": ["Forecast", 0, i], "categories": ["Forecast", 1, 0, len(results["Forecast"]), 0],
                              "values": ["Forecast", 1, i, len(results["Forecast"]), i],
                              "marker": {"type": "circle", "size": 5}, "line": {"color": color}})
        chart.set_title({"name": "Monthly forecast and historical error bands"})
        writer.sheets["Forecast"].insert_chart("F2", chart)
    return buf.getvalue()


def figure(results, colours=("#007F86", "#659BE5", "#EFA845")):
    import plotly.graph_objects as go
    history, future = results["History"], results["Forecast"]
    fig = go.Figure()
    for column in ["Upper", "Lower"]:
        fig.add_scatter(x=future.Month, y=future[column], name=column, mode="lines+markers",
                        line=dict(color=colours[1], width=1, dash="dot"),
                        fill="tonexty" if column == "Lower" else None,
                        fillcolor="rgba(84,153,239,0.18)")
    fig.add_scatter(x=history.Month, y=history.Actual, name="Actual", line_color=colours[0])
    fig.add_scatter(x=[history.Month.iloc[-1], *future.Month],
                    y=[history.Actual.iloc[-1], *future.Forecast], name="Forecast",
                    mode="lines+markers", line=dict(color=colours[2], dash="dash"))
    fig.update_xaxes(type="date", tickformat="%b %Y")
    fig.update_layout(height=410, hovermode="x unified", margin=dict(t=15),
                      legend=dict(orientation="h", y=-.2))
    return fig


def render_forecast(active, cleaned):
    import streamlit as st
    from tools.ui_helpers import label

    st.caption("Compare four models on earlier months and forecast monthly totals after the last included month.")
    selection = st.session_state.get("dp_selection", {})
    filtered = st.checkbox("Use dashboard filters", disabled=not selection) and bool(selection)
    df = selected_rows(active, selection) if filtered else active
    if df.empty or not df.columns.is_unique:
        st.info("Choose a nonempty selection with unique column names.")
        return
    dates = candidates(df)
    metrics = list(get_numeric_data(df).columns)
    if not dates or not metrics:
        st.info("Upload dated records with a numeric measure such as sales.")
        return
    metrics.sort(key=lambda c: str(c).strip().lower() != "sales")
    a, b, c = st.columns(3)
    date = a.selectbox("Date", dates, format_func=label)
    metric = b.selectbox("Monthly sum of", metrics, format_func=label)
    horizon = c.slider("Months ahead", 1, 12, 6)
    day_first = st.checkbox("Read ambiguous dates as day/month/year")
    try:
        rows = prepare(df, date, metric, day_first)
        first, last = rows.date.min(), rows.date.max()
        st.caption(f"{first.date()} to {last.date()} UTC · {len(df)-len(rows):,} rows with missing or invalid dates or values excluded.")
        if cleaned:
            st.warning("Cleaning can use later observations to fill earlier gaps. For validation, use original data with complete values.")
        if not first.is_month_start or not last.is_month_end or len(rows) < len(df):
            st.warning("Monthly totals may be incomplete. Review the source coverage and omit partial months.")
        a, b = st.columns(2)
        skip_first = a.checkbox("Omit first month", value=not first.is_month_start)
        skip_last = b.checkbox("Omit last month", value=not last.is_month_end)
        series = monthly(rows, skip_first, skip_last)
        if series.empty:
            st.info("No months remain after exclusions.")
            return
        st.caption(f"Using {len(series)} calendar months through {series.index[-1]}. "
                   "Check for missing days. Missing months are never filled with zero.")
        gaps = series.index[~np.isfinite(series.to_numpy(dtype=float))]
        if len(gaps):
            st.warning(f"{len(gaps)} missing or invalid months. First gaps include " +
                       ", ".join(map(str, gaps[:6])) + ". Check the source or filters.")
            return
        needed = required_months(horizon)
        if len(series) < needed:
            maximum = len(series) - required_months(1) + 1
            advice = (f"Reduce Months ahead to {maximum} or less." if maximum > 0 else
                      f"Use at least {required_months(1)} consecutive months for a one-month forecast.")
            st.info(f"A {horizon}-month forecast needs {needed} months. You have {len(series)}. " + advice)
            return
        st.caption(f"History check passed · {needed} months required for this horizon.")
        key = (tuple(series.index.astype(str)), tuple(series.values), horizon, str(date), str(metric), cleaned, filtered)
        if st.button("Compare models and forecast", type="primary"):
            with st.spinner("Testing forecasts against later months"):
                st.session_state.forecast_run = (key, evaluate(series, horizon))
    except ValueError as exc:
        st.warning(str(exc))
        return
    saved = st.session_state.get("forecast_run")
    if saved is None or saved[0] != key:
        return
    result = saved[1]
    best = result["Model comparison"].iloc[0]
    future = result["Forecast"]
    a, b, c = st.columns(3)
    a.metric("Lowest validation MAE", best.Model)
    b.metric(f"Forecast · {future.Month.iloc[0]}", f"{future.Forecast.iloc[0]:,.2f}")
    c.metric("Validation MAE", f"{best.MAE:,.2f}")
    from tools.colour_theme import palette
    st.plotly_chart(figure(result, palette()), width="stretch")
    baseline = result["History"].Actual.iloc[-horizon:].sum()
    total = future.Forecast.sum()
    st.text(f"Forecast total for {future.Month.iloc[0]} through {future.Month.iloc[-1]} is {total:,.2f}. "
            f"The previous {horizon} months totalled {baseline:,.2f} (difference {total-baseline:+,.2f}).")
    st.caption("Adjacent periods can have different seasonal patterns. The difference is a projection.")
    st.caption(BAND_NOTE + " Values are unconstrained and can be negative.")
    st.dataframe(future.round(2), hide_index=True, width="stretch")
    st.subheader("Model comparison")
    origins = result["Validation"].Through.nunique()
    st.write(f"Each model predicted {horizon} months from each of {origins} historical cutoffs. "
             "The lowest mean absolute error wins. The selected model is refitted with all included months.")
    st.dataframe(result["Model comparison"].round(2), hide_index=True, width="stretch")
    st.caption("MAE is the average absolute error. RMSE gives larger errors more weight. WAPE divides absolute "
               "errors by total absolute actuals and is blank for a zero denominator. These are model selection scores.")
    st.caption("MAPE averages absolute percentage errors for nonzero actuals only. MAPE count shows how many predictions qualify. Small actuals can inflate MAPE.")
    diagnostics = lead_errors(result)
    st.subheader("Accuracy by months ahead")
    st.caption("Each row evaluates the selected model at one forecast distance. Positive bias means overprediction on average.")
    st.dataframe(diagnostics.round(2), hide_index=True, width="stretch")
    with st.expander("Review backtests and assumptions"):
        import plotly.graph_objects as go
        lead = st.selectbox("Months ahead to inspect", range(1, horizon + 1))
        back = result["Validation"]
        sample = back[back.Lead == lead]
        plot = go.Figure()
        for column, colour in zip(["Actual", best.Model], palette()):
            plot.add_scatter(x=sample.Target, y=sample[column], name=column,
                             mode="lines+markers", line_color=colour)
        plot.update_layout(height=320, hovermode="x unified", xaxis_title="Validation month")
        st.plotly_chart(plot, width="stretch")
        st.write("Training starts with at least 24 months. The naive model repeats the last total. "
                 "Seasonal naive repeats the same month last year. Damped Holt smooths level and trend. "
                 "Random Forest uses lagged values, rolling means and month cycles, feeding predictions into later steps.")
        st.dataframe(result["Validation"].round(2), hide_index=True, width="stretch")
    settings = {"Measure": str(metric), "Date field": str(date), "Horizon": horizon,
                "Training through": str(series.index[-1]), "Winner": best.Model, "Selection": "Lowest rolling MAE",
                "Cutoffs": origins, "Cleaned": cleaned, "Dashboard filters used": filtered,
                "First month omitted": skip_first, "Last month omitted": skip_last, "Uncertainty": BAND_NOTE}
    settings["Error by lead"] = "Selected model. Bias = forecast minus actual. MAPE excludes zeros."
    st.download_button("Download forecast workbook", workbook({**result, "Error by lead": diagnostics}, settings),
                       "DataPilot_Forecast.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       on_click="ignore")
