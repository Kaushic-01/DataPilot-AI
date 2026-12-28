import streamlit as st
from tools.dashboard_insights import render_insights
from tools.data_quality import render_quality
from tools.dashboard_filters import render_dashboard_filters, clear_selection, selected_rows
from tools.business_dashboard import render_business_dashboard
from agents.master_agent import run_master_agent
from agents.report_agent import (
    generate_excel_report,
    generate_pdf_report
)
from pathlib import Path
from io import BytesIO
from agents.sql_agent import (
    run_sql_agent,
    InsufficientDataError
)
from agents.chart_agent import (
    detect_chart_type,
    use_previous_result,
    generate_chart,
    prepare_chart_question,
    prepare_aggregated_chart_data
)
from agents.memory import (
    initialize_memory,
    save_conversation,
    get_history,
    clear_memory,
    resolve_question,
    compare_profit_margins
)

from agents.tool_router import run_agent

from tools.data_analysis import (
    numerical_analysis,
    categorical_analysis,
    detect_outliers,
    skewness_analysis,
    correlation_analysis,
    business_kpis,
    generate_insights
)
from agents.analyst_agent import (
    get_available_models,
    generate_ai_summary,
    ask_about_data,
    MODEL_NAME
)
from database.db_connection import (
    create_database,
    get_table_schema,
    preview_table,
    get_row_count,
    execute_query
)

from tools.visualization import (
    bar_chart,
    line_chart,
    pie_chart,
    donut_chart,
    histogram,
    scatter_plot,
    box_plot,
    correlation_heatmap,
    treemap,
    area_chart,
    recommend_charts
)

from tools.data_analysis import get_numeric_data

from tools.data_cleaning import (
    clean_column_names,
    remove_whitespace,
    remove_duplicates,
    fill_numerical_missing,
    fill_categorical_missing,
    remove_missing_rows,
    cleaning_report
)

from tools.session_data import read_upload
from tools.upload_limits import UploadError, SIZE_HINT
from tools.data_loader import (
    load_data,
    get_data_overview,
    get_column_info,
    get_statistics
)

import hashlib
from agents.llm_provider import LLM_PROVIDER
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="DataPilot AI | Intelligent Analytics", page_icon=":material/analytics:",
                   layout="wide", initial_sidebar_state="expanded")
from datapilot_login import require_login
require_login()

st.markdown("""
<style>
[data-testid="stMainBlockContainer"] {max-width:1560px;padding:4rem clamp(1rem,4vw,4rem) 3rem}
[data-testid="stSidebarUserContent"] {padding-top:.25rem}
.st-key-dp_nav [role="radiogroup"] label {padding:.28rem .55rem;border-radius:8px}
.st-key-dp_nav [role="radiogroup"] label:hover {background:#8094af18}
.st-key-dp_nav [role="radiogroup"] label:has(input:checked) {background:#23ad9926;box-shadow:inset 3px 0 #23ad99}
@media(max-width:720px){
 [data-testid="stMainBlockContainer"] {padding-inline:1rem}
 [data-testid="stMain"] h1 {font-size:1.8rem}
}
[data-testid="stSidebar"] {border-right:1px solid #8094af33}
[data-testid="stMetric"] {border:1px solid #8094af38;border-radius:14px;
padding:14px 16px;border-top:3px solid #23ad99;background:linear-gradient(135deg,#23ad9914,transparent)}
[data-testid="stMetricValue"] {font-size:clamp(1.15rem,2vw,1.85rem);font-weight:650}
[data-testid="stChatMessage"] {border:1px solid #859bb82b;border-radius:15px}
h1,h2,h3 {letter-spacing:-.025em}
.kicker {font-size:11px;letter-spacing:2px;font-weight:700;color:var(--primary-color)}

</style>""",unsafe_allow_html=True)

SECTIONS = {
    "Overview & data": ["Dashboard", "Data explorer", "Data profiling", "Data cleaning"],
    "Analysis & charts": ["Analytics", "Visual studio", "Time series", "Anomaly detection", "Business analytics"],
    "Models": ["Forecasting", "Customer segmentation", "Predictive analytics"],
    "SQL & AI": ["SQL workspace", "AI analyst"],
    "Reports & settings": ["Report centre", "Settings"],
}
state=st.session_state


def reset_workspace():
    """Discard results tied to the previous source, preserving navigation."""
    clear_selection()
    clear_memory()
    for key in ("dp_auto_note", "dp_chat_errors", "source_id", "dp_parsed", "recipe", "active_recipe", "dataset_fingerprint",
                "dp_export_context", "dp_fit", "dp_fit_key", "forecast_run",
                "dp_report_scope", "sql_editor", "natural_language_sql",
                "ai_question", "agent_question", "data_chat_input"):
        state.pop(key, None)
    for key in list(state):
        if str(key).startswith(("dp_review_", "dp_new_", "dp_scenario_", "dp_base_")):
            del state[key]


from tools.ui_helpers import show_table, style_chart

def dashboard(data, original, cleaning):

    # Preserve the complete active dataset before filtering
    active = data

    auto = st.toggle("Auto Dashboard", key="dp_auto_dashboard",
                     help="Suggest measures, charts and checks for this selection.")
    # Interactive dashboard filters
    data = render_dashboard_filters(data)

    if data.empty:

        st.warning(
            "No records match the selected filters. "
            "Change your selections or reset the filters."
        )

        return

    if not auto and st.toggle("Dashboard Builder", key="dp_builder"):
        from tools.dashboard_builder import render_builder
        render_builder(data, cleaning)
        return

    if auto:
        from tools.auto_dashboard import render_auto
        render_auto(data, len(active), cleaning)
        return

    # Calculate KPIs using filtered data
    fields = business_kpis(data)
    cards=list(fields.items()) or list(get_data_overview(data).items())[:4]
    for start in range(0,len(cards),5):
        row=cards[start:start+5]
        for box,(key,value) in zip(st.columns(len(row)),row):
            fmt=",.0f" if key in ("Unique Customers","Total Rows","Total Columns","Missing Values","Duplicate Rows") else ",.2f"
            box.metric(key,format(value,fmt)+("%" if "(%)" in key else ""))
    # Profit margin transparency
    if "Profit Margin (%)" in fields:

        margin_df = data.rename(
            columns=lambda col: str(col).strip().lower().replace(" ", "_")
        )

        if {"sales", "profit"}.issubset(margin_df.columns):

            complete_rows = len(
                margin_df[["sales", "profit"]].dropna()
            )

            excluded_rows = len(margin_df) - complete_rows

            if excluded_rows > 0:

                st.warning(
                    f"Profit margin is calculated using "
                    f"{complete_rows:,} of {len(margin_df):,} "
                    f"transactions. {excluded_rows:,} transactions "
                    "were excluded due to missing sales or profit "
                    "values. Displayed totals may therefore "
                    "produce a different margin."
                )

    left,right=st.columns([1.8,1])
    with left, st.container(border=True):
        st.subheader("Measure breakdown")
        measures=list(get_numeric_data(data).columns)
        labels=[col for col in data if col not in measures and 1<data[col].nunique()<=60]
        labels.sort(key=lambda c:(str(c).lower()!="category",data[c].nunique()))
        if measures:
            a,b,c=st.columns(3)
            metric=a.selectbox("Measure",measures)
            group=b.selectbox("Group by",labels or [None],format_func=lambda x:x or "Distribution")
            method=c.selectbox("Calculation",["Total","Average","Median"],disabled=group is None)
            if group is None:
                fig=px.histogram(data,x=metric,nbins=20)
            else:
                chart_data = data.copy()

                chart_data[group] = (
                    chart_data[group]
                    .astype("string")
                    .str.strip()
                    .replace("", pd.NA)
                    .fillna("Unknown")
                )

                series = chart_data.groupby(
                    group,
                    observed=True,
                    dropna=False
                )[metric]
                scores={"Total":lambda:series.sum(min_count=1),"Average":series.mean,"Median":series.median}[method]()
                scores=scores.dropna().nlargest(10).sort_values()
                fig=px.bar(x=scores.tolist(),y=scores.index.astype(str).tolist(),orientation="h",
                           labels={"x":str(metric),"y":str(group)},text_auto=",.2f")
                fig.update_yaxes(type="category")
                st.caption("Up to ten groups, ranked by the selected calculation.")
            fig.update_traces(marker_color="#23ad99")
            fig.update_layout(height=320,margin=dict(l=8,r=16,t=10,b=10))
            style_chart(fig)
            st.plotly_chart(fig,theme=None,width="stretch")
        else:
            st.info("No numeric measures found. Explore frequencies in Analytics.")
    # Data Quality Intelligence
        # Data Quality Intelligence
    with right, st.container(border=True):

        render_quality(
            data=data,
            original=original,
            active=active,
            cleaning=cleaning
        )

    # Advanced Business Dashboard
    render_business_dashboard(data)

    # Automated Business Insights
    render_insights(
        data=data,
        fields=fields,
        active_count=len(active)
    )

    # Dataset Preview
    st.subheader("First five records")

    show_table(
        data.head(),
        hide_index=True,
        width="stretch"
    )


def reports(data, name, cleaned, original):
    from tools.data_quality import quality_metrics
    selection = state.get("dp_selection", {})
    scope = st.radio("Report scope", ["Dashboard selection", "All active rows"],
                     horizontal=True, key="dp_report_scope")
    filtered = scope == "Dashboard selection"
    chosen = selection if filtered else {}
    rows = selected_rows(data, chosen)
    filters = " | ".join(f"{col} = {', '.join(values)}" for col, values in chosen.items())
    st.text(filters or "No filters applied")
    st.caption(f"Exporting {len(rows):,} of {len(data):,} active rows. Excel includes the selected records.")
    if rows.empty:
        state.exports = {}
        st.warning("No rows match. Adjust the dashboard filters or select all active rows.")
        return
    saved = state.get("dp_summary")
    summary = ""
    if saved and (filtered or not selection):
        if st.checkbox("Include the existing AI summary for these rows", value=False):
            from agents.report_layout import review_text
            import hashlib
            draft = review_text(saved[1])
            token = hashlib.sha256(repr((saved, chosen, state.source_id, state.recipe)).encode()).hexdigest()
            summary = st.text_area("Review and edit the AI draft before export", draft,
                                   height=240, key="dp_review_" + token).strip()
            st.caption("Check recommendations and estimates. Only the text above will be included.")
    context = (scope, filters, summary, state.source_id, state.recipe.copy())
    if state.get("dp_export_context") != context:
        state.exports = {}
        state.dp_export_context = context
    tag = "Filtered" if chosen else "Full"
    details = {"Scope": scope, "Filters": filters or "None",
               "Selected / active rows": f"{len(rows)} / {len(data)}",
               "Margin basis": "Only paired sales and profit values contribute to margins.",
               "Selection score": f"{quality_metrics(rows)[0]['Score']:.2f} / 100",
               "Score basis": "60% completeness and 40% row uniqueness. Filled values count as present."}
    if cleaned:
        details["Full data score before / after"] = (
            f"{quality_metrics(original)[0]['Score']:.2f} / {quality_metrics(data)[0]['Score']:.2f}")
    if summary:
        details["AI summary"] = summary
    for area,(label,ext,builder,mime,description) in zip(st.columns(2),[
        ("Excel workbook","xlsx",generate_excel_report,"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","Selected records, statistics and quality checks"),
        ("PDF summary","pdf",generate_pdf_report,"application/pdf","Printable overview, KPIs and distribution analysis")
    ]):
        with area,st.container(border=True):
            st.subheader(label)
            st.write(description)
            if st.button("Generate "+ext.upper(),key="build_"+ext,type="primary"):
                with st.spinner("Preparing "+label):
                    state.exports[ext] = builder(rows.copy(), name, cleaned, details=details)
            if ext in state.exports:
                st.download_button("Download "+ext.upper(),state.exports[ext],
                    file_name=f"DataPilot_{tag}.{ext}",mime=mime,on_click="ignore")


with st.sidebar:
    st.subheader(":material/analytics: DataPilot AI")
    compact = st.toggle("Quick navigation", key="dp_quick",
                        help="Search all 16 pages in one menu.")
    if compact:
        pages = {item: group for group, items in SECTIONS.items() for item in items}
        page = st.selectbox("Go to page", list(pages),
                            index=list(pages).index(state.get("dp_last_page", "Dashboard")),
                            key="dp_jump")
        section = pages[page]
    else:
        if "dp_section" not in state and "dp_last_page" in state:
            state.dp_section = next(group for group, items in SECTIONS.items()
                                    if state.dp_last_page in items)
            state.dp_page = state.dp_last_page
        section = st.selectbox("Workspace", list(SECTIONS), key="dp_section")
        if state.get("dp_page") not in SECTIONS[section]:
            state.dp_page = SECTIONS[section][0]
        with st.container(key="dp_nav"):
            page = st.radio("Navigation", SECTIONS[section], key="dp_page", label_visibility="collapsed")
    state.dp_last_page = page
    joining = st.checkbox("Join datasets", key="dp_join_mode",
                          help="Switching source modes clears current results. Save exports first.")
    db_mode = not joining and st.checkbox("Use database", key="dp_database_mode",
        help="Switching sources or refreshing clears results. Save exports first.")
    if not db_mode:
        state.pop("db_snapshot", None)
        state.pop("db_catalog", None)
    if db_mode:
        from database.sources import picker
        db_result = picker(st)
        uploaded_file = None
    elif joining:
        files = st.file_uploader("Tables to join", type=["csv", "xlsx"], accept_multiple_files=True)
        uploaded_file = None
    else:
        uploaded_file = st.file_uploader("Data source", type=["csv", "xlsx"],
                                     help="CSV or the first worksheet of an Excel workbook. " + SIZE_HINT)
    if LLM_PROVIDER == "groq":
        st.caption("AI uses Groq (cloud). AI requests may include questions, column names, "
                   "values and summaries. Remove sensitive data before using AI.")
    else:
        st.caption("AI uses Ollama. Check the configured server before sharing sensitive data.")
    st.divider()

    from tools.colour_theme import choose_colour
    choose_colour()

    st.caption("Developed by Kaushic Krishnamurthy")

    st.markdown(
        "[GitHub Repository](https://github.com/Kaushic-01/DataPilot-AI)"
    )


# Sample dataset configuration
SAMPLE_PATH = (
    Path(__file__).resolve().parent
    / "data"
    / "dirty_sales.csv"
)

if "demo_mode" not in st.session_state:
    st.session_state.demo_mode = False


if joining or db_mode:
    state.demo_mode = False

# Prioritise user-uploaded files
if uploaded_file is not None:
    st.session_state.demo_mode = False


# Load sample dataset
if st.session_state.demo_mode and uploaded_file is None:

    if SAMPLE_PATH.is_file():

        uploaded_file = BytesIO(
            SAMPLE_PATH.read_bytes()
        )

        uploaded_file.name = "dirty_sales.csv"

        st.sidebar.success("Sample dataset active")

        if st.sidebar.button(
            "Exit Demo Mode",
            use_container_width=True
        ):
            st.session_state.demo_mode = False
            reset_workspace()
            st.rerun()

    else:
        st.error("Sample dataset could not be found.")
        st.session_state.demo_mode = False

# Settings, the welcome screen and invalid uploads can all stop the run early.
source = None
if uploaded_file is not None:
    source = (uploaded_file.name, hashlib.sha256(uploaded_file.getbuffer()).hexdigest())
if db_mode:
    if db_result is None:
        if state.get("source_id") is not None:
            reset_workspace()
        st.info("Choose a connection and click Load or refresh table in the sidebar.")
        st.stop()
    from types import SimpleNamespace
    table_name, merged, token = db_result
    uploaded_file = SimpleNamespace(name=f"Database · {table_name}")
    source = (uploaded_file.name, token)
if joining:
    from tools.relationships import builder, export
    from types import SimpleNamespace
    if not 2 <= len(files) <= 5 or sum(f.size for f in files) > 20 * 1024**2:
        state.pop("dp_join_result", None)
        if state.get("source_id") is not None:
            reset_workspace()
        builder(files, "")
        st.stop()
    identities = [(f.name, hashlib.sha256(f.getbuffer()).hexdigest()) for f in files]
    token = hashlib.sha256(repr(identities).encode()).hexdigest()
    saved = state.get("dp_join_result")
    if saved is None or saved[0] != token:
        state.pop("dp_join_result", None)
        if state.get("source_id") is not None:
            reset_workspace()
        try:
            builder(files, token)
        except UploadError as exc:
            st.warning(str(exc))
            st.stop()
        except OverflowError:
            st.warning("Join too large. Reduce the number of rows or columns, or use more specific keys.")
            st.stop()
        except Exception:
            st.warning("Could not combine these files. Check headers, file formats and table limits.")
            st.stop()
    _, merged, steps = saved
    uploaded_file = SimpleNamespace(name="Merged.xlsx")
    source = (uploaded_file.name, hashlib.sha256(repr((token, steps)).encode()).hexdigest())
    st.sidebar.success(f"Merged · {len(merged):,} rows · {len(merged.columns)} columns")
    with st.sidebar.expander("Relationships and export"):
        st.text(steps[0])
        for file, a, b, how in steps[1:]:
            st.text(f"{how.title()} · {file} · {a} = {b}")
        st.caption("Download includes all merged rows before cleaning or dashboard filters.")
        st.download_button("Download merged Excel", lambda: export(merged), "Merged.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           on_click="ignore")
        if st.button("Rebuild relationships"):
            state.pop("dp_join_result", None)
            reset_workspace()
            st.rerun()
else:
    state.pop("dp_join_result", None)
if state.get("source_id") is not None and state.source_id != source:
    reset_workspace()

if page=="Settings":
    st.title("Settings")
    st.subheader("AI Model")
    st.code(MODEL_NAME)
    st.caption("Configure the AI model through environment settings.")
    if st.button("Check AI Connection"):
        try:
            models=get_available_models()
            st.write(models)
            if MODEL_NAME in models:
                st.success("Configured model is available.")
            else:
                st.warning("Configured model was not found.")
        except Exception:
            st.error("Connection failed. Check the AI provider settings and credentials.")
    if st.button("Clear chat history"):
        clear_memory()
        st.success("History cleared.")
    st.stop()

if uploaded_file is None:

    st.title("Start your analysis")
    st.write("Choose a dataset to open **" + page + "**. Switch tools from the Workspace menu.")
    left, right = st.columns(2)
    with left.container(border=True):
        st.subheader(":material/storefront: Explore retail sales")
        st.write("Try the sample data to explore sales, profit and customer trends.")
        if st.button("Try Sample Dataset", type="primary", width="stretch"):
            st.session_state.demo_mode = True
            st.rerun()
    with right.container(border=True):
        st.subheader(":material/upload_file: Use your own data")
        st.write("Open **Data source** in the sidebar and choose a CSV or XLSX file.")
        st.caption("For Excel files, DataPilot reads the first worksheet.")
    st.divider()

    st.subheader("Explore the workspace")

    col1, col2, col3 = st.columns(3)

    with col1:
        with st.container(border=True):
            st.markdown("### 01 · Prepare")
            st.write(
                "Identify missing values, remove "
                "duplicates and improve data quality."
            )

    with col2:
        with st.container(border=True):
            st.markdown("### 02 · Analyse")
            st.write(
                "Explore KPIs, generate SQL queries "
                "and ask AI-powered business questions."
            )

    with col3:
        with st.container(border=True):
            st.markdown("### 03 · Report")
            st.write(
                "Create interactive charts and "
                "download Excel and PDF reports."
            )

    st.divider()

    st.caption(
        "Privacy notice: AI-powered features may send "
        "questions and dataset information to an "
        "external AI provider. Avoid uploading "
        "confidential or sensitive information."
    )

    st.stop()

try:
    df = merged.copy() if joining or db_mode else read_upload(state, source, uploaded_file, load_data)
    if df.empty:
        st.warning("This file has no data rows.")
        st.stop()
    defaults=dict(standardize=False,whitespace=False,duplicates=False,missing_rows=False,
                  numerical_method="None",categorical_method="None",apply=False)
    if state.get("source_id")!=source:
        state.source_id=source
        state.recipe=defaults.copy()
        clear_selection()
        clear_memory()
    st.caption(f"{section}  /  {page}")
    st.title(page)
    if page=="Data cleaning":
        st.caption("Save changes to apply them across the workspace. The uploaded file stays intact.")
        cfg=state.recipe
        with st.form("clean_"+source[1]):
            a,b=st.columns(2)
            standardize=a.checkbox("Standardize column names",value=cfg["standardize"])
            whitespace=a.checkbox("Remove extra spaces",value=cfg["whitespace"])
            duplicates=a.checkbox("Remove duplicate rows",value=cfg["duplicates"])
            missing_rows=a.checkbox("Drop remaining incomplete rows",value=cfg["missing_rows"])
            num=["None","Mean","Median","Zero"]
            cat=["None","Mode","Unknown"]
            numerical_method=b.selectbox("Numeric missing values",num,index=num.index(cfg["numerical_method"]))
            categorical_method=b.selectbox("Text missing values",cat,index=cat.index(cfg["categorical_method"]))
            b.caption("Filling values affects all eligible columns. Review IDs and financial fields.")
            apply_cleaning=st.toggle("Use cleaned data",value=cfg["apply"])
            if st.form_submit_button("Save changes",type="primary"):
                state.recipe=dict(standardize=standardize,whitespace=whitespace,duplicates=duplicates,
                    missing_rows=missing_rows,numerical_method=numerical_method,
                    categorical_method=categorical_method,apply=apply_cleaning)
    opts=state.recipe
    standardize,whitespace,duplicates,missing_rows,numerical_method,categorical_method,apply_cleaning=[opts[k] for k in defaults]
    if state.get("active_recipe")!=opts:
        clear_selection()
        state.active_recipe=opts.copy()
    cleaned_df=df.copy()
    if apply_cleaning:
        # Standardize column names
        if standardize:
            cleaned_df = clean_column_names(
                cleaned_df
            )
        # Remove unnecessary spaces
        if whitespace:
            cleaned_df = remove_whitespace(
                cleaned_df
            )
        # Remove duplicates
        if duplicates:
            cleaned_df = remove_duplicates(
                cleaned_df
            )
        # Numerical treatment
        cleaned_df = fill_numerical_missing(
            cleaned_df,
            numerical_method
        )
        # Categorical treatment
        cleaned_df = fill_categorical_missing(
            cleaned_df,
            categorical_method
        )
        # Remove remaining incomplete rows
        if missing_rows:
            cleaned_df = remove_missing_rows(
                cleaned_df
            )
    analysis_df=cleaned_df
    mode="Cleaned" if apply_cleaning else "Original"
    st.sidebar.caption(f"{len(df):,} uploaded rows  ·  {len(analysis_df):,} active")
    st.caption(f"{mode}  ·  {uploaded_file.name}  ·  {len(analysis_df):,} rows  ·  {analysis_df.shape[1]} columns")
    if apply_cleaning and (numerical_method!="None" or categorical_method!="None"):
        st.caption("Missing-value treatment is enabled. Totals may include estimates.")
    if page=="Data cleaning":
        if apply_cleaning:
            st.success("Cleaning operations completed!")
            # Cleaning report
            st.subheader("Before vs After Cleaning")
            report = cleaning_report(
                df,
                cleaned_df
            )
            show_table(
                report,
                width="stretch",
                hide_index=True
            )
            # KPI Cards
            c1, c2, c3 = st.columns(3)
            c1.metric(
                "Rows Removed",
                len(df) - len(cleaned_df)
            )
            c2.metric(
                "Remaining Missing Values",
                int(cleaned_df.isnull().sum().sum())
            )
            c3.metric(
                "Remaining Duplicates",
                int(cleaned_df.duplicated().sum())
            )
            st.divider()
            # Cleaned dataset preview
            st.subheader("Cleaned Dataset")
            show_table(
                cleaned_df.head(50),
                width="stretch"
            )
            if cleaned_df.empty:
                st.warning(
                    "No rows remain after cleaning."
                )
            else:
                # Download cleaned dataset
                csv = cleaned_df.to_csv(
                    index=False
                ).encode("utf-8-sig")
                st.download_button(
                    label="Download Cleaned Dataset",
                    data=csv,
                    file_name="cleaned_dataset.csv",
                    mime="text/csv"
                )
        else:
            show_table(get_column_info(df),hide_index=True,width="stretch")
        st.stop()
    if analysis_df.empty:
        st.warning("No rows remain. Change the settings in Data cleaning.")
        st.stop()
    if page=="Dashboard":
                dashboard(
            data=analysis_df,
            original=df,
            cleaning=apply_cleaning
        )
    elif page=="Data profiling":
        from agents.profiling import render_profile
        render_profile(analysis_df, mode)
    elif page=="Data explorer":
        df=analysis_df
        overview=get_data_overview(df)
        tab1,tab2,tab3,tab4=st.tabs(["Preview","Columns","Statistics","Data types"])
        # Dataset preview
        with tab1:
            st.subheader("Dataset Preview")
            show_table(
                df.head(20),
                width="stretch"
            )
        # Column information
        with tab2:
            st.subheader("Column Analysis")
            show_table(
                get_column_info(df),
                width="stretch"
            )
        # Statistical summary
        with tab3:
            st.subheader("Descriptive Statistics")
            show_table(
                get_statistics(df).astype(str),
                width="stretch"
            )
        # Data types
        with tab4:
            left, right = st.columns(2)
            with left:
                st.subheader("Numerical Columns")
                st.write(
                    overview["Numerical Columns"]
                )
            with right:
                st.subheader("Categorical Columns")
                st.write(
                    overview["Categorical Columns"]
                )
    elif page=="Predictive analytics":
        from agents.predictive import render_predictive
        render_predictive(df, source[1])
    elif page=="Customer segmentation":
        from agents.segmentation import render_segments
        render_segments(analysis_df, apply_cleaning)
    elif page=="Forecasting":
        from agents.forecasting import render_forecast
        render_forecast(analysis_df, apply_cleaning)
    elif page=="Time series":
        from agents.time_series import render_series
        render_series(analysis_df, apply_cleaning)
    elif page=="Business analytics":
        from agents.business import render_business
        render_business(analysis_df, apply_cleaning)
    elif page=="Anomaly detection":
        from agents.anomaly_agent import render_anomalies
        render_anomalies(analysis_df, apply_cleaning)
    elif page=="Analytics":
        # Business KPIs
        st.subheader("Business KPIs")
        kpis = business_kpis(analysis_df)
        if kpis:
            # Validate profit margin coverage
            if "Profit Margin (%)" in kpis:

                margin_df = analysis_df.copy()

                margin_df.columns = [
                    str(col).strip().lower().replace(" ", "_")
                    for col in margin_df.columns
                ]

                if {"sales", "profit"}.issubset(margin_df.columns):

                    complete_rows = len(
                        margin_df[["sales", "profit"]].dropna()
                    )

                    excluded_rows = len(margin_df) - complete_rows

                    if excluded_rows > 0:

                        st.warning(
                            f"Profit margin is calculated using "
                            f"{complete_rows:,} of {len(margin_df):,} "
                            f"transactions. {excluded_rows:,} rows "
                            "were excluded because sales or profit "
                            "values are missing. Displayed totals "
                            "may therefore produce a different margin."
                        )

            kpi_items = list(kpis.items())
            for i in range(0, len(kpi_items), 4):
                row = kpi_items[i:i + 4]
                cols = st.columns(len(row))
                for col, (name, value) in zip(
                    cols, row
                ):
                    if "(%)" in name:
                        col.metric(
                            name,
                            f"{value:,.2f}%"
                        )
                    elif name == "Unique Customers":
                        col.metric(
                            name,
                            f"{value:,}"
                        )
                    else:
                        col.metric(
                            name,
                            f"{value:,.2f}"
                        )
        else:
            st.info(
                "No supported business KPI columns detected."
            )
        st.divider()
        # Numerical Analysis
        with st.expander(
            "1. Numerical Analysis",
            expanded=True
        ):
            numerical = numerical_analysis(
                analysis_df
            )
            if numerical.empty:
                st.info("No numerical measures found.")
            else:
                show_table(
                    numerical,
                    width="stretch"
                )
        # Categorical Analysis
        with st.expander(
            "2. Categorical Analysis"
        ):
            categorical = categorical_analysis(
                analysis_df
            )
            if categorical.empty:
                st.info("No categorical values found.")
            else:
                show_table(
                    categorical,
                    width="stretch",
                    hide_index=True
                )
        # Outlier Detection
        with st.expander(
            "3. Outlier Detection"
        ):
            st.write(
                "Outliers are detected using the IQR method."
            )
            outliers = detect_outliers(
                analysis_df
            )
            if outliers.empty:
                st.info("No numerical data available.")
            else:
                show_table(
                    outliers,
                    width="stretch",
                    hide_index=True
                )
                total_outliers = int(
                    outliers["Outlier Count"].sum()
                )
                st.metric(
                    "Total Outlier Cells",
                    total_outliers
                )
        # Skewness Analysis
        with st.expander(
            "4. Skewness Analysis"
        ):
            skewness = skewness_analysis(
                analysis_df
            )
            if skewness.empty:
                st.info("No numerical data available.")
            else:
                show_table(
                    skewness,
                    width="stretch",
                    hide_index=True
                )
        # Correlation Analysis
        with st.expander(
            "5. Correlation Analysis"
        ):
            correlation = correlation_analysis(
                analysis_df
            )
            if correlation.empty:
                st.info(
                    "At least two numerical measures "
                    "are required."
                )
            else:
                show_table(
                    correlation,
                    width="stretch"
                )
                st.caption(
                    "Correlation measures linear association."
                )
        st.divider()
        # Automated observations
        st.subheader("Automated Insights")
        insights = generate_insights(
            analysis_df
        )
        for insight in insights:
            st.info(insight)
    elif page=="Visual studio":
        # Use the same dataset as EDA
        viz_df = analysis_df.copy()
        # Identify columns
        numeric_columns = get_numeric_data(
            viz_df
        ).columns.tolist()
        categorical_columns = viz_df.select_dtypes(
            include=["object", "string", "category"]
        ).columns.tolist()
        all_columns = viz_df.columns.tolist()
        # Chart recommendations
        with st.expander(
            "Recommended Visualisations"
        ):
            recommendations = recommend_charts(
                viz_df
            )
            if recommendations:
                for recommendation in recommendations:
                    st.write(
                        "•", recommendation
                    )
            else:
                st.info(
                    "No recommendations available."
                )
        st.divider()
        # Chart selection
        chart_type = st.selectbox(
            "Select Chart Type",
            [
                "Bar Chart",
                "Line Chart",
                "Pie Chart",
                "Donut Chart",
                "Histogram",
                "Scatter Plot",
                "Box Plot",
                "Correlation Heatmap",
                "Treemap",
                "Area Chart"
            ]
        )
        fig = None
        try:
            if not numeric_columns:
                st.warning(
                    "No numerical measures were detected."
                )
            # Aggregated charts
            elif chart_type in [
                "Bar Chart",
                "Line Chart",
                "Pie Chart",
                "Donut Chart",
                "Treemap",
                "Area Chart"
            ]:
                col1, col2, col3 = st.columns(3)
                with col1:
                    y = st.selectbox(
                        "Measure (Y-axis)",
                        numeric_columns
                    )
                x_options = [
                    col for col in all_columns
                    if col != y
                ]
                with col2:
                    x = st.selectbox(
                        "Dimension (X-axis)",
                        x_options
                    )
                with col3:
                    if chart_type in [
                        "Pie Chart",
                        "Donut Chart",
                        "Treemap"
                    ]:
                        aggregation_options = [
                            "Sum",
                            "Count"
                        ]
                    else:
                        aggregation_options = [
                            "Sum",
                            "Average",
                            "Median",
                            "Count",
                            "Maximum",
                            "Minimum"
                        ]
                    aggregation = st.selectbox(
                        "Aggregation",
                        aggregation_options
                    )
                if not x_options:
                    st.warning(
                        "A second column is required."
                    )
                else:
                    if viz_df[x].nunique() > 50:
                        st.warning(
                            "This dimension has many unique "
                            "values. The chart may be crowded."
                        )
                    if chart_type == "Bar Chart":
                        fig = bar_chart(
                            viz_df, x, y, aggregation
                        )
                    elif chart_type == "Line Chart":
                        fig = line_chart(
                            viz_df, x, y, aggregation
                        )
                    elif chart_type == "Pie Chart":
                        fig = pie_chart(
                            viz_df, x, y, aggregation
                        )
                    elif chart_type == "Donut Chart":
                        fig = donut_chart(
                            viz_df, x, y, aggregation
                        )
                    elif chart_type == "Treemap":
                        fig = treemap(
                            viz_df, x, y, aggregation
                        )
                    elif chart_type == "Area Chart":
                        fig = area_chart(
                            viz_df, x, y, aggregation
                        )
            # Histogram
            elif chart_type == "Histogram":
                column = st.selectbox(
                    "Select Numerical Column",
                    numeric_columns
                )
                bins = st.slider(
                    "Number of Bins",
                    min_value=5,
                    max_value=100,
                    value=20
                )
                fig = histogram(
                    viz_df, column, bins
                )
            # Scatter Plot
            elif chart_type == "Scatter Plot":
                if len(numeric_columns) < 2:
                    st.warning(
                        "Select a dataset with at least "
                        "two numerical measures."
                    )
                else:
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        x = st.selectbox(
                            "X-axis",
                            numeric_columns
                        )
                    with col2:
                        y = st.selectbox(
                            "Y-axis",
                            [
                                col for col in numeric_columns
                                if col != x
                            ]
                        )
                    with col3:
                        color = st.selectbox(
                            "Colour By",
                            [None] + categorical_columns
                        )
                    fig = scatter_plot(
                        viz_df, x, y, color
                    )
            # Box Plot
            elif chart_type == "Box Plot":
                col1, col2 = st.columns(2)
                with col1:
                    y = st.selectbox(
                        "Numerical Column",
                        numeric_columns
                    )
                with col2:
                    x = st.selectbox(
                        "Group By",
                        [None] + categorical_columns
                    )
                fig = box_plot(
                    viz_df, y, x
                )
            # Correlation Heatmap
            elif chart_type == "Correlation Heatmap":
                if len(numeric_columns) >= 2:
                    fig = correlation_heatmap(
                        viz_df
                    )
                else:
                    st.warning(
                        "At least two numerical "
                        "measures are required."
                    )
            # Display chart
            if fig is not None:
                fig.update_layout(
                    height=550,
                    title_font_size=22,
                    margin=dict(
                        l=40,
                        r=40,
                        t=80,
                        b=40
                    )
                )
                style_chart(fig)
                st.plotly_chart(
                    fig,theme=None,
                    width="stretch",
                    config={
                        "displaylogo": False,
                        "scrollZoom": True
                    }
                )
                # Download interactive HTML chart
                chart_html = fig.to_html(
                    include_plotlyjs=True
                )
                st.download_button(
                    label="Download Interactive Chart",
                    data=chart_html,
                    file_name="interactive_chart.html",
                    mime="text/html"
                )
        except Exception:
            st.error(
                "Could not generate the chart. Check the selected columns and types."
            )
    elif page=="SQL workspace":
        mode=st.radio("Query method",["SQL editor","Ask in English"],horizontal=True)
        if mode=="SQL editor":
            sql_df = analysis_df.copy()
            if apply_cleaning:
                st.success(
                    "SQL is using the cleaned dataset."
                )
            else:
                st.info(
                    "SQL is using the original dataset."
                )
            # Create database
            engine = create_database(sql_df)
            try:
                # Database information
                c1, c2, c3 = st.columns(3)
                c1.metric(
                    "Database",
                    "SQLite"
                )
                c2.metric(
                    "Total Rows",
                    get_row_count(engine)
                )
                c3.metric(
                    "Total Columns",
                    sql_df.shape[1]
                )
                st.divider()
                st.subheader("Database Information")
                st.code(
                    "Table Name: dataset",
                    language="text"
                )
                # Show schema
                with st.expander("View Table Schema"):
                    schema = get_table_schema(engine)
                    show_table(
                        schema,
                        width="stretch",
                        hide_index=True
                    )
                # Preview SQL data
                with st.expander("Preview SQL Table"):
                    preview = preview_table(engine)
                    show_table(
                        preview,
                        width="stretch",
                        hide_index=True
                    )
                st.divider()
                # SQL editor
                st.subheader("SQL Query Editor")
                st.caption(
                    "Only read-only SELECT and WITH "
                    "queries are supported."
                )
                default_query = """SELECT *
FROM dataset
LIMIT 10;"""
                query = st.text_area(
                    "Enter your SQL query",
                    value=default_query,
                    height=200,
                    key="sql_editor"
                )
                # Execute SQL
                if st.button(
                    "Execute Query",
                    type="primary"
                ):
                    try:
                        result, truncated = execute_query(
                            engine,
                            query
                        )
                        st.success(
                            "Query executed successfully!"
                        )
                        st.subheader("Query Results")
                        r1, r2 = st.columns(2)
                        r1.metric(
                            "Rows Displayed",
                            result.shape[0]
                        )
                        r2.metric(
                            "Columns Returned",
                            result.shape[1]
                        )
                        if truncated:
                            st.warning(
                                "Only the first 1,000 rows "
                                "are displayed and exported."
                            )
                        show_table(
                            result,
                            width="stretch",
                            hide_index=True
                        )
                        csv = result.to_csv(
                            index=False
                        ).encode("utf-8-sig")
                        st.download_button(
                            label="Download Query Results",
                            data=csv,
                            file_name="sql_results.csv",
                            mime="text/csv",
                            on_click="ignore"
                        )
                    except Exception:
                        st.error(
                            "Query failed. Check the SQL syntax and column names."
                        )
            finally:
                engine.dispose()
        else:
            sql_agent_df = analysis_df.copy()
            # Dataset status
            if apply_cleaning:
                st.success(
                    "Using cleaned dataset."
                )
                st.caption(
                    "Results may include imputed values."
                )
            else:
                st.info(
                    "Using original dataset."
                )
            # Database information
            c1, c2, c3 = st.columns(3)
            c1.metric(
                "Database",
                "SQLite"
            )
            c2.metric(
                "Rows",
                len(sql_agent_df)
            )
            c3.metric(
                "Columns",
                sql_agent_df.shape[1]
            )
            st.divider()
            # Available columns
            with st.expander(
                "View Available Columns"
            ):
                st.write(
                    sql_agent_df.columns.tolist()
                )
            # Example questions
            with st.expander(
                "Example Business Questions"
            ):
                st.write(
                    "1. Calculate total sales and total profit."
                )
                st.write(
                    "2. Compare sales across categories."
                )
                st.write(
                    "3. Which city generates the highest sales?"
                )
                st.write(
                    "4. Find customers with above-average sales."
                )
                st.write(
                    "5. Calculate profit margin by category."
                )
                st.write(
                    "6. Rank customers by sales."
                )
                st.write(
                    "7. Calculate category-wise sales contribution."
                )
            st.subheader("Ask a Business Question")
            sql_question = st.text_area(
                "Enter your question",
                placeholder=(
                    "Calculate total sales, total profit "
                    "and profit margin for each category."
                ),
                height=120,
                key="natural_language_sql"
            )
            # Execute agent
            if st.button(
                "Generate and Execute SQL",
                type="primary"
            ):
                if not sql_question.strip():
                    st.warning(
                        "Please enter a question."
                    )
                else:
                    try:
                        with st.spinner(
                            "Understanding your question "
                            "and generating SQL..."
                        ):
                            response = run_sql_agent(
                                sql_agent_df,
                                sql_question
                            )
                        result = response["result"]
                        for warning in response.get(
                            "warnings", []
                        ):
                            st.warning(warning)
                        st.success(
                            "SQL query executed successfully!"
                        )
                        # Show generated SQL
                        st.subheader("Generated SQL Query")
                        st.code(
                            response["sql"],
                            language="sql"
                        )
                        # Display explanation
                        st.subheader("Query Explanation")
                        st.info(
                            response["explanation"]
                        )
                        st.divider()
                        # Display results
                        st.subheader("Calculated Results")
                        r1, r2 = st.columns(2)
                        r1.metric(
                            "Rows Displayed",
                            result.shape[0]
                        )
                        r2.metric(
                            "Columns Returned",
                            result.shape[1]
                        )
                        if response["truncated"]:
                            st.warning(
                                "Showing the first 1,000 rows."
                            )
                        if result.empty:
                            st.info(
                                "No matching records found."
                            )
                        else:
                            show_table(
                                result,
                                width="stretch",
                                hide_index=True
                            )
                            # Download query results
                            st.download_button(
                                label="Download SQL Results",
                                data=result.to_csv(
                                    index=False
                                ).encode("utf-8-sig"),
                                file_name="ai_sql_results.csv",
                                mime="text/csv",
                                on_click="ignore"
                            )
                        # Download generated SQL
                        st.download_button(
                            label="Download Generated SQL",
                            data=response["sql"],
                            file_name="generated_query.sql",
                            mime="text/plain",
                            on_click="ignore"
                        )
                    except InsufficientDataError:
                        st.warning(
                            "Insufficient data for this question."
                        )
                        st.info(
                            "Try asking a question using "
                            "the available columns."
                        )
                        st.write(
                            "Available Columns",
                            sql_agent_df.columns.tolist()
                        )
                    except Exception:
                        st.error(
                            "Could not generate or run SQL. Check the question and provider settings."
                        )
            st.caption(
                "Review generated SQL before relying "
                "on the results for business decisions."
            )
    elif page=="Report centre":
        reports(analysis_df,uploaded_file.name,apply_cleaning,df)
    elif page=="AI analyst":
        mode=st.radio("Mode",["Chat with data","AI assistant","Tool inspector","Root cause analysis"],horizontal=True)
        if mode=="Root cause analysis":
            from agents.driver_agent import render_drivers
            render_drivers(analysis_df)
        elif mode=="AI assistant":
            ai_df = analysis_df.copy()
            ai_kpis = business_kpis(ai_df)
            # Dataset information
            col1, col2, col3 = st.columns(3)
            col1.metric(
                "AI Model",
                MODEL_NAME
            )
            col2.metric(
                "Total Records",
                len(ai_df)
            )
            col3.metric(
                "Total Features",
                ai_df.shape[1]
            )
            if apply_cleaning:
                st.success(
                    "AI is using the cleaned dataset."
                )
                st.caption(
                    "Calculated results may include "
                    "imputed values."
                )
            else:
                st.info(
                    "AI is using the original dataset."
                )
            st.divider()
            # Check Ollama connection
            if st.button("Check AI Connection"):
                try:
                    models = get_available_models()
                    if MODEL_NAME in models:
                        st.success(
                            f"{MODEL_NAME} is available."
                        )
                    else:
                        st.warning(
                            f"{MODEL_NAME} is unavailable. Check your AI provider settings."
                        )
                    st.write("Available Models", models)
                except Exception:
                    st.error(
                        "Connection failed. Check the AI provider settings and credentials."
                    )
            st.divider()
            # AI Report Generation
            st.subheader("AI-Powered Business Report")
            st.write(
                "Generate an automated business analysis "
                "report using your dataset statistics."
            )
            if st.button(
                "Generate AI Report",
                type="primary"
            ):
                try:
                    with st.spinner(
                        "AI is analysing your dataset..."
                    ):
                        report = generate_ai_summary(
                            ai_df,
                            ai_kpis
                        )
                    st.success(
                        "AI report generated successfully!"
                    )
                    st.markdown(report)
                    st.download_button(
                        label="Download AI Report",
                        data=report,
                        file_name="AI_Business_Report.md",
                        mime="text/markdown",
                        on_click="ignore"
                    )
                except Exception:
                    st.error(
                        "Could not generate the AI report. Check provider settings and retry."
                    )
            st.divider()
            # Ask questions
            st.subheader("Ask Questions About Your Data")
            question = st.text_input(
                "Enter your question",
                placeholder="What is the total sales?",
                key="ai_question"
            )
            if st.button("Ask AI"):
                if question.strip():
                    try:
                        with st.spinner(
                            "AI is thinking..."
                        ):
                            answer = ask_about_data(
                                ai_df,
                                ai_kpis,
                                question
                            )
                        st.markdown("### AI Response")
                        st.markdown(answer)
                    except Exception:
                        st.error(
                            "Could not retrieve an AI response. Try again."
                        )
                else:
                    st.warning(
                        "Please enter a question."
                    )
            st.caption(
                "AI-generated responses should be "
                "verified against the original data."
            )
        elif mode=="Tool inspector":
            st.write(
                "Ask a question and let the agent "
                "select and execute an analytical tool."
            )
            agent_df = analysis_df.copy()
            if apply_cleaning:
                st.success(
                    "Agent is using the cleaned dataset."
                )
            else:
                st.info(
                    "Agent is using the original dataset."
                )
            c1, c2, c3 = st.columns(3)
            c1.metric(
                "Total Rows",
                len(agent_df)
            )
            c2.metric(
                "Missing Values",
                int(agent_df.isnull().sum().sum())
            )
            c3.metric(
                "Duplicate Rows",
                int(agent_df.duplicated().sum())
            )
            st.divider()
            with st.expander("Example Questions"):
                st.write(
                    "1. What is the total sales?"
                )
                st.write(
                    "2. Compare sales by category."
                )
                st.write(
                    "3. Show the top 5 records by sales."
                )
                st.write(
                    "4. Which city generates the most sales?"
                )
                st.write(
                    "5. Find missing values."
                )
                st.write(
                    "6. Find the correlation between "
                    "sales and profit."
                )
            agent_question = st.text_input(
                "Ask your analytical question",
                placeholder="Which category generates the highest sales?",
                key="agent_question"
            )
            if st.button(
                "Run AI Agent",
                type="primary"
            ):
                if not agent_question.strip():
                    st.warning(
                        "Please enter a question."
                    )
                else:
                    try:
                        with st.spinner(
                            "AI is selecting and executing a tool..."
                        ):
                            decision, result = run_agent(
                                agent_df,
                                agent_question
                            )
                        st.success(
                            "Agent execution completed."
                        )
                        st.subheader("Selected Tool")
                        st.code(
                            decision["tool"],
                            language="text"
                        )
                        with st.expander(
                            "View Tool Parameters"
                        ):
                            st.json(decision)
                        st.subheader(
                            "Calculated Results"
                        )
                        if result.empty:
                            st.info(
                                "No matching records found."
                            )
                        else:
                            show_table(
                                result,
                                width="stretch",
                                hide_index=True
                            )
                            st.download_button(
                                label="Download Analysis",
                                data=result.to_csv(
                                    index=False
                                ).encode("utf-8-sig"),
                                file_name="agent_results.csv",
                                mime="text/csv",
                                on_click="ignore"
                            )
                    except Exception:
                        st.error(
                            "Analysis failed. Review the question and try again."
                        )
        else:
            chat_df=analysis_df.copy()
            initialize_memory(chat_df)
            # Clear memory button
            if st.button(
                "Clear Conversation",
                key="clear_chat_memory"
            ):
                clear_memory()
                st.rerun()
            st.divider()
            # Welcome message
            if not get_history():
                with st.chat_message("assistant"):
                    st.markdown(
                        """
                        Hello! I am your AI Data Analyst.
                        You can ask me questions such as:
                        - Which category generates the highest sales?
                        - What is the overall profit margin?
                        - Compare sales across cities.
                        - Identify top-performing customers.
                        You can also ask follow-up questions.
                        """
                    )
            from tools.chat_brief import describe, quality, report
            if get_history():
                note = quality(df, chat_df, "Cleaned" if apply_cleaning else "Original")
                st.caption(note)
                with st.expander("Export conversation"):
                    st.caption("Includes questions, SQL, insights and up to 20 rows per answer. "
                               "Check for sensitive data before sharing. Use CSV for full saved results.")
                    if st.button("Prepare PDF"):
                        try:
                            st.download_button("Download conversation PDF", report(get_history(), note),
                                               "DataPilot_conversation.pdf", "application/pdf",
                                               on_click="ignore")
                        except Exception:
                            st.warning("PDF unavailable. Download individual results instead.")
            # Display previous conversations
            for index, chat in enumerate(get_history()):
                # Display user question
                with st.chat_message("user"):
                    st.write(
                        chat["question"]
                    )
                # Display assistant response
                with st.chat_message("assistant"):
                    selected_agent = chat.get(
                        "agent_name"
                    ) or "AI Agent"
                    st.caption(
                        f"🤖 {selected_agent}"
                    )
                    if (
                        chat["question"] !=
                        chat["resolved_question"]
                    ):
                        with st.expander(
                            "Understood Question"
                        ):
                            st.write(
                                chat["resolved_question"]
                            )
                    if selected_agent == "Driver analysis":
                        st.caption("Local SQL aggregation and Pandas calculations.")
                    elif chat.get("sql"):
                        with st.expander(
                            "View Generated SQL"
                        ):
                            st.code(
                                chat["sql"],
                                language="sql"
                            )
                    else:
                        st.caption(
                            "Analysis performed using Pandas."
                        )
                    for warning in chat["warnings"]:
                        st.warning(warning)
                    if chat["truncated"]:
                        st.warning(
                            "Only the first 1,000 rows "
                            "are available."
                        )
                    result = chat["result"]
                    if not result.empty:
                        summary, action, follow, axes = describe(chat)
                        st.write("**Key finding**")
                        st.text(summary)
                        st.caption(action)
                        if axes:
                            dim, metric = axes
                            graph = px.bar(result, x=metric, y=dim, orientation="h",
                                           height=max(265, 34 * len(result) + 90))
                            graph.update_yaxes(type="category", autorange="reversed")
                            style_chart(graph)
                            st.plotly_chart(graph, theme=None, width="stretch",
                                            key=f"chat_auto_{index}")
                        st.caption("Suggested follow-up · " + follow)
                    # Display saved chart
                    saved_chart = chat.get("chart_type")
                    if saved_chart and not result.empty:
                        try:
                            fig = generate_chart(
                                result,
                                saved_chart
                            )
                            style_chart(fig)
                            st.plotly_chart(
                                fig,theme=None,
                                width="stretch",
                                key=f"chat_chart_{index}",
                                config={
                                    "displaylogo": False,
                                    "scrollZoom": True
                                }
                            )
                            # Download interactive chart
                            st.download_button(
                                label="Download Interactive Chart",
                                data=fig.to_html(
                                    include_plotlyjs=True
                                ),
                                file_name=(
                                    f"chart_{index + 1}.html"
                                ),
                                mime="text/html",
                                key=f"chart_html_{index}",
                                on_click="ignore"
                            )
                        except ValueError:
                            st.warning("Check the chart settings and column types.")
                    if result.empty:
                        st.info(
                            "No matching records found."
                        )
                    else:
                        show_table(
                            result,
                            width="stretch",
                            hide_index=True
                        )
                        st.download_button(
                            label="Download Results",
                            data=result.to_csv(
                                index=False
                            ).encode("utf-8-sig"),
                            file_name=(
                                f"chat_result_{index + 1}.csv"
                            ),
                            mime="text/csv",
                            key=f"chat_download_{index}",
                            on_click="ignore"
                        )
            from tools.chat_questions import questions
            st.caption("Ask one question or send up to five numbered questions, one per line. "
                       "Each runs separately and may use AI credits.")
            for message in state.pop("dp_chat_errors", []):
                st.warning(message)
            prompt = st.chat_input(
                "Ask a question about your dataset...",
                key="data_chat_input"
            )
            if prompt and prompt.strip():
                try:
                    batch = questions(prompt)
                except ValueError as exc:
                    st.warning(str(exc))
                    st.stop()
                errors = []
                for position, question in enumerate(batch, 1):
                    try:
                        # Execute Master Agent
                        with st.spinner(
                            f"Answering question {position} of {len(batch)}..."
                        ):
                            from agents.driver_agent import chat_driver
                            response = chat_driver(chat_df, question)
                            if response is None:
                                response = run_master_agent(chat_df, question)
                        # Extract agent details
                        agent_name = response.get(
                            "agent",
                            "AI Agent"
                        )
                        resolved_question = response.get(
                            "resolved_question",
                            question
                        )
                        chart_type = response.get(
                            "chart_type"
                        )
                        # Save conversation
                        save_conversation(
                            question=question,
                            resolved_question=resolved_question,
                            sql=response.get("sql"),
                            result=response["result"],
                            warnings=response.get(
                                "warnings", []
                            ),
                            truncated=response.get(
                                "truncated", False
                            ),
                            chart_type=chart_type,
                            agent_name=agent_name
                        )
                    except ValueError:
                        errors.append(f"Question {position} failed. Check the question and available columns.")
                    except Exception:
                        errors.append(f"Question {position} failed. Check provider settings and retry.")
                state.dp_chat_errors = errors
                st.rerun()

except UploadError as exc:
    st.error(str(exc))
except Exception:
    st.error(f"Could not display {page}. Check the file format and selected columns.")
