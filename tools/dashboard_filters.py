"""Interactive dashboard filters for DataPilot AI."""

import pandas as pd
import streamlit as st

from tools.ui_helpers import label


# Identify suitable filter columns
def get_filter_columns(df):

    priority = [
        "category",
        "region",
        "city",
        "state",
        "country",
        "segment",
        "department",
        "product",
        "customer_name",
        "customer_id"
    ]

    candidates = []

    for col in df.columns:

        name = str(col).strip().lower().replace(" ", "_")

        series = df[col]

        if not isinstance(series, pd.Series):
            continue

        unique_count = series.nunique(dropna=False)

        if unique_count < 2 or unique_count > 200:
            continue

        if name in priority:
            candidates.append(col)

        elif (
            pd.api.types.is_string_dtype(series)
            or isinstance(series.dtype, pd.CategoricalDtype)
            or pd.api.types.is_bool_dtype(series)
        ):
            candidates.append(col)

    def sort_order(col):

        name = str(col).strip().lower().replace(" ", "_")

        if name in priority:
            return priority.index(name)

        return len(priority)

    candidates.sort(key=sort_order)

    return candidates


def clear_selection():
    state = st.session_state
    state.dp_selection = {}
    state.exports = {}
    state.pop("dp_summary", None)
    for k in list(state.keys()):
        if str(k).startswith("dp_filter_"):
            del state[k]


def dimension(series):
    values = series.astype("string").str.strip().replace("", pd.NA)
    missing = "(Missing)"
    existing = set(values.dropna())
    while missing in existing:
        missing += "*"
    return values.fillna(missing)


def selected_rows(df, selection):
    if not selection:
        return df
    mask = pd.Series(True, index=df.index)
    for col, choices in selection.items():
        if col not in df:
            return df.iloc[:0]
        mask &= dimension(df[col]).isin(choices)
    return df.iloc[mask.to_numpy(dtype=bool)]


def render_dashboard_filters(df):
    state = st.session_state
    cols = get_filter_columns(df)
    if not cols or df.empty:
        clear_selection()
        return df
    previous = state.get("dp_selection", {})
    selection = {}
    with st.expander("Dashboard filters", expanded=False, icon=":material/filter_alt:"):
        hint, reset = st.columns([3, 1], vertical_alignment="center")
        hint.caption("Selections also carry over to Report centre.")
        reset.button("Reset filters", on_click=clear_selection, width="stretch")
        for i, col in enumerate(cols):
            if i % 4 == 0:
                boxes = st.columns(min(4, len(cols) - i))
            options = sorted(dimension(df[col]).unique().tolist(), key=str.casefold)
            key = f"dp_filter_{i}"
            if key not in state:
                state[key] = previous.get(col, [])
            values = boxes[i % 4].multiselect(label(col), options, key=key, placeholder="All")
            if values:
                selection[col] = list(values)
    if previous != selection:
        state.exports = {}
        state.pop("dp_summary", None)
    state.dp_selection = selection
    filtered = selected_rows(df, selection)
    count = len(selection)
    if count:
        st.info(f"Showing {len(filtered):,} of {len(df):,} records ({len(filtered)/len(df):.1%})"
                f" · {count} active filter{'s' if count != 1 else ''}")
        st.text("  ·  ".join(f"{label(k)} — {', '.join(v[:3])}" +
                            (f" (+{len(v)-3})" if len(v)>3 else "")
                            for k, v in selection.items()))
    else:
        st.caption(f"Showing all {len(df):,} available records.")
    return filtered
