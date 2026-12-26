"""Supervised learning for independent tabular observations."""
from io import BytesIO
import re
from tools.upload_limits import UploadError, read_frame

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (GradientBoostingClassifier, GradientBoostingRegressor,
                              RandomForestClassifier, RandomForestRegressor)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             mean_absolute_error, r2_score, root_mean_squared_error)
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from threadpoolctl import threadpool_limits

CLASS = "Classification"
REG = "Regression"


def numeric(s):
    return pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)


def candidates(df, target):
    result = []
    for col in df:
        s = df[col]
        name = re.sub(r"[^a-z0-9]+", "_", str(col).lower())
        if col == target or re.search(r"(^|_)(id|uuid|email|phone|date|timestamp|index)($|_)|id$", name):
            continue
        if pd.api.types.is_datetime64_any_dtype(s) or s.nunique() < 2:
            continue
        if not numeric(s) and s.nunique() > 40:
            continue
        if s.equals(df[target]):
            continue
        result.append(col)
    return result


def prepare(df, cols, numbers):
    missing = [str(c) for c in cols if c not in df]
    if missing:
        raise ValueError("Missing predictors — " + ", ".join(missing))
    x = df[cols].copy()
    for c in cols:
        if c in numbers:
            v = pd.to_numeric(x[c], errors="coerce").astype(float)
            if (x[c].notna() & ~np.isfinite(v)).any():
                raise ValueError(f"Check non-numeric or infinite values in {c}.")
            x[c] = v
        else:
            v = x[c].astype("string").str.strip().replace("", pd.NA)
            x[c] = v.astype(object).where(v.notna(), np.nan)
    return x


def suggest_task(series):
    values = series.astype("string").str.strip().replace("", pd.NA).dropna()
    if values.nunique() < 2:
        raise ValueError("Select a target with at least two observed values.")
    if values.nunique() <= 10:
        return CLASS, "Up to ten distinct values. Choose regression for measured quantities."
    if pd.to_numeric(values, errors="coerce").notna().all():
        return REG, "More than ten numeric values. Check that this is a measurement, not an identifier."
    raise ValueError("Choose a numeric measure or a target with up to ten classes.")


def configurations(classification, tune):
    settings = {
        "Decision tree": [{"max_depth": 5}, {"min_samples_leaf": 8}],
        "Random forest": [{"min_samples_leaf": 4}],
        "Gradient boosting": [{"learning_rate": .05, "max_depth": 2}],
    } if tune else {}
    if tune and classification:
        settings["Logistic regression"] = [{"C": .1}, {"C": 10.0}]
    return settings


def train(df, target, cols, task, tune=False):
    from sklearn.base import clone
    classification = task == CLASS
    if task not in (CLASS, REG) or not 1 <= len(cols) <= 25 or not set(cols) <= set(candidates(df, target)):
        raise ValueError("Choose 1–25 eligible predictors and exclude the target.")
    y = df[target].astype("string").str.strip().replace("", pd.NA)
    keep = y.notna()
    y = y[keep].reset_index(drop=True)
    if not 50 <= len(y) <= 20000 or y.nunique() < 2:
        raise ValueError("Use 50–20,000 labelled rows and at least two target values.")
    if classification:
        y = y.astype(str)
        if y.nunique() > 10 or y.value_counts().min() < 5:
            raise ValueError("Use 2–10 classes with at least five examples each.")
    else:
        y = pd.to_numeric(y, errors="coerce").astype(float)
        if not np.isfinite(y).all() or y.nunique() < 2:
            raise ValueError("Regression needs a varying, finite numeric target.")
    nums = [c for c in cols if numeric(df[c])]
    cats = [c for c in cols if c not in nums]
    x = prepare(df.loc[keep], cols, nums).reset_index(drop=True)
    if any(x[c].astype("string").equals(y.astype("string")) or
           (c in nums and np.array_equal(x[c].to_numpy(), pd.to_numeric(y, errors="coerce").to_numpy()))
           for c in cols):
        raise ValueError("Remove predictors that copy the target.")
    rows = np.flatnonzero(keep.to_numpy()) + 1
    data = x.assign(__dp_label__=y.to_numpy()) if "__dp_label__" not in x else None
    if data is None:
        raise ValueError("Rename the reserved column __dp_label__.")
    # Remove identical labelled examples before splitting to avoid exact copies across sets.
    mask = ~data.duplicated()
    x, y, rows = x[mask], y[mask], rows[mask.to_numpy()]
    if len(y) < 50 or (classification and y.value_counts().min() < 5):
        raise ValueError("Too few distinct examples after removing repeated feature/target rows.")
    if len(x) * (len(nums) + sum(x[c].nunique() for c in cats)) > 3000000:
        raise ValueError("Reduce the number of rows or categorical predictors.")
    a, b, u, v, _, test_rows = train_test_split(
        x, y, rows, test_size=.2, random_state=42, stratify=y if classification else None)
    if u.nunique() < 2 or a.isna().all().any():
        raise ValueError("Training needs target variation and observed values for every predictor.")
    prep = ColumnTransformer([
        ("numbers", make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                                  StandardScaler()), nums),
        ("categories", make_pipeline(SimpleImputer(strategy="most_frequent", keep_empty_features=True),
                                     OneHotEncoder(handle_unknown="ignore", sparse_output=False)), cats)])
    opts = dict(random_state=42)
    if classification:
        models = {"Logistic regression": LogisticRegression(max_iter=1500),
                  "Decision tree": DecisionTreeClassifier(min_samples_leaf=3, **opts),
                  "Random forest": RandomForestClassifier(n_estimators=60, **opts),
                  "Gradient boosting": GradientBoostingClassifier(n_estimators=50, **opts)}
        folds = StratifiedKFold(3, shuffle=True, **opts)
        metric, scoring = "Macro F1", "f1_macro"
    else:
        models = {"Linear regression": LinearRegression(),
                  "Decision tree": DecisionTreeRegressor(min_samples_leaf=3, **opts),
                  "Random forest": RandomForestRegressor(n_estimators=60, **opts),
                  "Gradient boosting": GradientBoostingRegressor(n_estimators=50, **opts)}
        folds = KFold(3, shuffle=True, **opts)
        metric, scoring = "MAE", "neg_mean_absolute_error"
    grid = configurations(classification, tune)
    scores, choices = [], {}
    with threadpool_limits(limits=1):
        for name, model in models.items():
            for params in [{}] + grid.get(name, []):
                variant = clone(model).set_params(**params)
                setting = ", ".join(f"{k}={v}" for k, v in params.items()) or "Standard"
                choices[name, setting] = variant
                values = cross_val_score(make_pipeline(prep, variant), a, u, scoring=scoring,
                                         cv=folds, error_score="raise")
                scores.append([name, values.mean() * (1 if classification else -1), values.std(), setting])
        board = pd.DataFrame(scores, columns=["Model", metric, "Fold SD", "Setting"]).sort_values(
            metric, ascending=not classification, kind="stable").reset_index(drop=True)
        winner = board.Model.iloc[0]
        pipe = make_pipeline(prep, choices[winner, board.Setting.iloc[0]]).fit(a, u)
        pred = pipe.predict(b)
    baseline = np.repeat(u.mode().iloc[0] if classification else u.median(), len(v))
    if classification:
        metrics = {"Macro F1": f1_score(v, pred, average="macro"), "Accuracy": accuracy_score(v, pred),
                   "Majority baseline F1": f1_score(v, baseline, average="macro")}
    else:
        metrics = {"MAE": mean_absolute_error(v, pred), "RMSE": root_mean_squared_error(v, pred),
                   "R²": r2_score(v, pred) if v.nunique() > 1 else np.nan,
                   "Median baseline MAE": mean_absolute_error(v, baseline)}
    test = pd.DataFrame({"Upload row": test_rows, "Actual": v.to_numpy(), "Prediction": pred})
    bounds = {c: (float(a[c].min()), float(a[c].max())) for c in nums}
    return dict(bounds=bounds, holdout=b.reset_index(drop=True), model=pipe, board=board, test=test, metrics=metrics, cols=cols, nums=nums,
                training=len(a), removed=int((~mask).sum()), missing=int((~keep).sum()),
                known={c: set(a[c].dropna()) for c in cats})


def predict(result, frame):
    if not 1 <= len(frame) <= 20000:
        raise ValueError("Provide 1–20,000 new rows.")
    x = prepare(frame, result["cols"], result["nums"])
    if x.isna().all(axis=1).any():
        raise ValueError("At least one row has no predictor values.")
    unknown = [c for c, known in result["known"].items() if not x[c].dropna().isin(known).all()]
    out = pd.DataFrame({"Input row": np.arange(1, len(x)+1),
                        "Prediction": result["model"].predict(x)})
    return out, unknown


def export(table):
    buf = BytesIO()
    opts = {"strings_to_formulas": False, "strings_to_urls": False}
    with pd.ExcelWriter(buf, engine="xlsxwriter", engine_kwargs={"options": opts}) as w:
        table.to_excel(w, sheet_name="Predictions", index=False)
        sheet = w.sheets["Predictions"]
        sheet.freeze_panes(1, 0)
        sheet.set_column(0, len(table.columns)-1, 22)
    return buf.getvalue()


def render_predictive(df, source):
    import streamlit as st
    import plotly.express as px

    st.info("Training uses the original upload without dashboard filters or workspace cleaning. "
            "Missing predictors are filled within training folds. Rows with missing targets and "
            "repeated predictor/target combinations are excluded.")
    st.caption("Use independent observations. Random splits are unsuitable for time series or repeated "
               "customers. Remove IDs, outcome proxies and any fields unavailable at prediction time.")
    target = st.selectbox("Target to predict", df.columns.tolist(), index=None)
    if target is None:
        return
    try:
        suggested, reason = suggest_task(df[target])
    except ValueError as exc:
        st.info(str(exc))
        return
    st.caption(f"Suggested task · {suggested}. {reason}")
    task = st.radio("Problem", [CLASS, REG], index=int(suggested == REG), horizontal=True,
                    key=f"problem_{source}_{target}")
    available = candidates(df, target)
    cols = st.multiselect("Predictors available before the outcome", available, default=available[:25],
                          max_selections=25, key=f"features_{source}_{target}")
    st.caption("Common identifiers, dates, constants, exact target copies and text fields with more "
               "than 40 values are hidden. Review the remaining predictors for leakage.")
    tune = st.checkbox("Tune hyperparameters", help="Compare extra settings within the training data. This takes longer.")
    if tune:
        size = 4 + sum(map(len, configurations(task == CLASS, True).values()))
        st.caption(f"{size} configurations · 3 folds each · same 20% test split reserved for evaluation.")
    key = (source, task, target, tuple(cols), tune)
    if st.session_state.get("dp_fit_key") != key:
        st.session_state.pop("dp_fit", None)
    if st.button("Compare models", disabled=not cols):
        st.session_state.pop("dp_fit", None)
        try:
            with st.spinner("Comparing four models with three training folds…"):
                st.session_state.dp_fit = train(df, target, cols, task, tune=tune)
                st.session_state.dp_fit_key = key
        except ValueError as exc:
            st.warning(str(exc))
    result = st.session_state.get("dp_fit")
    if result is None:
        return
    board, test = result["board"], result["test"]
    st.subheader("Selected model · " + board.Model.iloc[0])
    st.caption(f"{result['training']} training rows · {len(test)} test rows · "
               f"{result['missing']} missing labels · {result['removed']} repeated examples removed")
    st.caption("Highest mean macro F1 wins." if task == CLASS else "Lowest mean absolute error wins.")
    st.text("Winning configuration · " + board.Setting.iloc[0])
    if tune:
        standard = board.loc[board.Setting == "Standard"].iloc[0, 1]
        delta = abs(standard - board.iloc[0, 1])
        unit = "macro F1" if task == CLASS else "MAE"
        st.caption(f"Improvement over the best standard configuration · {delta:.4f} {unit} on training folds. "
                   "Other parameters retain their standard settings. Confirm performance on unseen data.")
    st.dataframe(board, hide_index=True)
    from agents.evaluation import decision, enrich, render_details
    positive, threshold = decision(result, task, key)
    test, metrics = enrich(result, positive, threshold)
    st.subheader("Held-out performance")
    for box, (label, value) in zip(st.columns(len(metrics)), metrics.items()):
        box.metric(label, f"{value:,.3f}" if np.isfinite(value) else "N/A")
    if task == CLASS:
        labels = result["model"].classes_.tolist()
        matrix = confusion_matrix(test.Actual, test.Prediction, labels=labels)
        fig = px.imshow(matrix, x=labels, y=labels, text_auto=True,
                        labels=dict(x="Predicted", y="Actual", color="Rows"))
        fig.update_xaxes(type="category")
        fig.update_yaxes(type="category")
    else:
        fig = px.scatter(test, x="Actual", y="Prediction")
        lo, hi = test.Actual.min(), test.Actual.max()
        fig.add_scatter(x=[lo, hi], y=[lo, hi], mode="lines", name="Perfect prediction")
    st.plotly_chart(fig)
    st.caption("The selected model stays fitted on training rows only. Repeated tuning against this "
               "test set can make the displayed performance optimistic.")
    render_details(result, test, metrics, task, target, positive, threshold)
    from agents.scenarios import render_scenarios
    render_scenarios(result, target, positive, threshold, key)
    st.download_button("Download test predictions", export(test), "DataPilot_Test.xlsx")
    st.subheader("Predict new rows")
    st.caption("Use the same predictor names. Extra columns are ignored. Output rows start at 1.")
    file = st.file_uploader("New observations", type=["csv", "xlsx"], key="dp_new_" + source)
    if file is not None:
        try:
            frame = read_frame(file)
            out, unknown = predict(result, frame)
            if task == CLASS:
                from agents.evaluation import probabilities
                x = prepare(frame, result["cols"], result["nums"])
                out = probabilities(result["model"], x, out, positive, threshold)
        except UploadError as exc:
            st.warning(str(exc))
            return
        except Exception:
            st.warning("Cannot score this file. Check predictor names, data types and file format.")
            return
        if unknown:
            st.warning("Unseen categories ignored by the encoder in " + ", ".join(map(str, unknown)))
        st.dataframe(out.head(100), hide_index=True)
        st.download_button("Download all predictions", export(out), "DataPilot_Predictions.xlsx")
