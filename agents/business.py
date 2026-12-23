"""Business planning on a common set of valid revenue and profit rows."""
from io import BytesIO
import numpy as np
import pandas as pd

from tools.dashboard_filters import dimension, selected_rows


def portfolio(df, sales, profit, group):
    raw = pd.DataFrame({"Revenue": df[sales], "Profit": df[profit],
                        "Group": dimension(df[group])}).reset_index(drop=True)
    raw["Position"] = raw.index + 1
    raw = raw.replace([np.inf, -np.inf], np.nan).dropna().copy()
    if raw.empty:
        raise ValueError("No complete sales and profit pairs.")
    raw[["Revenue", "Profit"]] = raw[["Revenue", "Profit"]].astype(float)
    table = raw.groupby("Group", sort=False).agg(
        Revenue=("Revenue", "sum"), Profit=("Profit", "sum"), Rows=("Position", "size")
    ).sort_values("Revenue", ascending=False, kind="stable").reset_index()
    table["Margin (%)"] = 100 * table.Profit / table.Revenue.where(table.Revenue > 0)
    total = table.Revenue.sum()
    if total > 0 and table.Revenue.min() >= 0:
        table["Share (%)"] = table.Revenue / total * 100
        table["Cumulative (%)"] = table["Share (%)"].cumsum()
        table["To 80%"] = table["Cumulative (%)"].shift(fill_value=0) < 80 - 1e-10
    flags = raw[["Position", "Group", "Revenue", "Profit"]].copy()
    for col in ("Revenue", "Profit"):
        q1, q3 = raw[col].quantile([.25, .75])
        span = 1.5 * (q3 - q1)
        flags[col + " outlier"] = ~raw[col].between(q1-span, q3+span) if len(raw) >= 8 else False
    flags["Loss"] = flags.Profit < 0
    return table, flags[flags.iloc[:, 4:].any(axis=1)], raw.index


def scenarios(revenue, profit, fixed, target, volume, price, cost, spread):
    """Cost inferred from revenue less profit includes the supplied fixed costs."""
    variable = revenue - profit - fixed
    if revenue <= 0 or fixed < 0 or variable < 0 or target < 0:
        raise ValueError("Use positive revenue and fixed costs between zero and implied total cost.")
    records = []
    for name, change in [("Actual", 0), ("Worst case", -spread), ("Expected", 0), ("Best case", spread)]:
        v, p, c = (0, 0, 0) if name == "Actual" else (volume+change, price+change, cost-change)
        if min(v, p, c) <= -100:
            raise ValueError("Reduce the scenario spread. All changes must exceed -100%.")
        sales = revenue * (1+v/100) * (1+p/100)
        expense = variable * (1+v/100) * (1+c/100)
        net = sales - expense - fixed
        ratio = (sales-expense)/sales
        records.append({"Scenario": name, "Volume (%)": v, "Price (%)": p,
                        "Unit cost (%)": c, "Revenue": sales, "Variable cost": expense,
                        "Fixed cost": fixed, "Profit": net, "Margin (%)": 100*net/sales,
                        "Target": target, "Sales gap": sales-target,
                        "Attainment (%)": 100*sales/target if target else np.nan,
                        "Break-even sales": fixed/ratio if ratio > 0 else np.nan})
    if not records[1]["Profit"] <= records[2]["Profit"] <= records[3]["Profit"]:
        records[1]["Scenario"], records[3]["Scenario"] = "Lower price and volume", "Higher price and volume"
    return pd.DataFrame(records)


def rfm(df, customer, date, sales, order=None):
    x = pd.DataFrame({"Customer": df[customer].astype("string").str.strip().replace("", pd.NA),
                      "Date": pd.to_datetime(df[date], format="mixed", errors="coerce", utc=True).dt.normalize(),
                      "Sales": df[sales]})
    if order is not None:
        x["Order"] = df[order].astype("string").str.strip().replace("", pd.NA)
    x = x.dropna()
    if x.empty:
        raise ValueError("No complete customer, date and order records.")
    anchor = x.Date.max()
    g = x.groupby("Customer")
    t = pd.DataFrame({"Days since last": (anchor-g.Date.max()).dt.days,
                      "Frequency": g.size() if order is None else g.Order.nunique(),
                      "Monetary": g.Sales.sum()})
    for key, col in zip("RFM", ["Days since last", "Frequency", "Monetary"]):
        rank = t[col].rank(method="average", ascending=key != "R")
        t[key] = np.ceil(5*(rank-.5)/len(t)).astype(int)
    t["RFM"] = t.R.astype(str) + t.F.astype(str) + t.M.astype(str)
    return t.reset_index(), anchor.date().isoformat(), len(x)


def workbook(tables, accent):
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="xlsxwriter", engine_kwargs={"options": {
            "strings_to_formulas": False, "strings_to_urls": False}}) as writer:
        header = writer.book.add_format({"bg_color": accent, "font_color": "white", "bold": True})
        number = writer.book.add_format({"num_format": "#,##0.00"})
        for name, frame in tables.items():
            frame.to_excel(writer, sheet_name=name, index=False)
            sheet = writer.sheets[name]
            sheet.freeze_panes(1, 1)
            if len(frame):
                sheet.autofilter(0, 0, len(frame), len(frame.columns)-1)
            for i, col in enumerate(frame):
                sheet.write(0, i, col, header)
                sheet.set_column(i, i, 65 if name == "Settings" else 23,
                                 number if frame[col].dtype.kind == "f" else None)
    return buf.getvalue()


def render_business(active, cleaned):
    import streamlit as st
    import plotly.graph_objects as go
    from tools.colour_theme import palette
    from agents.time_series import candidates

    filters = st.session_state.get("dp_selection", {})
    use = st.checkbox("Use dashboard filters", disabled=not filters, key="business_filter") and bool(filters)
    df = (selected_rows(active, filters) if use else active).reset_index(drop=True)
    nums = list(df.select_dtypes(include="number"))
    if df.empty or not df.columns.is_unique or len(nums) < 2 or len(df.columns) < 3:
        st.info("Choose data with revenue, profit and a grouping field.")
        return

    def pick(box, title, fields, names):
        order = {name: i for i, name in enumerate(names)}
        options = sorted(fields, key=lambda c: order.get(str(c).lower().replace(" ", "_"), len(order)))
        return box.selectbox(title, options, key="biz_" + title)

    a, b, c = st.columns(3)
    sales = pick(a, "Revenue field", nums, ["sales", "revenue", "total_sales"])
    profit = pick(b, "Profit field", [x for x in nums if x != sales], ["profit", "net_profit"])
    groups = [x for x in df if x not in (sales, profit)]
    group = pick(c, "Breakdown", groups, ["category", "segment", "city", "region"])
    try:
        table, flags, index = portfolio(df, sales, profit, group)
    except ValueError as exc:
        st.warning(str(exc))
        return
    base = df.loc[index]
    rev, net = float(table.Revenue.sum()), float(table.Profit.sum())
    colours = palette()
    st.caption(f"{len(base):,} of {len(df):,} selected rows have finite revenue and profit. "
               "All sections use those pairs. Check field mappings and use the same reporting period for costs and targets.")
    a, b, c = st.columns(3)
    a.metric("Revenue", f"{rev:,.2f}")
    b.metric("Profit", f"{net:,.2f}")
    c.metric("Margin", f"{100*net/rev:.2f}%" if rev > 0 else "N/A")
    settings = {"Revenue": sales, "Profit": profit, "Grouping": group, "Cleaned": cleaned,
                "Filters": str(filters) if use else "Off", "Valid pairs": len(base),
                "Selected rows": len(df), "Outliers": "1.5 IQR across valid pairs, minimum 8 rows"}
    tables = {"Profitability": table, "Flags": flags}
    plan, mix, customers, review = st.tabs(["What-if planning", "Pareto & profit", "RFM", "Exceptions"])
    with plan:
        st.caption("Enter fixed costs already included in profit. Remaining costs vary with volume. "
                   "The spread adds or subtracts percentage points from price and volume and moves unit cost in the opposite direction.")
        a, b = st.columns(2)
        target = a.number_input("Revenue target", min_value=0., value=max(0., rev))
        fixed = b.number_input("Fixed costs for this period", min_value=0., value=0.)
        a, b = st.columns(2)
        volume = a.slider("Volume change (%)", -60, 60, 0)
        price = b.slider("Selling price change (%)", -60, 60, 0)
        cost = a.slider("Variable cost per unit change (%)", -60, 60, 0)
        spread = b.slider("Scenario spread (points)", 0, 30, 5)
        try:
            t = scenarios(rev, net, fixed, target, volume, price, cost, spread)
        except ValueError as exc:
            st.warning(str(exc))
        else:
            tables["Scenarios"] = t
            expected = t.iloc[2]
            a, b, c = st.columns(3)
            a.metric("Expected profit", f"{expected.Profit:,.2f}", f"{expected.Profit-net:+,.2f}")
            b.metric("Expected sales less target", f"{expected['Sales gap']:,.2f}")
            bep = expected["Break-even sales"]
            c.metric("Break-even sales", f"{bep:,.2f}" if pd.notna(bep) else "N/A")
            st.caption("These are assumptions. Break-even requires a positive contribution margin. "
                       "Zero fixed costs give zero break-even sales. A zero target leaves attainment blank.")
            if (t.Revenue <= t["Variable cost"]).any():
                st.warning("With nonpositive contribution, more volume can increase losses. Compare scenario profits directly.")
            st.plotly_chart(go.Figure(go.Bar(x=t.Scenario, y=t.Profit, marker_color=colours))
                            .update_layout(height=300, yaxis_title="Profit"), width="stretch")
            st.dataframe(t.round(2), hide_index=True)
    with mix:
        if "Share (%)" in table:
            n = int(table["To 80%"].sum())
            st.text(f"The first {n} of {len(table)} ranked groups account for {table['Cumulative (%)'].iloc[n-1]:.2f}% of net revenue.")
            top = table.head(20)
            fig = go.Figure(go.Bar(x=top.Group, y=top.Revenue, name="Revenue", marker_color=colours[0]))
            fig.add_scatter(x=top.Group, y=top["Cumulative (%)"], name="Cumulative share",
                            yaxis="y2", line_color=colours[2])
            fig.update_layout(yaxis2=dict(overlaying="y", side="right", range=[0, 105], ticksuffix="%"),
                              xaxis_type="category", legend_orientation="h")
            st.plotly_chart(fig, width="stretch")
            st.caption("Chart shows up to 20 groups. Shares use all groups. Equal revenues retain input order.")
        else:
            st.info("Pareto shares require nonnegative group revenue and a positive total.")
        st.dataframe(table.round(2), hide_index=True)
    with customers:
        dates = candidates(base[groups])
        if dates and len(groups) >= 2:
            date = pick(st, "Transaction date", dates, ["order_date", "date"])
            customer = pick(st, "Customer", [x for x in groups if x != date], ["customer_id", "customer"])
            order = st.selectbox("Order ID (leave blank to count rows)",
                                 [x for x in groups if x not in (date, customer)], index=None)
            try:
                scores, anchor, used = rfm(base, customer, date, sales, order)
            except ValueError as exc:
                st.info(str(exc))
            else:
                tables["RFM"] = scores
                settings.update({"Customer": customer, "Date": date, "Order": order if order is not None else "Row count",
                                 "RFM reference": anchor, "RFM rows": used})
                st.caption(f"{used:,} rows through {anchor} UTC. Scores run from 1 to 5. Higher scores mean "
                           "more recent purchases, higher frequency or more net revenue. Tied values share a rank.")
                st.dataframe(scores, hide_index=True)
        else:
            st.info("RFM requires a transaction date and a separate customer field.")
    with review:
        st.caption("Flags include losses and values outside 1.5 IQR fences for revenue or profit "
                   "with at least eight valid rows. Position counts from 1 within the selection. Investigate before excluding.")
        st.dataframe(flags, hide_index=True)
    tables["Settings"] = pd.DataFrame(settings.items(), columns=["Setting", "Value"])
    st.caption("Workbook includes available tabs, group labels, filters and customer identifiers. Review before sharing.")
    st.download_button("Download business analysis", lambda: workbook(tables, colours[0]),
                       "DataPilot_Business.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       on_click="ignore")
