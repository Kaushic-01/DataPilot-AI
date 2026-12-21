# DataPilot AI

[![DataPilot CI](https://github.com/Kaushic-01/DataPilot-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Kaushic-01/DataPilot-AI/actions/workflows/ci.yml)

**An interactive analytics workspace for CSV and Excel data.** Investigate data quality, explore business metrics, compare predictive models and export reports. Optional AI tools translate questions into SQL and help interpret results.

**[Open live demo](https://datapilot-ai-kvvbymc9ga4ae7ymifajpr.streamlit.app/)** · [Run locally](#run-locally) · [Sample analysis](#why-did-sales-change) · [Model evaluation](#how-the-models-are-evaluated) · [Deployment guide](DEPLOYMENT.md)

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

## Explore the workspace

| Workspace | What you can do |
|---|---|
| Overview & data | Inspect rows, profile distributions, check correlations, save cleaning choices and filter dashboard KPIs. |
| Analysis & charts | Investigate margin changes, build Plotly charts, compare growth over time and flag anomalies using IQR, Z-scores or Isolation Forest. |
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

- [Streamlit application](app.py) manages navigation, cleaning choices and session state across 15 pages.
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
