"""Read-only profiling for active tabular data."""
import re

import numpy as np
import pandas as pd


def kind(s):
    if pd.api.types.is_bool_dtype(s):
        return "Boolean"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "Date"
    if pd.api.types.is_numeric_dtype(s):
        return "Numeric"
    sample = s.dropna().astype("string").head(1000)
    if len(sample) and sample.str.match(r"^\d{4}-\d\d-\d\d").all():
        if pd.to_datetime(sample, errors="coerce", utc=True, format="mixed").notna().all():
            return "Likely ISO date"
    return "Categorical"


def profile(df, source="Original"):
    if df.empty or not df.columns.is_unique:
        raise ValueError("Use a non-empty table with unique column names.")
    data = df.copy()
    data.columns = data.columns.map(str)
    if not data.columns.is_unique:
        raise ValueError("Rename overlapping column names.")
    rows, stats, levels, checks, measures = [], [], [], [], []
    for name in data:
        s = data[name]
        typ = kind(s)
        inf = 0
        if typ == "Numeric":
            inf = int(s.isin([np.inf, -np.inf]).sum())
            if inf:
                checks.append([name, "Infinite values", "Check invalid ratios and source calculations."])
        elif typ in ("Categorical", "Likely ISO date"):
            data[name] = s = s.mask(s.astype("string").str.fullmatch(r"\s*", na=False))
        n = int(s.count())
        counts = s.value_counts().loc[lambda x: x > 0]
        unique = len(counts)
        top = counts.iloc[0] / n if n else np.nan
        key = bool(re.search(r"(^|[ _-])(id|uuid|key|email|code)$|_number$", name.lower()))
        candidate = n >= 5 and unique/n >= .95 and (
            key or (typ=="Categorical" and unique == n))
        rows.append([name, typ, str(s.dtype), len(s)-n, 100*(len(s)-n)/len(s),
                     unique, 100*unique/n if n else np.nan, top*100, candidate, inf])
        if n < len(s):
            checks.append([name, "Missing values", "Check why values are absent before filling them."])
        if not n:
            checks.append([name, "Empty", "Check the source mapping."])
        elif unique == 1:
            checks.append([name, "Constant", "Check whether this field should vary."])
        elif top >= .95:
            checks.append([name, "Near constant", "Review the rare values before modelling."])
        if candidate:
            checks.append([name, "Possible identifier", "Confirm its role before sharing or modelling."])
        if typ in ("Categorical", "Boolean"):
            if unique > 40:
                checks.append([name, "High cardinality", "Check spelling variants and grouping."])
            if not candidate:
                for value, count in counts.head(10).items():
                    levels.append([name, str(value), count, 100*count/n])
        if typ != "Numeric" or candidate:
            continue
        v = s.replace([np.inf, -np.inf], np.nan).dropna().astype(float)
        if v.empty:
            continue
        lo, hi = v.quantile([.25, .75])
        span = hi-lo
        flags = int(((v < lo-1.5*span) | (v > hi+1.5*span)).sum()) if len(v)>=4 else np.nan
        stats.append([name,len(v),v.mean(),v.std(),v.min(),lo,v.median(),hi,v.max(),
                      v.skew() if v.nunique()>1 else np.nan,
                      v.kurt() if v.nunique()>1 else np.nan,flags])
        if flags > 0:
            checks.append([name, "IQR flags", "Check extreme values against the source before removal."])
        if v.nunique()>1:
            measures.append(name)
    duplicates = int(data.duplicated().sum())
    if duplicates:
        checks.append(["(All columns)", "Repeated rows", "Confirm the expected record grain before deduplication."])
    selected = measures[:15]
    corr = data[selected].replace([np.inf,-np.inf],np.nan).corr(min_periods=3)
    corr.index.name = None
    label = "Measure"
    while label in selected:
        label += "*"
    corr.insert(0, label, corr.index)
    summary = pd.DataFrame([{"Source":source,"Rows":len(data),"Columns":len(data.columns),
                             "Missing cells":int(data.isna().sum().sum()),"Duplicate rows":duplicates,
                             "Possible identifiers":sum(row[8] for row in rows)}])
    return {"Overview":summary,
            "Columns":pd.DataFrame(rows,columns=["Column","Type","Storage","Missing","Missing %",
                        "Distinct","Distinct %","Most common %","Possible ID","Infinite"]),
            "Statistics":pd.DataFrame(stats,columns=["Column","Finite","Mean","Std","Min","Q1",
                         "Median","Q3","Max","Skewness","Excess kurtosis","IQR flags"]),
            "Top values":pd.DataFrame(levels,columns=["Column","Value","Count","Share %"]),
            "Correlation":corr.reset_index(drop=True),
            "Checks":pd.DataFrame(checks,columns=["Column","Finding","Suggested check"])}


def evidence(tables):
    return {"Overview":tables["Overview"].iloc[0].to_dict(),
            "Column types":tables["Columns"].Type.value_counts().to_dict(),
            "Finding counts":tables["Checks"].Finding.value_counts().to_dict()}


def render_profile(df, source):
    import streamlit as st
    import plotly.express as px
    from agents.evaluation import report
    from agents.llm_provider import LLM_PROVIDER
    import json

    st.caption("Profiles all active rows without dashboard filters. Whitespace-only cells count as missing. "
               "Duplicate counts exclude the first occurrence. No records are changed.")
    try:
        tables = profile(df, source)
    except ValueError as exc:
        st.warning(str(exc))
        return
    overview = tables["Overview"].iloc[0]
    for box, col in zip(st.columns(4), ["Rows","Columns","Missing cells","Duplicate rows"]):
        box.metric(col, f"{overview[col]:,}")
    st.subheader("Recommended checks")
    if tables["Checks"].empty:
        st.info("No checks triggered. These rules cannot verify individual values.")
    else:
        st.dataframe(tables["Checks"],hide_index=True)
    st.subheader("Column profile")
    st.dataframe(tables["Columns"].round(2),hide_index=True)
    st.caption("Distinct and most common shares exclude missing values. Near constant means at least "
               "95% share one value. Possible IDs are heuristic. ISO date hints use up to 1,000 values.")
    stats, levels = tables["Statistics"], tables["Top values"]
    if not stats.empty:
        st.subheader("Numeric summary")
        st.dataframe(stats.round(3),hide_index=True)
        st.caption("Finite values only. IQR flags count values beyond 1.5 IQR from either quartile "
                   "with at least four observations. Flags can include valid records.")
    options = stats.Column.tolist() + levels.Column.unique().tolist()
    if options:
        st.subheader("Distribution")
        col = st.selectbox("Column to inspect", options)
        if col in stats.Column.values:
            v = df.iloc[:,list(map(str,df.columns)).index(col)].replace([np.inf,-np.inf],np.nan).dropna()
            counts, edges = np.histogram(v.astype(float), bins=24)
            fig = px.bar(x=(edges[1:]+edges[:-1])/2, y=counts,labels={"x":col,"y":"Rows"})
        else:
            top = levels[levels.Column.eq(col)]
            fig = px.bar(top,x="Value",y="Count",title="Ten most frequent populated values")
        st.plotly_chart(fig)
    corr = tables["Correlation"]
    if len(corr)>1:
        st.subheader("Pearson correlation")
        st.caption("First 15 varying numeric measures excluding suspected IDs. At least three paired "
                   "finite values per cell. Correlation does not establish causation.")
        st.plotly_chart(px.imshow(corr.set_index(corr.columns[0]),zmin=-1,zmax=1,
                                  color_continuous_scale="RdBu_r",text_auto=".2f",aspect="auto"))
    st.caption("Excel includes column names and top category values. Review for sensitive content.")
    st.download_button("Download profiling report",report(tables),"DataPilot_Profile.xlsx")
    payload = evidence(tables)
    with st.expander("Review counts shared with " + LLM_PROVIDER):
        st.json(payload)
    if st.button("Prioritise checks with AI"):
        from agents.analyst_agent import ask_llm
        try:
            st.text(ask_llm("Recommend up to three checks in plain text using only these counts. "
                            "Finding counts count rule triggers, not affected rows. Do not infer causes, "
                            "name fields, assume data is accurate or recommend automatic deletion. "
                            + json.dumps(payload)))
        except Exception:
            st.warning("AI unavailable. Review the suggested checks above.")
