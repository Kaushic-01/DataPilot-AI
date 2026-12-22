"""Translate short dashboard requests to validated, editable widget choices."""
import json
import math
import re
import streamlit as st

EXAMPLE = ("Total sales, total profit, profit margin, sales by category, "
           "horizontal bars for profit by city, doughnut of sales by segment, 2 charts per row")


def norm(text):
    return " ".join(re.findall(r"\w+", str(text).replace("_", " ").casefold()))


def resolve(data, text):
    names = [norm(c) for c in data]
    aliases = {"sales": ["revenue", "total sales"], "revenue": ["sales", "total revenue"],
               "profit": ["total profit"], "profitability": ["profit"],
               "category": ["product category"], "product category": ["category"],
               "segment": ["customer segment"], "customer segment": ["segment"],
               "customers": ["customer id", "customer name"], "cities": ["city"]}
    for key in [text] + aliases.get(text, []):
        if names.count(key) == 1:
            return data.columns[names.index(key)]
        if names.count(key) > 1:
            break
    raise ValueError(f"Cannot match '{text}' to one column. Use a column name from the dataset.")


def margin_fields(data):
    p, s = resolve(data, "profit"), resolve(data, "sales")
    if not {p, s} <= set(data.select_dtypes(include="number")):
        raise ValueError("Profit margin requires numeric profit and sales.")
    return p, s


def margin(data):
    p, s = margin_fields(data)
    valid = data[[p, s]].dropna()
    denominator = float(valid[s].sum())
    if not denominator or not math.isfinite(denominator):
        return None
    result = float(valid[p].sum()) * 100 / denominator
    return result if math.isfinite(result) else None


def parse(data, request):
    cards, charts, width = [], [], 2
    request = re.sub(r"(heatmap[^,;\n]*? by [^,;\n]+?) and ", r"\1 across ", request, flags=re.I)
    for part in re.split(r"[,;\n]+|\band\b", request.casefold()):
        q = norm(part)
        if not q:
            continue
        q = re.sub(r"^(?:(?:create|build|make|generate) (?:a |an )?(?:dashboard )?(?:with |showing |for )?|show (?:me )?)", "", q)
        if re.fullmatch(r"[123] charts? per row", q):
            width = int(q[0])
            continue
        kind = "Horizontal bars" if "horizontal" in q else "Columns"
        if re.search(r"\b(doughnut|donut|pie)\b", q):
            kind = "Doughnut"
        q = re.sub(r"^(?:a )?(?:(?:horizontal |vertical )?bars?|columns?|donut|doughnut|pie)(?: chart)? (?:of |for )?", "", q)
        q = re.sub(r"^(.+?) wise (.+)$", r"\2 by \1", q)
        if q == "customer segment contribution":
            q, kind = "sales by segment", "Doughnut"
        match = re.match(r"^(line|area|scatter|heatmap|treemap|box|funnel|waterfall)(?: chart| plot)? (?:of |for )?(.+)$", q)
        if match:
            chart, q = match.groups()
            kind = "Box plot" if chart == "box" else chart.title()
            if kind == "Scatter":
                q = re.sub(r" (vs|versus|against) ", " by ", q)
            if " by " not in q:
                raise ValueError("Specify both axes, for example line of sales by order date.")
        if q in ("profit margin", "profit margin percentage"):
            cards.append((margin_fields(data)[0], "Margin"))
            continue
        metric, _, group = q.partition(" by ")
        op = "Sum"
        if metric in ("rows", "row count"):
            field, op = data.columns[0], "Rows"
        else:
            word, space, rest = metric.partition(" ")
            ops = {"total": "Sum", "sum": "Sum", "average": "Mean", "mean": "Mean",
                   "minimum": "Min", "maximum": "Max", "unique": "Distinct", "distinct": "Distinct"}
            if word in ops and space:
                op, metric = ops[word], rest.removeprefix("of ")
            field = resolve(data, metric)
            if op != "Distinct" and (field not in data.select_dtypes(include="number") or
                                     norm(field).endswith(("id", "code", "key"))):
                raise ValueError(f"Choose a numeric measure or use distinct {field}.")
        if group:
            if kind in ("Box plot", "Scatter", "Waterfall") and op != "Sum":
                raise ValueError("Use a plain numeric measure for this chart.")
            if kind == "Heatmap":
                group, _, other = group.partition(" across ")
                if not other or other == group:
                    raise ValueError("Specify two different heatmap groups.")
                charts.append((field, op, resolve(data, group), kind, resolve(data, other)))
            else:
                charts.append((field, op, resolve(data, group), kind))
        else:
            cards.append((field, op))
    cards, charts = list(dict.fromkeys(cards)), list(dict.fromkeys(charts))
    if not cards and not charts:
        raise ValueError("Enter at least one measure or chart.")
    if len(cards) > 5 or len(charts) > 6:
        raise ValueError("Use up to five cards and six charts.")
    return cards, charts, width


def prompt_panel(data):
    state = st.session_state
    scope = (state.get("source_id"), tuple(data.dtypes.items()))
    changed = state.get("dp_prompt_scope") != scope
    if changed:
        state.dp_prompt_scope = scope
        state.pop("dp_plan", None)
    with st.expander("Generate dashboard from a prompt"):
        st.caption("Separate requests with commas. Use dashboard filters for dates and other selections.")
        st.caption("Try scatter of sales vs profit, heatmap of sales by city and category, "
                   "or line of sales by order date. Scatter and box plots use raw observations.")
        text = st.text_area("Describe your dashboard", placeholder=EXAMPLE, max_chars=1200)
        st.text("Example · " + EXAMPLE)
        ai = st.checkbox("Use AI to interpret wording", help="Optional. Local mode works without an API key.")
        if ai:
            st.caption("Generating sends your prompt and column names to your configured AI provider. No data rows are included.")
        generate = st.button("Generate dashboard", type="primary")
        reset = st.button("Restore suggested dashboard")
        if reset:
            state.pop("dp_plan", None)
        if generate:
            try:
                if not text.strip():
                    raise ValueError("Enter a dashboard request first.")
                if ai:
                    from agents.analyst_agent import ask_llm
                    text = ask_llm("Translate to comma-separated dashboard clauses only. No markdown. "
                                   "Use total/average/distinct/minimum/maximum FIELD for cards, profit margin for overall margin, "
                                   "or columns/horizontal bars/doughnut/line/area/treemap/box plot/funnel/waterfall of FIELD by GROUP, scatter of X vs Y, heatmap of FIELD by GROUP across OTHER. "
                                   "Optional 1 to 3 charts per row. Never invent columns or ignore filters. "
                                   "Return UNSUPPORTED if not possible. Input: " +
                                   json.dumps({"columns": list(map(str, data.columns)), "request": text}))
                plan = parse(data, text)
                state.dp_plan = (plan, text)
            except ValueError as exc:
                st.warning(str(exc) if not ai else "Could not validate the AI plan. Try the local example.")
                generate = False
            except Exception:
                st.warning("Could not generate a plan. Try local mode with the example.")
                generate = False
        if reset or generate or changed:
            # New widget identities prevent the browser from reusing previous selections.
            state.dp_view_revision = state.get("dp_view_revision", 0) + 1
    if "dp_plan" in state:
        plan, text = state.dp_plan
        st.text("Generated from · " + text)
        st.caption("Review the configuration below. Unspecified cards or charts use suggestions. Margin uses total profit divided by total sales on complete pairs.")
        return plan
    return [], [], 2
