"""Portable dashboard layouts. Only explicit settings enter the JSON file."""
import json

import streamlit as st

from tools.advanced_charts import KINDS
from tools.dashboard_prompt import margin_fields, norm, parse


TEMPLATES = {
    "Sales overview": "total sales, average sales, maximum sales, sales by category, horizontal bars for sales by city",
    "Profitability": "total sales, total profit, profit margin, profit by category, horizontal bars for profit by city",
    "Customers": "unique customers, average sales, total profit, sales by city, doughnut of sales by category",
    "Retail comparisons": "total sales, total profit, scatter of sales vs profit, heatmap of sales by city and category, treemap of sales by category, box plot of profit by city",
}
LIMIT = 65536


def encode(config):
    return json.dumps(config, indent=2, ensure_ascii=False).encode("utf-8")


def decode(raw, data):
    if len(raw) > LIMIT:
        raise ValueError("Choose a configuration under 64 KiB.")
    try:
        cfg = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise ValueError("Invalid JSON. Choose a DataPilot layout file.") from None

    def require(condition):
        if not condition:
            raise ValueError("Unsupported dashboard format. Export a compatible layout from DataPilot.")

    def text(value):
        require(isinstance(value, str) and len(value) <= 512)
        try:
            value.encode("utf-8")
        except UnicodeError:
            require(False)

    require(isinstance(cfg, dict) and set(cfg) == {"version", "title", "cards", "charts", "width"})
    require(type(cfg["version"]) is int and cfg["version"] in (1, 2))
    require(type(cfg["width"]) is int and 1 <= cfg["width"] <= 3)
    text(cfg["title"])
    numeric = set(data.select_dtypes(include="number"))

    def column(name):
        text(name)
        found = [c for c in data if norm(c) == norm(name)]
        if name in data and data.columns.is_unique:
            return name
        if len(found) != 1:
            raise ValueError(f"Missing or ambiguous column: {name}")
        return found[0]

    for kind, maximum, length in (("cards", 5, 3), ("charts", 6, 4)):
        entries = cfg[kind]
        require(isinstance(entries, list) and 1 <= len(entries) <= maximum)
        for entry in entries:
            require(isinstance(entry, list) and len(entry) in (length, length + 1))
            if kind == "cards":
                require(len(entry) == 3)
            entry[0] = column(entry[0])
            field, op = entry[:2]
            require(op in ("Sum", "Mean", "Min", "Max", "Distinct", "Rows", "Margin"))
            if op not in ("Distinct", "Rows") and field not in numeric:
                raise ValueError(f"Expected a numeric column for {op}: {field}")
            if op == "Margin":
                require(kind == "cards" and field == margin_fields(data)[0])
            if kind == "cards":
                text(entry[2])
            else:
                entry[2] = column(entry[2])
                chart = entry[3]
                require(chart in (KINDS if cfg["version"] == 2 else KINDS[:3]))
                require(len(entry) == (5 if chart == "Heatmap" else 4))
                if chart == "Heatmap":
                    entry[4] = column(entry[4])
                    require(entry[4] != entry[2])
                if chart in ("Scatter", "Box plot", "Waterfall"):
                    require(op == "Sum" and field in numeric)
                if chart == "Scatter":
                    require(entry[2] in numeric and field != entry[2])
    return cfg


def template(name, data):
    cards, charts, width = parse(data, TEMPLATES[name])
    return dict(version=2 if any(x[3] in KINDS[3:] for x in charts) else 1, title=name, width=width, cards=[[c, op, ""] for c, op in cards],
                charts=[list(x) for x in charts])


def manage(store, action, name, target="", raw=None):
    target = target.strip()
    if action != "Save" and name not in store:
        raise ValueError("Select a saved layout.")
    if action == "Delete":
        del store[name]
        return
    if not target or len(target) > 80 or target in store:
        raise ValueError("Choose a new, unused name of 1–80 characters.")
    if len(store) >= 30 and action != "Rename":
        raise ValueError("Session limit reached. Download and remove a layout first.")
    store[target] = raw if action == "Save" else store[name]
    if action == "Rename":
        del store[name]


def manager(data, current):
    state = st.session_state
    store = state.setdefault("dp_saved_layouts", {})

    def load(raw):
        layout = decode(raw, data)
        state.pop("dp_plan", None)
        state.dp_view_revision += 1
        state.dp_loaded_layout = (state.dp_view_revision, layout)
        st.rerun()

    with st.expander("Dashboard manager"):
        st.caption("Save keeps a copy in this session. Download JSON for future visits. "
                   "Layouts include column names, title and labels. They reuse the current filters, data and theme.")
        if "dp_layout_notice" in state:
            st.success(state.pop("dp_layout_notice"))
        try:
            choice = st.selectbox("Starter template", list(TEMPLATES))
            st.caption(TEMPLATES[choice])
            if st.button("Apply template"):
                load(encode(template(choice, data)))
            raw = encode(current)
            name = st.text_input("Save current layout as", max_chars=80)
            if st.button("Save dashboard"):
                decode(raw, data)
                manage(store, "Save", "", name, raw)
                state.dp_layout_notice = "Saved in this session."
                st.rerun()
            st.download_button("Download current layout (JSON)", raw, "DataPilot_layout.json",
                               "application/json", on_click="ignore")
            uploaded = st.file_uploader("Import layout (JSON)", type=["json"], key="dp_import_layout")
            if uploaded is not None and st.button("Load imported layout"):
                if uploaded.size > LIMIT:
                    raise ValueError("Choose a configuration under 64 KiB.")
                load(uploaded.getvalue())
            if store:
                selected = st.selectbox("Saved dashboards", list(store))
                if st.button("Load saved dashboard"):
                    load(store[selected])
                target = st.text_input("New name for rename or duplicate", max_chars=80)
                a, b = st.columns(2)
                for area, action in [(a, "Rename"), (b, "Duplicate")]:
                    if area.button(action):
                        manage(store, action, selected, target)
                        state.dp_layout_notice = "Saved dashboards updated."
                        st.rerun()
                if st.checkbox("Confirm removal of selected layout", key="dp_confirm_"+selected):
                    if st.button("Delete selected layout"):
                        manage(store, "Delete", selected)
                        state.dp_layout_notice = "Removed from this session."
                        st.rerun()
        except ValueError as exc:
            st.warning(str(exc))
