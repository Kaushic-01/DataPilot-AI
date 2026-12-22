"""Custom views of the current dashboard selection."""
from html import escape
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from tools.colour_theme import palette
from tools.dashboard_filters import dimension


def calculate(series, op):
    if op == "Rows":
        return len(series)
    if op == "Distinct":
        return series.nunique()
    clean = series.dropna()
    if clean.empty:
        return None
    value = getattr(clean, op.lower())()
    return value if math.isfinite(value) else None


def breakdown(df, group, field, op):
    grouped = df[field].groupby(dimension(df[group]), sort=False)
    if op == "Rows":
        values = grouped.size()
    elif op == "Distinct":
        values = grouped.nunique()
    elif op == "Sum":
        values = grouped.sum(min_count=1)
    else:
        values = getattr(grouped, op.lower())()
    values = values.replace([float("inf"), float("-inf")], float("nan"))
    return values.dropna().sort_values(ascending=False, kind="stable")


def figure(values, kind, colours):
    labels = [escape(str(x)) for x in values.index]
    args = dict(x=labels, y=values.tolist())
    if kind == "Doughnut":
        if (values < 0).any() or values.sum() <= 0:
            raise ValueError("Doughnuts need non-negative values with a positive total. Choose bars instead.")
        trace = go.Pie(labels=labels, values=args["y"], hole=.55,
                       marker_colors=colours, textinfo="percent", textposition="outside")
    else:
        if kind == "Horizontal bars":
            args = dict(x=args["y"][::-1], y=labels[::-1], orientation="h")
        trace = go.Bar(**args, marker_color=colours[0])
    fig = go.Figure(trace)
    fig.update_layout(template="plotly_white", height=340, margin=dict(t=20, b=35, l=30, r=30))
    if kind == "Horizontal bars":
        fig.update_yaxes(type="category", automargin=True)
    else:
        fig.update_xaxes(type="category", automargin=True)
    return fig


def export(title, scope, cards, charts, width, accent):
    from plotly.offline import get_plotlyjs
    parts = [f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
    <title>{escape(title)}</title><style>
    body{{font:16px system-ui;background:#f2f5fa;color:#172643;margin:4%}}
    main,section{{display:grid;gap:16px;grid-template-columns:repeat({width},minmax(0,1fr))}}
    section{{grid-template-columns:repeat(auto-fit,minmax(165px,1fr));margin:22px 0}}
    article{{background:white;padding:18px;border-radius:14px;border-top:4px solid {accent};overflow-wrap:anywhere}}
    strong{{display:block;font-size:24px;margin-top:10px}}
    @media(max-width:760px){{main{{display:block}}article{{margin-bottom:12px}}}}
    </style><h1>{escape(title)}</h1><p>{escape(scope)}</p><section>"""]
    for name, value in cards:
        parts.append(f"<article>{escape(name)}<strong>{escape(value)}</strong></article>")
    parts.append("</section><main>")
    if charts:
        parts.append("<script>" + get_plotlyjs() + "</script>")
    for i, (name, fig) in enumerate(charts):
        payload = fig.to_json().replace("<", r"\u003c")
        parts.append(f'<article>{escape(name)}<div id="p{i}"></div></article>'
                     f'<script>Plotly.newPlot("p{i}",Object.assign({payload},{{config:{{responsive:true}}}}))</script>')
    return "".join(parts) + "</main>"


def render_builder(data, cleaning):
    colours = palette()
    fields = list(data.columns)
    numeric = list(data.select_dtypes(include="number"))
    groups = [c for c in fields if c not in numeric] or fields
    groups = sorted(groups, key=lambda c: str(c).lower() not in ("category", "city", "segment", "region"))
    st.subheader("Dashboard Builder")
    st.caption("Turn off Dashboard Builder to return to the standard dashboard. Turn on Auto Dashboard for suggestions.")
    title = st.text_input("Dashboard title", "Performance overview")
    a, b, c = st.columns(3)
    n = a.selectbox("KPI cards", range(1, 6), index=2)
    count = b.selectbox("Charts", range(1, 7), index=1)
    width = c.selectbox("Charts per row", [1, 2, 3], index=1)

    def measure(key, i):
        left, right = st.columns(2)
        choices = numeric or fields
        field = left.selectbox("Measure", fields, index=fields.index(choices[i % len(choices)]), key=key+"field")
        ops = ["Rows", "Distinct"]
        if field in numeric:
            ops = ["Sum", "Mean", "Min", "Max"] + ops
        default = 1 if key.startswith("dp_card") and i >= len(choices) else 0
        op = right.selectbox("Calculation", ops, index=default, key=key+"op")
        return field, op, "Row count" if op == "Rows" else f"{op} · {field}"

    cards, charts = [], []
    with st.expander("Configure KPI cards"):
        for i in range(n):
            key = f"dp_card{i}"
            field, op, label = measure(key, i)
            name = st.text_input(f"Card {i+1} label", placeholder=label, key=key+"name")
            result = calculate(data[field], op)
            value = "—" if result is None else (f"{result:,}" if op in ("Rows", "Distinct") else f"{result:,.2f}")
            cards.append((name.strip() or label, value))
    with st.expander("Configure charts"):
        for i in range(count):
            key = f"dp_chart_builder{i}"
            st.write(f"Chart {i+1}")
            field, op, label = measure(key, 0)
            left, right = st.columns(2)
            group = left.selectbox("Group by", fields, index=fields.index(groups[i % len(groups)]), key=key+"group")
            kind = right.selectbox("Chart type", ["Columns", "Horizontal bars", "Doughnut"], index=i % 3, key=key+"type")
            values = breakdown(data, group, field, op)
            if values.empty:
                st.warning("No usable values for this chart.")
                continue
            caption = f"{label} by {group}"
            if len(values) > 20:
                caption += f" · Top 20 of {len(values):,} groups"
                if kind == "Doughnut":
                    st.warning("Choose bars or filter to at most 20 groups for a doughnut.")
                    continue
            try:
                charts.append((caption, figure(values.head(20), kind, colours[i % 4:] + colours[:i % 4])))
            except ValueError as exc:
                st.warning(str(exc))
    if len(charts) < count:
        st.warning("Some charts are omitted. Open Configure charts to review them.")
    scope = " · ".join([f"{len(data):,} rows", "Cleaned" if cleaning else "Original"] +
                       [f"{k} = {', '.join(v)}" for k, v in st.session_state.get("dp_selection", {}).items()])
    st.subheader(escape(title))
    st.text(scope)
    for col, (name, value) in zip(st.columns(n), cards):
        col.metric(escape(name), value)
    for i, (name, fig) in enumerate(charts):
        if i % width == 0:
            row = st.columns(width)
        with row[i % width]:
            st.text(name)
            st.plotly_chart(fig, theme=None, width="stretch", key=f"dp_built{i}")
    st.caption("Offline HTML includes displayed group labels, values and filters. Review before sharing.")
    st.download_button("Download dashboard (HTML)", lambda: export(title, scope, cards, charts, width, colours[0]).encode(),
                       "DataPilot_dashboard.html", "text/html", on_click="ignore")
