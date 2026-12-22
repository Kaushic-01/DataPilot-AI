"""Dashboard chart types and their data preparation."""
from html import escape

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from tools.dashboard_filters import dimension

KINDS = ["Columns", "Horizontal bars", "Doughnut", "Line", "Area", "Scatter",
         "Heatmap", "Treemap", "Box plot", "Funnel", "Waterfall"]


def aggregate(frame, keys, op):
    grouped = frame.groupby(keys, sort=False)["value"]
    if op == "Sum":
        return grouped.sum(min_count=1)
    if op == "Rows":
        return grouped.size()
    if op == "Distinct":
        return grouped.nunique()
    return getattr(grouped, op.lower())()


def advanced(data, field, op, group, kind, colours, second=None):
    colour = colours[0]
    labels = dimension(data[group])
    raw = data[field]
    if kind in ("Scatter", "Box plot") and field not in data.select_dtypes(include="number"):
        raise ValueError("Choose a numeric measure.")
    if pd.api.types.is_numeric_dtype(raw):
        raw = raw.replace([np.inf, -np.inf], np.nan)
    frame = pd.DataFrame({"group": labels, "value": raw})
    title = f"{op} · {field} by {group}"
    axes = {}
    if kind == "Scatter":
        if group == field or group not in data.select_dtypes(include="number"):
            raise ValueError("Choose two different numeric columns for X and Y.")
        points = pd.DataFrame({"x": raw, "y": data[group]}).replace([np.inf, -np.inf], np.nan).dropna()
        if points.empty:
            raise ValueError("No complete numeric pairs.")
        title = f"{field} vs {group} · {len(points):,} complete pairs"
        if len(points) > 5000:
            points = points.sample(5000, random_state=42)
            title += " · sample of 5,000"
        trace = go.Scatter(x=points.x.tolist(), y=points.y.tolist(), mode="markers",
                           marker=dict(color=colour, opacity=.65))
        axes = dict(xaxis_title=escape(str(field)), yaxis_title=escape(str(group)))
    elif kind == "Heatmap":
        if second == group or second not in data:
            raise ValueError("Choose two different grouping columns.")
        frame["other"] = dimension(data[second])
        if max(frame.group.nunique(), frame.other.nunique()) > 30:
            raise ValueError("Filter to at most 30 groups per heatmap axis.")
        matrix = aggregate(frame, ["group", "other"], op).unstack()
        if matrix.isna().all().all():
            raise ValueError("No usable heatmap values.")
        title += f" and {second}"
        trace = go.Heatmap(x=[escape(x) for x in matrix.columns], y=[escape(y) for y in matrix.index],
                           z=matrix.to_numpy(dtype=float, na_value=np.nan).tolist(),
                           colorscale=[[0, "#f1f5fc"], [1, colour]], hoverongaps=False)
        axes = dict(xaxis_type="category", yaxis_type="category",
                    xaxis_title=escape(str(second)), yaxis_title=escape(str(group)))
    elif kind == "Box plot":
        frame = frame.dropna()
        if frame.empty or frame.group.nunique() > 20:
            raise ValueError("Box plots need numeric values and at most 20 groups.")
        stats = frame.groupby("group")["value"].quantile([0, .25, .5, .75, 1]).unstack()
        title = f"{field} by {group} · whiskers show minimum and maximum"
        trace = go.Box(x=[escape(x) for x in stats.index], q1=stats[.25].tolist(),
                       median=stats[.5].tolist(), q3=stats[.75].tolist(),
                       lowerfence=stats[0].tolist(), upperfence=stats[1].tolist(),
                       boxpoints=False, marker_color=colour)
    else:
        if kind in ("Line", "Area"):
            source = data[group]
            if pd.api.types.is_numeric_dtype(source):
                frame["group"] = source
            else:
                dates = pd.to_datetime(source, errors="coerce", format="mixed", utc=True)
                if dates.notna().any() and dates.notna().sum() == source.notna().sum():
                    frame["group"] = dates
                else:
                    raise ValueError("Select a date or numeric field for the trend axis.")
        values = aggregate(frame, "group", op).dropna()
        if values.empty:
            raise ValueError("No usable values.")
        if kind in ("Line", "Area"):
            values = values.sort_index()
            if len(values) > 5000:
                raise ValueError("Filter the trend to 5,000 points or fewer.")
            trace = go.Scatter(x=values.index.tolist(), y=values.tolist(), mode="lines+markers",
                               fill="tozeroy" if kind == "Area" else None, line_color=colour)
            axes = dict(xaxis_title=escape(str(group)), yaxis_title=escape(str(field)))
        else:
            if len(values) > 30:
                raise ValueError("Filter this chart to 30 groups or fewer.")
            names = [escape(x) for x in values.index]
            nums = values.tolist()
            if kind in ("Treemap", "Funnel") and (min(nums) < 0 or max(nums) <= 0):
                raise ValueError("Use non-negative groups with a positive total.")
            if kind == "Treemap":
                trace = go.Treemap(labels=names, parents=[""] * len(nums), values=nums,
                                   marker_colors=[colours[i % len(colours)] for i in range(len(nums))])
            elif kind == "Funnel":
                title += " · stages in first appearance order"
                trace = go.Funnel(y=names, x=nums, marker_color=colour, textinfo="value")
            else:
                if op != "Sum":
                    raise ValueError("Waterfalls require Sum for additive contributions.")
                title += " · cumulative sum in first appearance order"
                trace = go.Waterfall(x=names, y=nums, measure=["relative"] * len(nums),
                                     increasing_marker_color=colour, decreasing_marker_color=colours[1])
    fig = go.Figure(trace)
    fig.update_layout(template="plotly_white", height=375, margin=dict(t=25,b=50,l=55,r=30),
                      showlegend=False, **axes)
    return title, fig
