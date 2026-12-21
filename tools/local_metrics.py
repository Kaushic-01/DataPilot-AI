"""Compute explicit, unfiltered totals and top groups without a model call."""
import re

import numpy as np
import pandas as pd


def _column(df, name):
    labels = [(" ".join(str(c).lower().replace("_", " ").split()), c) for c in df]
    alias = {"revenue": "sales", "product category": "category"}.get(name)
    for candidate in (name, alias):
        matches = [c for label, c in labels if label == candidate]
        if matches:
            return matches[0] if len(matches) == 1 else None
    return None


def answer_metric(df, question):
    """Return None to preserve normal SQL handling for other requests."""
    text = " ".join(question.lower().split()).rstrip("?.")
    measure = r"(sales|revenue|profit|quantity)"
    total = re.fullmatch(
        r"(?:(?:what is|calculate|show)(?: the)? )?(?:total|sum of) " + measure, text
    )
    top = re.fullmatch(
        r"which (product category|category|city|region) (?:generates|has) "
        r"(?:the )?highest (?:total )?" + measure, text
    )
    if not (total or top) or df.empty:
        return None
    key = _column(df, (total or top).groups()[-1])
    if key is None or df[key].dtype.kind not in "iuf":
        return None
    values = df[key].dropna()
    if values.empty or not np.isfinite(values).all():
        return None
    label = "Total " + str(key).title()
    if total:
        return pd.DataFrame({label: [values.sum()]})
    group = _column(df, top[1])
    if group is None:
        return None
    sums = df.groupby(group, observed=True, sort=False)[key].sum(min_count=1).dropna()
    if sums.empty:
        return None
    return sums[sums == sums.max()].rename(label).rename_axis(top[1].title()).reset_index()
