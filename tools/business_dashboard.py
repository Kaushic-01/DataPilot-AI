"""DataPilot comparisons. Pass the dashboard's filtered DataFrame."""
import pandas as pd


def prepare(data):
    df = data.rename(columns=lambda c: "_".join(str(c).lower().split())).reset_index(drop=True)
    if df.columns.has_duplicates:
        return None
    for key in ("sales", "profit"):
        if key not in df or not pd.api.types.is_numeric_dtype(df[key]) or pd.api.types.is_bool_dtype(df[key]):
            return None
    return df


def performance(df, dimension):
    group = df[dimension].astype("string").str.strip().replace("", pd.NA)
    missing = "(Missing)"
    while group.eq(missing).any():
        missing += "*"
    if dimension.startswith("customer_"):
        df = df.loc[group.notna()]
        group = group.dropna()
    group = group.fillna(missing)
    amounts = df[["sales", "profit"]]
    totals = amounts.groupby(group).sum(min_count=1)
    paired = amounts.dropna().groupby(group).sum()
    totals["margin"] = 100.0 * paired.profit / paired.sales.where(paired.sales.ne(0))
    totals["pairs"] = amounts.dropna().groupby(group).size().reindex(totals.index, fill_value=0)
    return totals.rename_axis("Group").reset_index().sort_values("sales", ascending=False)


def render_business_dashboard(data):
    import streamlit as st
    import plotly.express as px
    from tools.ui_helpers import style_chart

    df = prepare(data)
    if df is None or df.empty:
        return
    customer = next((c for c in ("customer_id", "customer_name") if c in df), None)
    if "category" not in df and "city" not in df and not customer:
        return

    def display(fig, key):
        style_chart(fig)
        fig.update_layout(height=360)
        st.plotly_chart(fig, theme=None, width="stretch", key="dp_biz_" + key)

    with st.container(border=True):
        st.subheader("Business performance")
        st.caption("Uses the current dashboard filters. Totals include available values. "
                   "Margins use only rows with both sales and profit. Zero sales leave the margin blank.")
        if "category" in df:
            table = performance(df, "category")
            top = table.head(10)
            left, right = st.columns(2)
            with left:
                fig = px.bar(top, x="Group", y=["sales", "profit"], barmode="group",
                             labels={"Group":"Category", "value":"Amount", "variable":"Measure"},
                             title="Sales and Profit by Category")
                fig.update_xaxes(type="category")
                for trace in fig.data:
                    trace.name = trace.name.title()
                display(fig, "totals")
                if len(table) > 10:
                    st.caption("Showing the 10 highest sales totals. The table includes all categories.")
            with right:
                shares = table.dropna(subset=["sales"]).copy()
                if shares.sales.lt(0).any() or shares.sales.sum() <= 0:
                    st.info("Sales shares require nonnegative category totals and positive overall sales.")
                else:
                    if len(shares) > 6:
                        other = "Remaining categories"
                        while other in shares.Group.values:
                            other += "*"
                        shares = pd.concat([shares.head(5), pd.DataFrame(
                            {"Group":[other], "sales":[shares.sales.iloc[5:].sum()]})])
                    display(px.pie(shares, names="Group", values="sales", hole=.52,
                                   title="Share of Sales"), "shares")
            margins = top.dropna(subset=["margin"]).sort_values("margin")
            if not margins.empty:
                fig = px.bar(margins, x="margin", y="Group", orientation="h",
                             labels={"Group":"Category", "margin":"Profit Margin"},
                             title="Profit Margin for Displayed Categories")
                fig.update_yaxes(type="category")
                fig.update_xaxes(ticksuffix="%")
                style_chart(fig)
                fig.update_traces(texttemplate="%{x:.2f}%")
                fig.update_layout(height=300)
                st.plotly_chart(fig, theme=None, width="stretch", key="dp_biz_margin")
            view = table.rename(columns={"Group":"Category","sales":"Sales","profit":"Profit",
                                         "margin":"Margin","pairs":"Paired rows"})
            def shade(v):
                if pd.isna(v) or v == 0:
                    return ""
                return "background-color: #23ad9933" if v > 0 else "background-color: #eb718444"
            styled = view.style.format({"Sales":"{:,.2f}", "Profit":"{:,.2f}",
                                        "Margin":"{:,.2f}%"}, na_rep="—")
            styled.map(shade, subset=["Profit", "Margin"])
            st.dataframe(styled, hide_index=True, width="stretch")
            st.caption("Green indicates a gain and red indicates a loss. Missing categories stay in totals.")
        dims = [d for d in (customer, "city") if d and d in df]
        if dims:
            for box, dim in zip(st.columns(len(dims)), dims):
                with box:
                    name = {"customer_id":"Customer ID","customer_name":"Customer","city":"City"}[dim]
                    ranked = performance(df, dim).dropna(subset=["sales"]).head(10).iloc[::-1]
                    if ranked.empty:
                        st.caption(f"No sales available by {name.lower()}.")
                        continue
                    fig = px.bar(ranked, x="sales", y="Group", orientation="h",
                                 labels={"Group":name, "sales":"Sales"}, title=f"Sales by {name}")
                    fig.update_yaxes(type="category")
                    display(fig, dim)
                    st.caption("Top 10 by sales. Blank customer identifiers are excluded."
                               if dim == customer else "Top 10 by sales, including missing city labels.")
