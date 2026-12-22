"""Session-local, single-key joins with a size check before each merge."""
import hashlib
from io import BytesIO
import re

import pandas as pd

LIMIT = 100_000
CELLS = 2_000_000


def norm(col):
    return re.sub(r"[\W_]", "", str(col).casefold())


def suggestions(left, right):
    pairs = [(a, b) for a in left for b in right if norm(a) and norm(a) == norm(b)]
    return sorted(pairs, key=lambda p: not norm(p[0]).endswith(("id", "key", "code")))


def read_table(file):
    file.seek(0)
    reader = pd.read_csv if file.name.lower().endswith(".csv") else pd.read_excel
    data = reader(file, dtype="string", keep_default_na=False, nrows=LIMIT+1)
    if data.empty or len(data) > LIMIT or data.size > CELLS or len(data.columns) > 200:
        raise ValueError
    for c in data:
        s = data[c].replace(r"^\s*$", pd.NA, regex=True)
        data[c] = s
        if norm(c).endswith(("id", "code", "key")) or s.str.match(r"^0\d|^\d{16,}").any():
            continue
        try:
            if s.count():
                data[c] = pd.to_numeric(s, errors="raise")
        except (TypeError, ValueError):
            pass
    return data


def keys(series):
    return series.astype("string").str.strip().replace("", pd.NA)


def audit(left, right, a, b, how):
    x, y = keys(left[a]), keys(right[b])
    l, r = x.value_counts(), y.value_counts()
    shared = l.index.intersection(r.index)
    hits = int((l.loc[shared] * r.loc[shared]).sum())
    lx = int(l.loc[shared].sum())
    ry = int(r.loc[shared].sum())
    n = hits + (len(x)-lx if how in ("left", "outer") else 0)
    n += len(y)-ry if how in ("right", "outer") else 0
    return dict(relation=("many" if (l > 1).any() else "one") + "-to-" +
                ("many" if (r > 1).any() else "one"), rows=n, matched=hits,
                left_only=len(x)-lx, right_only=len(y)-ry,
                repeated_left=hits-lx, repeated_right=hits-ry,
                null_left=int(x.isna().sum()), null_right=int(y.isna().sum()))


def join(left, right, a, b, how):
    check = audit(left, right, a, b, how)
    width = len(left.columns) + len(right.columns) - int(a == b)
    if check["rows"] > LIMIT or check["rows"] * width > CELLS or width > 200:
        raise OverflowError
    # Estimate repeated string payload before allocating the result.
    for frame, col, other in ((left, a, right[b]), (right, b, left[a])):
        counts = keys(other).value_counts()
        repeats = keys(frame[col]).map(counts).fillna(1).astype("int64")
        lengths = pd.Series(0, index=frame.index)
        for c in frame.select_dtypes(include=["object", "string"]):
            lengths += frame[c].astype("string").str.len().fillna(0).astype("int64")
        if int((lengths * repeats).sum()) > 16*1024**2:
            raise OverflowError
    # Different prefixes prevent pandas from pairing missing keys with each other.
    def keyed(frame, col, null):
        return frame.assign(**{temp: ("="+keys(frame[col])).fillna(null)})
    taken = {str(c).casefold() for c in left}
    rename = {}
    for c in right:
        out = c
        while out.casefold() in taken:
            out += "_right"
        rename[c] = out
        taken.add(out.casefold())
    temp = "__dp_match"
    while temp in taken:
        temp += "_"
    merged = keyed(left, a, "L").merge(keyed(right, b, "R").rename(columns=rename),
                                        on=temp, how=how, sort=False).drop(columns=temp)
    if a == b:
        other = merged.pop(rename[b])
        merged[a] = keys(merged[a]).fillna(keys(other))
    if len(merged) != check["rows"]:
        raise ValueError
    return merged.reset_index(drop=True)


def export(data):
    buffer = BytesIO()
    opts = {"strings_to_formulas": False, "strings_to_urls": False}
    with pd.ExcelWriter(buffer, engine="xlsxwriter", engine_kwargs={"options": opts}) as writer:
        data.to_excel(writer, sheet_name="Merged", index=False, freeze_panes=(1, 0))
    return buffer.getvalue()


def builder(files, token):
    import streamlit as st
    st.title("Join datasets")
    st.caption("Choose 2–5 CSV or XLSX files in the sidebar. Excel uses the first sheet. "
               "Limits per table and step are 100,000 rows, 200 columns and 2 million cells.")
    if not 2 <= len(files) <= 5 or sum(f.size for f in files) > 20*1024**2:
        st.info("Select 2–5 files totalling at most 20 MiB.")
        st.stop()
    st.caption("Keys match as case-sensitive text after trimming spaces. Blank keys never match. "
               "Check numeric formats and leading zeros. Overlapping names gain a _right suffix.")
    names = [f"{i+1}. {file.name}" for i, file in enumerate(files)]
    remaining = names.copy()
    first = st.selectbox("Starting table", remaining, key="join_first_"+token)
    remaining.remove(first)
    data = read_table(files[names.index(first)])
    st.caption(f"{len(data):,} starting rows")
    path = [first]
    approved = True
    for step in range(1, len(files)):
        st.subheader(f"Relationship {step}")
        prefix = hashlib.sha256(repr((token, path)).encode()).hexdigest()
        nxt = st.selectbox("Table to add", remaining, key="join_next_"+prefix)
        remaining.remove(nxt)
        right = read_table(files[names.index(nxt)])
        pairs = suggestions(data, right)
        st.text("Common fields · " + (", ".join(str(a) for a, _ in pairs[:8]) or "Choose keys manually"))
        x, y, z = st.columns(3)
        a = x.selectbox("Left key", list(data), index=list(data).index(pairs[0][0]) if pairs else 0,
                        key=f"join_a_{prefix}_{nxt}")
        b = y.selectbox("Right key", list(right), index=next((i for i,c in enumerate(right)
                       if norm(c)==norm(a)), 0), key=f"join_b_{prefix}_{nxt}_{a}")
        options = {"Left":"left", "Inner":"inner", "Right":"right", "Full outer":"outer"}
        how = options[z.selectbox("Join type", list(options), key="join_kind_"+prefix)]
        path.append((nxt, a, b, how))
        stats = audit(data, right, a, b, how)
        st.text(f"{stats['relation']} · {len(data):,} left rows · {len(right):,} right rows · "
                f"{stats['matched']:,} matched pairs · {stats['rows']:,} output rows")
        st.caption(f"Unmatched rows including blanks · Left {stats['left_only']} "
                   f"({stats['null_left']} blank) · Right {stats['right_only']} ({stats['null_right']} blank)")
        if stats["left_only"] or stats["right_only"]:
            with st.expander("Inspect unmatched keys · first 20 per side"):
                l, r = keys(data[a]), keys(right[b])
                for side, s, other in [("Left", l, r), ("Right", r, l)]:
                    st.dataframe(s[~s.isin(other.dropna())].head(20).to_frame(side), hide_index=True)
        if not stats["rows"]:
            st.warning("No output rows. Check keys, formats and join type.")
            st.stop()
        if stats["repeated_right"] and not stats["repeated_left"]:
            st.info("Multiple left rows use the same lookup record. Do not sum right-side amounts without checking for double counting.")
        if stats["repeated_left"] or not stats["matched"]:
            st.warning(f"Matched pairs repeat left records {stats['repeated_left']} extra times and "
                       f"right records {stats['repeated_right']} extra times. Totals may be inflated."
                       if stats["matched"] else "No matching keys. The output contains only unmatched records.")
            approved &= st.checkbox("I reviewed the matches and repeated rows",
                                    key="join_review_"+hashlib.sha256(repr((token,path)).encode()).hexdigest())
        data = join(data, right, a, b, how)
        if data.memory_usage(deep=True).sum() > 48*1024**2:
            raise OverflowError
        with st.expander(f"Preview step {step} · first 25 rows", expanded=not remaining):
            st.dataframe(data.head(25), hide_index=True, width="stretch")
    st.caption("Using this result starts a fresh workspace. Save any reports you want to keep first.")
    if st.button("Use merged dataset", type="primary", disabled=not approved):
        st.session_state.dp_join_result = (token, data, path)
        st.rerun()
    st.stop()
