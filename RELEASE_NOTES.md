# DataPilot AI release notes

## Login and guest demo | 2 January 2027

[Application commit 1110b35](https://github.com/Kaushic-01/DataPilot-AI/commit/1110b35)

- Sign in through Google or a verified Firebase email account. Reset a forgotten password by email and log out from My account.
- Explore profitability, customer follow-up and sales forecasting without an account using 1,000 simulated orders.
- Keep uploads, database connections and AI requests in the signed-in workspace.

The maintainer reported 238 passing local tests and a clean dependency check. Production sign-in, email verification, password recovery and logout were checked manually. Workspace tests simulate an authenticated session. See the [deployment guide](DEPLOYMENT.md#authentication) before upgrading.

---

## DataPilot AI v1.0.0

DataPilot brings data preparation, business reporting and model evaluation into a 16-page Streamlit workspace. Start with the [sample analysis](README.md#why-did-sales-change) to see how cleaning decisions change the reported numbers.

## Highlights

- Combine up to five tables or load a read-only database snapshot. Inspect missing data and duplicates before applying a cleaning recipe.
- Build dashboards from prompts or templates, compare scenarios and export reports. Use the chart insights to check the figures behind an executive summary.
- Ask questions through the AI analyst or inspect and run read-only SQL on a session copy.
- Compare forecasts across historical cutoffs, inspect errors by horizon and evaluate classifiers and regressors on held-out observations.

## Operational limits

Use the [deployment guide](DEPLOYMENT.md) and [database guide](DATABASE_SOURCES.md) before enabling external services. The public demo is intended for sample data. Session state can disappear on reload. Download reports and layouts before ending a session. Check generated SQL and model output against the source before acting.

## Release verification

1. Run the [local checks](README.md#run-the-checks) and verify GitHub Actions for the release commit. Offline tests do not establish live service availability.
2. Open the deployed app in a fresh session. Confirm the 25 MB uploader and load the sample. Expect 13 rows, six columns and original sales of 320,000.
3. In SQL Workspace run `SELECT COUNT(*) AS records FROM dataset`. Expect 13 before cleaning. Verify the cleaned dashboard against the README and open an exported workbook.
4. Confirm that only the SQLite demo is available on a public deployment. Validate optional external connections separately on a private instance with read-only accounts.
