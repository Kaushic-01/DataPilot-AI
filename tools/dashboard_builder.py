"""Custom views of the current dashboard selection."""
from html import escape
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from tools.colour_theme import palette
from tools.advanced_charts import KINDS, advanced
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


def recommendations(data):
    """Return ordered KPI and unique chart suggestions for a schema."""
    import re

    fields = list(data.columns)
    def name(c):
        return re.sub(r"[^a-z0-9]", "", str(c).lower())

    def identifier(c):
        return name(c).endswith(("id", "key", "code", "number", "sku", "zip", "phone", "orderno", "customerno")) and name(c) not in {"paid", "unpaid", "valid", "invalid", "liquid"}

    def priority(c, order):
        return order.index(name(c)) if name(c) in order else len(order)

    metrics = ("sales", "totalsales", "netsales", "revenue", "totalrevenue", "profit",
               "totalprofit", "netprofit", "quantity", "units", "amount", "cost")
    dims = ("category", "productcategory", "city", "segment", "customersegment", "region")
    numeric = list(data.select_dtypes(include="number"))
    measures = sorted((c for c in numeric if not identifier(c) and name(c) not in
                       {"year", "month", "day", "quarter"}), key=lambda c: priority(c, metrics))
    groups = sorted((c for c in fields if not identifier(c) and c not in measures),
                    key=lambda c: priority(c, dims))
    customers = [c for c in fields if name(c) in ("customerid", "clientid", "custid", "customerkey", "customerno")]
    totals = [(c, "Mean" if name(c).endswith(("margin", "rate", "price", "pct", "percent")) else "Sum")
              for c in measures]
    distinct = [(c, "Distinct") for c in customers]
    rows = [(fields[0], "Rows")]
    cards = totals[:2] + distinct + totals[2:] + [(c, "Mean") for c in measures] + rows
    cards += [(c, "Distinct") for c in fields]
    cards = list(dict.fromkeys(cards))[:5]

    groups = groups or [c for c in fields if identifier(c)] or fields
    charts = []
    for choices in (totals, distinct, rows, [(c, "Mean") for c in measures]):
        for offset in range(len(choices)):
            for i, group in enumerate(groups):
                field, op = choices[(i + offset) % len(choices)]
                spec = (field, op, group)
                if spec not in charts and (field != group or op == "Rows"):
                    charts.append(spec)
                if len(charts) == 6:
                    return cards, charts
    return cards, charts


def render_builder(data, cleaning):
    colours = palette()
    fields = list(data.columns)
    numeric = list(data.select_dtypes(include="number"))
    kpis, specs = recommendations(data)
    st.subheader("Dashboard Builder")
    st.caption("Turn off Dashboard Builder to return to the standard dashboard. Turn on Auto Dashboard for suggestions.")
    from tools.dashboard_prompt import prompt_panel, margin
    requested, plots, layout = prompt_panel(data)
    prefix = f"view{st.session_state.dp_view_revision}_"
    from tools.dashboard_library import manager
    slot = st.container()
    revision, saved = st.session_state.get("dp_loaded_layout", (None, None))
    if revision != st.session_state.dp_view_revision:
        saved = None
    if saved:
        requested = [tuple(x[:2]) for x in saved["cards"]]
        plots = [tuple(x) for x in saved["charts"]]
        layout = saved["width"]
    if requested:
        kpis = (requested + [x for x in kpis if x not in requested])[:5]
    if plots:
        specs = ([x[:3] for x in plots] + [x for x in specs if x not in [p[:3] for p in plots]])[:6]
    title = st.text_input("Dashboard title", saved["title"] if saved else "Performance overview", key=prefix+"title", max_chars=512)
    a, b, c = st.columns(3)
    n = a.selectbox("KPI cards", range(1, len(kpis)+1), index=len(requested)-1 if requested else min(2, len(kpis)-1), key=prefix+"dp_layout_cards")
    count = b.selectbox("Charts", range(1, len(specs)+1), index=len(plots)-1 if plots else min(1, len(specs)-1), key=prefix+"dp_layout_charts")
    width = c.selectbox("Charts per row", [1, 2, 3], index=layout-1, key=prefix+"dp_layout_width")

    def measure(key, suggestion, kind=None):
        left, right = st.columns(2)
        suggested, calculation = suggestion[:2]
        field = left.selectbox("X measure" if kind == "Scatter" else "Measure", fields, index=fields.index(suggested), key=key+"field")
        if kind in ("Scatter", "Box plot"):
            right.caption("Uses individual observations.")
            return field, "Sum", str(field)
        ops = ["Rows", "Distinct"]
        if field in numeric:
            ops = ["Sum", "Mean", "Min", "Max"] + ops
        if field == suggested and calculation == "Margin":
            ops.append("Margin")
        default = ops.index(calculation) if field == suggested else 0
        op = right.selectbox("Calculation", ops, index=default, key=key+"op")
        if op == "Margin":
            return field, op, "Profit margin"
        return field, op, "Row count" if op == "Rows" else f"{op} · {field}"

    cards, charts = [], []
    config = dict(version=1, title=title, width=width, cards=[], charts=[])
    with st.expander("Configure KPI cards"):
        for i in range(n):
            key = prefix + f"dp_card{i}"
            field, op, label = measure(key, kpis[i])
            initial = saved["cards"][i][2] if saved and i < len(saved["cards"]) else ""
            name = st.text_input(f"Card {i+1} label", initial, placeholder=label, key=key+"name", max_chars=512)
            config["cards"].append([str(field), op, name])
            result = margin(data) if op == "Margin" else calculate(data[field], op)
            value = "—" if result is None else (f"{result:,}" if op in ("Rows", "Distinct") else f"{result:,.2f}")
            if op == "Margin" and result is not None:
                value += "%"
            cards.append((name.strip() or label, value))
    with st.expander("Configure charts"):
        for i in range(count):
            key = prefix + f"dp_chart_builder{i}"
            st.write(f"Chart {i+1}")
            initial_kind = plots[i][3] if i < len(plots) else KINDS[i % 2]
            kind = st.selectbox("Chart type", KINDS, index=KINDS.index(initial_kind), key=key+"type")
            field, op, label = measure(key, specs[i], kind)
            axis = {"Scatter": "Y measure", "Line": "Date or number", "Area": "Date or number"}.get(kind, "Group by")
            group = st.selectbox(axis, fields, index=fields.index(specs[i][2]), key=key+"group")
            entry = [str(field), op, str(group), kind]
            second = None
            if kind == "Heatmap":
                default = plots[i][4] if i < len(plots) and len(plots[i]) == 5 else next(
                    (c for c in fields if c != group and c not in numeric), fields[0])
                second = st.selectbox("Second grouping", fields, index=fields.index(default), key=key+"other")
                entry.append(str(second))
            config["charts"].append(entry)
            if kind in KINDS[3:]:
                config["version"] = 2
                try:
                    charts.append(advanced(data, field, op, group, kind, colours[i % 4:] + colours[:i % 4], second))
                except ValueError as exc:
                    st.warning(str(exc))
                continue
            values = breakdown(data, group, field, op)
            if values.empty:
                st.warning("No usable values for this chart.")
                continue
            caption = f"{label} by {group}"
            if requested or plots:
                ties = int(values.eq(values.iloc[0]).sum())
                leader = str(values.index[0]) if ties == 1 else f"{ties} tied groups"
                caption += f" · Highest value for {leader} ({values.iloc[0]:,.2f})"
            if len(values) > 20:
                caption += f" · Top 20 of {len(values):,} groups"
                if kind == "Doughnut":
                    st.warning("Choose bars or filter to at most 20 groups for a doughnut.")
                    continue
            try:
                charts.append((caption, figure(values.head(20), kind, colours[i % 4:] + colours[:i % 4])))
            except ValueError as exc:
                st.warning(str(exc))
    with slot:
        manager(data, config)
    if saved:
        st.caption(f"Loaded layout · Displaying {len(cards)} KPI cards and {len(charts)} charts.")
    elif requested or plots:
        st.caption(f"Prompt requested {len(requested)} KPI cards and {len(plots)} charts. "
                   f"Displaying {len(cards)} KPI cards and {len(charts)} charts.")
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
            st.plotly_chart(fig, theme=None, width="stretch", key=prefix+f"dp_built{i}")
    if any(c[3] == "Scatter" for c in config["charts"]):
        st.warning("Scatter charts include individual numeric pairs in the HTML download. Review before sharing.")
    st.caption("Offline HTML includes displayed group labels, values and filters. Review before sharing.")
    st.download_button("Download dashboard (HTML)", lambda: export(title, scope, cards, charts, width, colours[0]).encode(),
                       "DataPilot_dashboard.html", "text/html", on_click="ignore")
    from tools.dashboard_executive import executive_panel
    executive_panel(data, title, scope, cards, charts, colours[0], count)
