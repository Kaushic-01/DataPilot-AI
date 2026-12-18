"""Interactive dashboard filters for DataPilot AI."""

import hashlib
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


# Clear dashboard filters
def reset_dashboard_filters():

    for key in list(st.session_state.keys()):

        if str(key).startswith("dp_filter_"):
            del st.session_state[key]


# Render interactive filters
def render_dashboard_filters(df):

    filter_columns = get_filter_columns(df)

    if not filter_columns or df.empty:
        return df

    source = str(st.session_state.get("source_id", ""))
    recipe = str(st.session_state.get("recipe", {}))

    signature = hashlib.sha256(
        (source + recipe).encode()
    ).hexdigest()[:16]

    if st.session_state.get("dp_dashboard_signature") != signature:

        reset_dashboard_filters()

        st.session_state.dp_dashboard_signature = signature

    filtered = df.copy()

    with st.container(border=True):

        header, reset = st.columns([4, 1])

        with header:
            st.subheader("Dashboard filters")

        with reset:
            st.button(
                "Reset filters",
                key="dp_reset_filters",
                on_click=reset_dashboard_filters,
                width="stretch"
            )

        st.caption(
            "Select one or more values to update "
            "dashboard metrics, charts and insights."
        )

        active_filters = 0

        for start in range(0, len(filter_columns), 4):

            current_columns = filter_columns[start:start + 4]

            boxes = st.columns(4)

            for index, (box, col) in enumerate(
                zip(boxes, current_columns),
                start=start
            ):

                values = (
                    df[col]
                    .astype("string")
                    .str.strip()
                    .replace("", pd.NA)
                )

                missing_label = "(Missing)"

                existing = set(values.dropna().tolist())

                while missing_label in existing:
                    missing_label += "*"

                values = values.fillna(missing_label)

                options = sorted(
                    values.unique().tolist(),
                    key=str.casefold
                )

                with box:

                    selected = st.multiselect(
                        label(col),
                        options=options,
                        default=[],
                        placeholder="All",
                        key=f"dp_filter_{signature}_{index}"
                    )

                if selected:

                    active_filters += 1

                    filtered = filtered.loc[
                        values.loc[filtered.index].isin(selected)
                    ] if df.index.is_unique else filtered

        # Handle duplicate dataframe indexes safely
        if not df.index.is_unique:

            mask = pd.Series(True, index=df.index)

            for index, col in enumerate(filter_columns):

                selected = st.session_state.get(
                    f"dp_filter_{signature}_{index}", []
                )

                if selected:

                    values = (
                        df[col]
                        .astype("string")
                        .str.strip()
                        .replace("", pd.NA)
                    )

                    missing_label = "(Missing)"

                    existing = set(values.dropna().tolist())

                    while missing_label in existing:
                        missing_label += "*"

                    mask &= values.fillna(
                        missing_label
                    ).isin(selected)

            filtered = df.loc[mask].copy()

        if active_filters:

            percentage = len(filtered) / len(df) * 100

            st.info(
                f"Showing {len(filtered):,} of {len(df):,} records "
                f"({percentage:.1f}%) · "
                f"{active_filters} active "
                f"{'filter' if active_filters == 1 else 'filters'}"
            )

        else:

            st.caption(
                f"Showing all {len(df):,} available records."
            )

    return filtered