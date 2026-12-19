# DataPilot AI

[![DataPilot CI](https://github.com/Kaushic-01/DataPilot-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Kaushic-01/DataPilot-AI/actions/workflows/ci.yml)

### Conversational Data Analytics Agent

DataPilot AI is an interactive analytics application that enables
users to explore datasets, perform statistical analysis, generate
SQL queries, create visualisations and export business reports
through a conversational interface.

The application combines large language models with deterministic
Python calculations and SQL execution.

## Business Problem

Business users frequently depend on technical teams to clean
datasets, calculate performance metrics, write SQL queries and
prepare analytical reports.

DataPilot AI explores how these workflows can be simplified
through natural language interaction and automated analytical tools.

## Key Features

### 1. Data Ingestion

- CSV and Excel file support
- Automatic schema detection
- Dataset profiling
- Numerical and categorical column identification

### 2. Automated Data Cleaning

- Duplicate removal
- Missing value treatment
- Mean and median imputation
- Categorical mode imputation
- Column name standardisation
- Whitespace removal
- Before-and-after cleaning reports

### 3. Exploratory Data Analysis

- Descriptive statistics
- IQR-based outlier detection
- Skewness and kurtosis
- Pearson correlation analysis
- Business KPI calculations
- Automated statistical observations

### 4. Interactive Visualisations

- Bar charts
- Line charts
- Pie and donut charts
- Histograms
- Scatter plots
- Box plots
- Correlation heatmaps
- Treemaps
- Area charts

### 5. Natural Language to SQL

- Dynamic database schema extraction
- Natural language query generation
- SQLite execution
- Aggregations and subqueries
- Common Table Expressions
- Window functions
- Restricted read-only query execution
- Automatic correction of selected SQL errors

### 6. AI Agent Orchestration

- Intent detection
- Analytical tool selection
- Parameter validation
- Statistical analysis routing
- Visualisation routing
- SQL query generation

### 7. Conversational Memory

- Multi-turn conversations
- Context-aware follow-up questions
- Previous result reuse
- Dataset fingerprinting
- Session-based conversation history

### 8. Automated Reporting

- Downloadable PDF reports
- Formatted Excel workbooks
- Business KPI summaries
- Data quality assessments
- Statistical analysis
- Embedded visualisations

## Technology Stack

| Category | Technology |
|---|---|
| Programming | Python |
| Frontend | Streamlit |
| Data Processing | Pandas, NumPy |
| Database | SQLite, SQLAlchemy |
| Visualisation | Plotly, Matplotlib, Seaborn |
| Local LLM | Ollama |
| AI Integration | Python-based agent orchestration |
| PDF Reporting | ReportLab |
| Excel Reporting | XlsxWriter, OpenPyXL |
| Version Control | Git, GitHub |

## System Architecture

```mermaid
flowchart TD
    A[User] --> B[Streamlit Interface]
    B --> C[Master Agent]
    C --> D[Conversation Memory]
    C --> E[Data Quality Tools]
    C --> F[Statistical Tools]
    C --> G[SQL Agent]
    C --> H[Chart Agent]
    G --> I[SQLite Database]
    C --> J[Ollama LLM]
    E --> K[Analytical Results]
    F --> K
    I --> K
    H --> K
    K --> B
    B --> L[PDF and Excel Reports]
```

## Project Structure

| File or Directory | Purpose |
|---|---|
| app.py | Main Streamlit application |
| agents/analyst_agent.py | LLM communication |
| agents/agent_tools.py | Analytical operations |
| agents/chart_agent.py | Chart generation |
| agents/master_agent.py | Central orchestration |
| agents/memory.py | Conversational memory |
| agents/report_agent.py | PDF and Excel generation |
| agents/sql_agent.py | Natural language to SQL |
| agents/tool_router.py | Tool selection and validation |
| database/db_connection.py | Database management |
| tools/data_loader.py | Dataset ingestion |
| tools/data_cleaning.py | Data preprocessing |
| tools/data_analysis.py | Statistical analysis |
| tools/visualization.py | Interactive charts |
| data/dirty_sales.csv | Sample dataset |
| requirements.txt | Project dependencies |

## Local Installation

### 1. Clone the repository

```bash
git clone https://github.com/Kaushic-01/DataPilot-AI.git
cd DataPilot-AI
```

### 2. Create a virtual environment

```powershell
python -m venv .venv
```

### 3. Activate the environment

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 5. Install Ollama

Download Ollama from:

https://ollama.com/download

Download the model configured in agents/analyst_agent.py.

For example:

```powershell
ollama pull qwen2.5:7b
```

Verify the available models.

```powershell
ollama list
```

### 6. Run the application

```powershell
python -m streamlit run app.py
```

Open the local URL displayed in the terminal.

## Example Business Questions

- Which category generates the highest total sales?
- What is the overall profit margin?
- Identify missing values and duplicate records.
- Calculate total sales by city.
- Compare profit margins across categories.
- Detect potential outliers.
- Generate a bar chart comparing category-wise sales.
- Convert the previous result into a pie chart.
- Rank customers by total sales.

## Sample Dataset Validation

The included synthetic sales dataset demonstrates common
data quality issues and analytical workflows.

| Metric | Original | Cleaned |
|---|---:|---:|
| Records | 13 | 11 |
| Columns | 6 | 6 |
| Missing Values | 7 | 0 |
| Duplicate Records | 2 | 0 |

Cleaning uses duplicate removal, numerical median imputation,
categorical mode imputation and text standardisation.

### Calculated Business KPIs

| KPI | Result |
|---|---:|
| Total Sales | 316,000 |
| Total Profit | 54,550 |
| Average Sales | 28,727.27 |
| Profit Margin | 17.26% |
| Unique Customers | 11 |

These values include imputed observations and are intended
for demonstration purposes.

## Data Handling and Reliability

- In-memory SQLite database
- Restricted analytical SQL execution
- Explicit analytical tool selection
- Dataset-specific conversation memory
- Environment-based secret management
- Validation of selected mathematical calculations

## Current Limitations

- Local AI inference requires a running Ollama server.
- LLM-generated SQL may require human verification.
- Automatic chart selection works best with simple result structures.
- Conversation history is session-based.
- Complex analytical requests may require multiple questions.
- The application requires additional security testing before
  handling sensitive production data.

## Future Enhancements

- Hosted LLM integration
- Multi-step analytical planning
- Automated regression testing
- Persistent conversation history
- Cloud deployment
- Authentication and user management
- Time series forecasting

## Author

**Kaushic Krishnamurthy**

M.Sc. Mathematics | Data Science and Analytics

GitHub: https://github.com/Kaushic-01

## Automated tests

Run these commands from the project root in a virtual environment. GitHub Actions uses Python 3.12.

```sh
python -m pip install -r requirements.txt -r requirements-test.txt
python -m pytest -q tests
```

The suite checks cleaning, quality scores, KPIs, statistics, dashboard filtering,
SQL validation and execution, and Excel and PDF exports. SQL tests use an
in-memory SQLite database and mock model responses. No API keys or running
model server are needed. The workflow runs on pushes and pull requests and can
also be started manually from Actions. Deployment remains separate.
