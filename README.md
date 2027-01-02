# DataPilot AI

[![DataPilot CI](https://github.com/Kaushic-01/DataPilot-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Kaushic-01/DataPilot-AI/actions/workflows/ci.yml)

**An interactive analytics workspace for files and database snapshots.** Investigate data quality, explore business metrics, compare predictive models and export reports. Optional AI tools translate questions into SQL and help interpret results.

**[Open live demo](https://datapilot-ai-kvvbymc9ga4ae7ymifajpr.streamlit.app/)** · [Run locally](#run-locally) · [Sample analysis](#why-did-sales-change) · [Model evaluation](#how-the-models-are-evaluated) · [Deployment guide](DEPLOYMENT.md)

[Architecture](#architecture) · [Input limits](#input-limits-and-privacy) · [Release notes](RELEASE_NOTES.md)

## Try DataPilot

**Explore without an account.** Select **Try live demo · Sample data** to explore 1,000 simulated orders. Set the extra discount to 10%, see which repeat buyers need a follow-up, or adjust the moving average for the sales forecast. The guest demo has no file uploads, database connections or AI calls.

**Use the full workspace.** Choose **Continue with Google** or **Sign up** with email and password. For email registration, follow the verification link before logging in. Use **Forgot password** for recovery and **My account → Log out** to end your session.

For the walkthrough below, sign in and select **Try Sample Dataset**. This opens a separate 13-row file designed for data cleaning.

## Why did sales change?

The [sample retail file](data/dirty_sales.csv) contains two duplicate rows and two missing sales values. Comparing only the initial and final totals hides two much larger changes.

| Cleaning step | Rows | Missing sales | Total sales | Change |
|---|---:|---:|---:|---:|
| Original file | 13 | 2 | 320,000 | — |
| Remove exact duplicates | 11 | 2 | 260,000 | −60,000 |
| Fill missing sales with the median | 11 | 0 | 316,000 | +56,000 |

The repeated rows contribute 45,000 and 15,000. After removing them, the median of the nine observed sales values is 28,000. The final total includes **56,000 in estimated sales**. For a financial report, verify the missing amounts against source records before treating them as revenue.

### Reproduce the analysis

1. Click **Try Sample Dataset**. Open **Overview & data → Data profiling** and inspect the missing values and duplicates.
2. Open **Data cleaning**. Enable **Standardize column names**, **Remove duplicate rows** and **Use cleaned data**. Leave missing-value methods at **None** and click **Save changes**.
3. Check **Total Sales** on **Dashboard**. Return to **Data cleaning**, select **Median** for numeric missing values and save again.
4. Compare the dashboard totals. Open **Reports & settings → Report centre** to export the results. Record the imputation choice alongside the report.

The sample is designed for cleaning and reporting. Use a longer monthly history for forecasting or a larger labelled dataset for predictive modelling.

## Dashboard walkthrough

![Office Supplies filter with two of eleven cleaned records and five KPI cards](docs/dashboard.webp)

After the cleaning steps above, expand **Dashboard filters** and select **Office Supplies**. Two records remain. Sales of 33,000 and profit of 6,000 give a margin of 18.18%. The doughnut shows 100% because the filter leaves one category. Reset the filter to compare categories across the full dataset.

![Sales and profit bars, share of filtered sales and category margin](docs/performance.webp)

In **Dashboard Builder**, describe a layout or choose a template. Save a copy for this session or download its JSON for another visit. Layouts reuse the current data and filters. Review column names and labels before sharing.

## Architecture

```mermaid
flowchart TD
    A[CSV or Excel] --> B[Upload checks and optional joins]
    B --> D[Session dataset]
    C[Read-only database snapshot] --> D
    D --> E[Cleaning and filters]
    E --> F[Dashboards and business analysis]
    D --> G[Predictive modelling]
    H[Question] --> I[Tool router]
    I --> J[SQL agent]
    I --> K[Chart and analysis tools]
    J --> L[Session SQLite]
    D --> L
    J -. Optional .-> M[Ollama or Groq]
    E --> K
    L --> N[Results and downloads]
    K --> N
    F --> N
    G --> N
```

SQL Workspace queries the session table named `dataset`. Refreshing a database snapshot replaces the working copy. Queries do not run against the original server. Check the source and filter indicators on each page before comparing results.

## Input limits and privacy

- Upload a UTF-8 CSV or the first sheet of an XLSX workbook. Each file may be up to 25 MiB, with up to 100,000 rows, 200 columns and 2 million cells. XLSX archives are limited to 100 MiB expanded and 2,000 parts.
- Join 2–5 files totalling up to 20 MiB. Check key uniqueness and the output row count before adding sales across a join.
- Try **Use database → SQLite demo → retail → Load or refresh table** without credentials. Private deployments can configure [SQLite, MySQL or PostgreSQL](DATABASE_SOURCES.md). Snapshots load up to 10,000 rows and 100 columns. A partial snapshot can change totals.
- Keep private database connections off the public demo. Use synthetic data and review exports for customer identifiers. Cloud AI requests can include questions, field names, values and summaries.

## Explore the workspace

| Workspace | What you can do |
|---|---|
| Overview & data | Inspect rows, profile distributions, check correlations, save cleaning choices and filter dashboard KPIs. |
| Analysis & charts | Investigate margin changes, build Plotly charts, compare growth over time and flag anomalies. Business analytics includes break-even scenarios, Pareto analysis, RFM and exception review. |
| Models | Forecast monthly values, segment customers by purchasing behaviour and score new observations with a trained classifier or regressor. |
| SQL & AI | Write SQL, ask questions in plain language and inspect generated queries alongside their results. |
| Reports & settings | Export Excel and PDF reports, check model availability and clear chat history. |

## How the models are evaluated

| Task | Selection method | What to inspect |
|---|---|---|
| [Forecasting](agents/forecasting.py) | Compare forecasts from historical cutoffs using mean absolute error (MAE). | Compare the winner with naïve baselines. Error bands reflect historical validation errors and cannot guarantee future coverage. |
| [Customer segmentation](agents/segmentation.py) | Standardise recency, frequency and monetary value, then compare K-Means cluster counts by silhouette score. | Compare segment sizes and spending profiles. Cluster numbers carry no ranking. |
| [Classification](agents/predictive.py) | Rank models by mean cross-validation macro F1. | Compare held-out F1 with the majority baseline. Inspect precision, recall, confusion matrix and threshold trade-offs. |
| [Regression](agents/predictive.py) | Rank models by mean cross-validation MAE. | Compare held-out MAE with the median baseline. Check residuals and the largest errors. |

Predictive analytics uses the original upload. It fits preprocessing within training folds and reserves test rows for evaluation. Random splits assume independent observations. Exclude identifiers, outcome proxies and fields unavailable at prediction time. Repeated threshold tuning on test data can make estimates optimistic.

[Permutation importance](agents/evaluation.py) measures how much performance changes when a feature is shuffled. [What-if scenarios](agents/scenarios.py) compare predictions from a fixed model after editing inputs. Neither establishes causation.

## Run locally

Use Python 3.12 to match GitHub Actions. From PowerShell, run the following commands.

```powershell
git clone https://github.com/Kaushic-01/DataPilot-AI.git
Set-Location DataPilot-AI
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

On macOS or Linux, create the environment with `python3.12 -m venv .venv` and activate it with `source .venv/bin/activate`. Open [localhost:8501](http://localhost:8501). The sample walkthrough needs no AI credentials. For Excel uploads, DataPilot reads the first worksheet.

For full workspace access, follow the [authentication setup](DEPLOYMENT.md#authentication). The guest demo works without provider credentials.

### Optional AI setup

Choose one provider and restart Streamlit after configuration. Check availability under **Reports & settings → Settings**.

- **Ollama** is the default. Install [Ollama](https://ollama.com/), run `ollama pull qwen2.5:3b` and ensure the service is running on `127.0.0.1:11434`.
- **Groq** uses a cloud model. For local development, put the following entries in a private `.env` file at the repository root. Replace the placeholder with your own key.

```dotenv
LLM_PROVIDER=groq
GROQ_MODEL=openai/gpt-oss-120b
GROQ_API_KEY=replace_with_your_key
```

Keep credentials out of Git. Cloud requests may include questions, column names, values and summaries. Remove sensitive information before using AI. Review generated SQL and verify answers against the source data. For hosted secrets and access controls, see [DEPLOYMENT.md](DEPLOYMENT.md).

## Engineering notes

- [Streamlit application](app.py) manages navigation, cleaning choices and session state across 16 pages.
- [Session data](tools/session_data.py) caches one parsed dataset per session up to 32 MiB. Larger frames bypass this cache. Changing or removing the source clears dataset-specific results.
- [Tool routing](agents/tool_router.py) and the [SQL agent](agents/sql_agent.py) connect natural-language questions to analysis tools and SQLite queries. The [provider adapter](agents/llm_provider.py) supports Groq and Ollama.
- [Automated tests](tests/) cover cleaning, metrics, SQL, model evaluation, exports, privacy and navigation. The [CI workflow](.github/workflows/ci.yml) compiles the app, runs offline tests, checks dependencies and starts a local Streamlit server.

### Run the checks

```sh
python -m pip install -r requirements.txt -r requirements-test.txt
python -m pip check
python -m pytest tests -q
```

## Author

[Kaushic Krishnamurthy](https://github.com/Kaushic-01) · M.Sc. Mathematics · Data Science and Analytics
