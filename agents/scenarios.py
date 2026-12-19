"""Compare hypothetical inputs using the existing fitted pipeline."""
import hashlib
import json

import numpy as np
import pandas as pd

from agents.evaluation import probabilities, report


def compare(fit, row, edits, focus=None, cutoff=None):
    positions = np.flatnonzero(fit["test"]["Upload row"].to_numpy() == row)
    if len(positions) != 1 or not 1 <= len(edits) <= 3:
        raise ValueError("Choose a test row and one to three scenarios.")
    base = fit["holdout"].iloc[positions]
    x = pd.concat([base] * (1 + len(edits)), ignore_index=True)
    warnings = []
    for i, changes in enumerate(edits, 1):
        for col, value in changes.items():
            if col not in fit["cols"]:
                raise ValueError("Unknown predictor.")
            if pd.isna(value):
                continue
            if col in fit["nums"]:
                value = float(value)
                if not np.isfinite(value):
                    raise ValueError("Enter finite numbers.")
                low, high = fit["bounds"][col]
                if not low <= value <= high:
                    warnings.append(f"Scenario {i} · {col} is outside the training range [{low:g}, {high:g}].")
            elif value not in fit["known"][col]:
                raise ValueError(f"Choose a training category for {col}.")
            x.at[i, col] = value
    names = ["Original"] + [f"Scenario {i}" for i in range(1, len(x))]
    model = fit["model"]
    out = pd.DataFrame({"Scenario": names, "Prediction": model.predict(x)})
    if hasattr(model, "classes_"):
        if focus not in model.classes_:
            raise ValueError("Choose a class to compare.")
        out = probabilities(model, x, out, focus, cutoff)
        score = out[f"P({focus})"] * 100
        out["Probability (%)"] = score
        out["Change (pp)"] = score - score.iloc[0]
    else:
        out["Change"] = out.Prediction - out.Prediction.iloc[0]
    inputs = x.T.reset_index(drop=True)
    inputs.columns = names
    inputs.insert(0, "Feature", list(x.columns))
    return out, inputs, warnings


def evidence(out):
    # No raw features, identifiers, target name or predicted class labels.
    cols = ["Probability (%)", "Change (pp)"] if "Change (pp)" in out else ["Prediction", "Change"]
    return out[["Scenario", *cols]].round(5).to_json(orient="records")


def render_scenarios(fit, target, focus, cutoff, key):
    import streamlit as st
    import plotly.express as px

    st.subheader("What-if scenario analysis")
    st.caption("Compare a held-out row with up to three alternatives. Changes affect only these "
               "predictions. The model stays fixed. Simulated differences cannot establish causes.")
    if not st.checkbox("Explore scenarios", key="dp_scenario_open"):
        return
    token = hashlib.sha256(repr(key).encode()).hexdigest()[:20]
    row = st.selectbox("Original upload row", sorted(fit["test"]["Upload row"].tolist()),
                       key="dp_base_" + token)
    pos = np.flatnonzero(fit["test"]["Upload row"].to_numpy() == row)[0]
    base = fit["holdout"].iloc[pos]
    prefix = f"dp_scenario_{token}_{row}_"
    count = st.radio("Number of scenarios", [1, 2, 3], horizontal=True, key=prefix+"count")
    selected = st.multiselect("Predictors to change", fit["cols"], default=fit["cols"][:4],
                              key=prefix+"cols")
    if not selected:
        st.info("Select at least one predictor.")
        return
    st.caption("Blank entries keep the original input. The fitted pipeline fills missing inputs. "
               "Check that the values make sense together.")
    boxes = st.columns(count)
    edits = []
    for i, box in enumerate(boxes, 1):
        box.markdown(f"**Scenario {i}**")
        changes = {}
        for col in selected:
            widget = prefix + str(i) + "_" + str(fit["cols"].index(col))
            value = base[col]
            if col in fit["nums"]:
                low, high = fit["bounds"][col]
                changes[col] = box.number_input(str(col), value=None, placeholder="Keep original",
                    help=f"Original {value} · training range {low:g} to {high:g}",
                    key=widget, format="%.6f")
            else:
                changes[col] = box.selectbox(str(col), sorted(fit["known"][col]), index=None,
                    placeholder="Keep original", help=f"Original {value}", key=widget)
        edits.append(changes)
    try:
        out, inputs, warnings = compare(fit, row, edits, focus, cutoff)
    except (ValueError, OverflowError) as exc:
        st.warning(str(exc))
        return
    for note in warnings:
        st.warning(note + " Interpret extrapolation cautiously.")
    st.dataframe(inputs.astype("string").fillna("(missing)"), hide_index=True)
    classification = focus is not None
    score = "Probability (%)" if classification else "Prediction"
    rule = "Model default" if cutoff is None else cutoff
    if classification:
        st.caption(f"Selected class · {focus} · decision rule · {rule}. "
                   "Changes are percentage points. Probabilities are estimates.")
    chart = px.bar(out, x="Scenario", y=score, text_auto=".2f",
                   color="Scenario", color_discrete_sequence=["#8294A6","#1FA895","#528CDD","#EAA53C"])
    chart.update_layout(showlegend=False)
    if classification:
        chart.update_yaxes(range=[0,100])
    st.plotly_chart(chart)
    st.dataframe(out, hide_index=True)
    settings = pd.DataFrame([{"Upload row":row, "Target":target, "Model":fit["board"].Model.iloc[0],
                              "Class":focus, "Decision rule":rule if classification else "N/A",
                              "Notes":"Hypothetical model outputs only. Blank inputs use fitted imputation.",
                              "Warnings":" ".join(warnings)}])
    st.caption("The workbook includes original and simulated predictor values for the selected row.")
    st.download_button("Download scenario report",
                       report({"Comparison":out, "Inputs":inputs, "Settings":settings}),
                       "DataPilot_Scenarios.xlsx")
    from agents.llm_provider import LLM_PROVIDER
    payload = evidence(out)
    with st.expander("Review predicted values shared with " + LLM_PROVIDER):
        st.json(json.loads(payload))
    if st.button("Interpret scenarios with AI"):
        from agents.analyst_agent import ask_llm
        try:
            st.text(ask_llm("In under 80 words of plain text compare the simulated model outputs "
                            "with Original. pp means percentage points. No causal claims, currency, "
                            "assumptions about desirability, or invented inputs. Suggest one validation check. "
                            + payload))
        except Exception:
            st.warning("AI unavailable. The comparison above remains available.")
