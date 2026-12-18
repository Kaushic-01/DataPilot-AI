"""DataPilot AI quality checks for a dashboard selection and two full frames."""
import pandas as pd


def quality_metrics(frame):
    rows, cols = frame.shape
    if not rows or not cols:
        raise ValueError("A quality score needs at least one row and one column.")
    counts = frame.isna().sum()
    missing = int(counts.sum())
    duplicates = int(frame.duplicated().sum())
    completeness = 100 * (1 - missing / frame.size)
    uniqueness = 100 * (1 - duplicates / rows)
    return {
        "Rows": rows, "Columns": cols, "Missing cells": missing,
        "Duplicate rows": duplicates, "Completeness": completeness,
        "Row uniqueness": uniqueness,
        "Score": 0.6 * completeness + 0.4 * uniqueness,
    }, counts


def render_quality(data, original, active, cleaning):
    import streamlit as st

    st.subheader("Data quality")
    if data.empty:
        st.info("No rows to assess.")
        return
    q, counts = quality_metrics(data)
    st.metric("Quality score", f"{q['Score']:.2f} / 100")
    st.caption(f"Current selection · {len(data):,} of {len(active):,} active rows")
    for key in ("Completeness", "Row uniqueness"):
        st.progress(q[key] / 100, text=f"{key} · {q[key]:.2f}%")
    st.write(f"Missing cells · **{q['Missing cells']:,}**  \n"
             f"Duplicate rows · **{q['Duplicate rows']:,}**")
    if q["Missing cells"]:
        st.warning("Review affected columns before filling gaps. Check missing IDs against the source.")
    if q["Duplicate rows"]:
        st.warning("Check whether repeated rows represent separate transactions before removing them.")
    if not (q["Missing cells"] or q["Duplicate rows"]):
        st.success("No missing cells or repeated rows in this selection.")
    st.caption("These checks cannot verify accuracy. Filled or estimated values count as populated.")
    with st.expander("Column completeness"):
        detail = pd.DataFrame({
            "Column": [str(c) for c in counts.index],
            "Missing": counts.to_numpy(),
            "Filled": (100 * (1 - counts / len(data))).to_numpy(),
        }).sort_values("Missing", ascending=False, kind="stable")
        st.dataframe(detail, hide_index=True, width="stretch",
                     column_config={"Filled": st.column_config.NumberColumn(format="%.2f%%")})
    with st.expander("How the score works"):
        st.write("60% of cell completeness plus 40% of row uniqueness. "
                 "Missing cells follow pandas isna(). Blank strings count as filled until cleaned. "
                 "Each exact copy after the first counts as a duplicate.")
    if cleaning:
        with st.expander("Before and after cleaning"):
            st.caption("Full datasets, independent of dashboard filters. Removed rows and filled cells can raise the score.")
            before = quality_metrics(original)[0]
            after = q if data is active else quality_metrics(active)[0]
            def format_value(key, value):
                if key == "Score":
                    return f"{value:.2f}"
                if key in ("Completeness", "Row uniqueness"):
                    return f"{value:.2f}%"
                return f"{value:,}"
            st.dataframe(pd.DataFrame({
                "Measure": list(before),
                "Before": [format_value(k, v) for k, v in before.items()],
                "After": [format_value(k, v) for k, v in after.items()],
            }), hide_index=True, width="stretch")
            st.caption(f"Score change · {after['Score'] - before['Score']:+.2f} points")
    else:
        st.caption("Apply cleaning to compare the full dataset before and after.")
