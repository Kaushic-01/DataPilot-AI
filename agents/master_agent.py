import re

from tools.local_metrics import answer_metric

from agents.agent_tools import (
    dataset_overview,
    missing_analysis,
    duplicate_analysis
)

from agents.chart_agent import (
    detect_chart_type,
    use_previous_result,
    generate_chart,
    prepare_chart_question,
    prepare_aggregated_chart_data
)

from agents.memory import (
    get_history,
    resolve_question,
    compare_profit_margins
)

from agents.sql_agent import run_sql_agent

from tools.data_analysis import (
    numerical_analysis,
    categorical_analysis,
    detect_outliers,
    skewness_analysis,
    correlation_analysis
)


# Function 1: Identify user intent
def identify_intent(question):

    text = question.lower().strip()

    # Visualisation requests
    if detect_chart_type(text):

        return "visualisation"

    # Data quality requests
    if re.search(
        r"\b(missing values?|null values?|"
        r"nulls|missing data)\b",
        text
    ):

        return "missing_values"

    if re.search(
        r"\b(duplicates?|duplicate records?)\b",
        text
    ):

        return "duplicates"

    # Statistical requests
    if re.search(r"\boutliers?\b", text):

        return "outliers"

    if re.search(r"\b(skewness|skewed)\b", text):

        return "skewness"

    if re.search(
        r"\bcorrelation matrix\b",
        text
    ):

        return "correlation"

    if re.search(
        r"\b(descriptive statistics|"
        r"numerical analysis|"
        r"statistical summary)\b",
        text
    ):

        return "numerical_analysis"

    if re.search(
        r"\b(categorical analysis|"
        r"categorical summary)\b",
        text
    ):

        return "categorical_analysis"

    # Dataset overview
    if re.search(
        r"\b(dataset overview|"
        r"dataset summary|"
        r"summarize the dataset|"
        r"summarise the dataset|"
        r"data quality report)\b",
        text
    ):

        return "overview"

    # Default analytical route
    return "sql"


# Function 2: Standard response structure
def create_response(
    result,
    agent_name,
    question
):

    return {

        "result": result,

        "agent": agent_name,

        "resolved_question": question,

        "sql": None,

        "chart_type": None,

        "warnings": [],

        "truncated": False
    }


# Function 3: Visualisation agent
def run_chart_agent(df, question):

    chart_type = detect_chart_type(question)

    history = get_history()

    # Reuse previous results
    if use_previous_result(question):

        if not history:

            raise ValueError(
                "Please perform an analysis first."
            )

        previous = history[-1]

        response = {

            "sql": previous.get("sql"),

            "result": previous["result"].copy(),

            "warnings": previous.get("warnings", []),

            "truncated": previous.get(
                "truncated", False
            )
        }

        resolved = (
            f"Generate a {chart_type} chart "
            "using the previous results."
        )

    else:

        resolved = question

        response = None

        # Use Pandas for simple charts
        if chart_type in [
            "bar",
            "pie",
            "donut",
            "auto"
        ]:

            response = prepare_aggregated_chart_data(
                df,
                question
            )

        # Use SQL for complex charts
        if response is None:

            resolved = resolve_question(
                question,
                df
            )

            chart_question = prepare_chart_question(
                resolved
            )

            response = run_sql_agent(
                df,
                chart_question
            )

    if response.get("truncated", False):

        raise ValueError(
            "Chart data exceeds 1,000 rows. "
            "Please request aggregated data."
        )

    # Validate chart creation
    generate_chart(
        response["result"],
        chart_type
    )

    response["agent"] = "Visualisation Agent"

    response["chart_type"] = chart_type

    response["resolved_question"] = resolved

    return response


# Function 4: Master agent controller
def run_master_agent(df, question):

    intent = identify_intent(question)

    # Dataset overview
    if intent == "overview":

        return create_response(
            dataset_overview(df),
            "Dataset Overview Agent",
            question
        )

    # Missing values
    if intent == "missing_values":

        return create_response(
            missing_analysis(df),
            "Data Quality Agent",
            question
        )

    # Duplicate records
    if intent == "duplicates":

        return create_response(
            duplicate_analysis(df),
            "Data Quality Agent",
            question
        )

    # Outlier detection
    if intent == "outliers":

        return create_response(
            detect_outliers(df),
            "Statistical Agent",
            question
        )

    # Skewness analysis
    if intent == "skewness":

        return create_response(
            skewness_analysis(df),
            "Statistical Agent",
            question
        )

    # Correlation matrix
    if intent == "correlation":

        result = correlation_analysis(df)

        if not result.empty:

            result = result.rename_axis(
                "Variable"
            ).reset_index()

        return create_response(
            result,
            "Statistical Agent",
            question
        )

    # Numerical analysis
    if intent == "numerical_analysis":

        result = numerical_analysis(df)

        if not result.empty:

            result = result.rename_axis(
                "Variable"
            ).reset_index()

        return create_response(
            result,
            "Statistical Agent",
            question
        )

    # Categorical analysis
    if intent == "categorical_analysis":

        return create_response(
            categorical_analysis(df),
            "Statistical Agent",
            question
        )

    # Visualisation
    if intent == "visualisation":

        return run_chart_agent(
            df,
            question
        )

    # Profit margin comparisons
    comparison = compare_profit_margins(
        df,
        question
    )

    if comparison is not None:

        comparison["agent"] = (
            "Business Analysis Agent"
        )

        comparison["chart_type"] = None

        return comparison

    metric = answer_metric(df, question)
    if metric is not None:
        return create_response(metric, "Metrics Agent", question)

    # Natural Language to SQL
    resolved = resolve_question(
        question,
        df
    )

    response = run_sql_agent(
        df,
        resolved
    )

    response["agent"] = "SQL Agent"

    response["resolved_question"] = resolved

    response["chart_type"] = None

    return response