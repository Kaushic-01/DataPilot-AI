# DataPilot AI on Streamlit Community Cloud

Use Python 3.12 to match CI. Start with a private app and synthetic data.
The existing workflow runs on pushes and pull requests. A green run checks
dependencies, offline app behaviour and local server startup. It does not
publish the app or verify live provider access.

## Before deploying

1. Run `python -m pip check` and `python -m pytest tests -q` in the project environment.
2. Confirm `git ls-files -- .env .streamlit/secrets.toml` returns no paths.
   If a key was committed, revoke and replace it before proceeding.
3. Check the latest DataPilot CI run for the exact commit on main.

## Create the app

Select Kaushic-01/DataPilot-AI, branch main and entry point app.py in
Community Cloud. Choose Python 3.12 in Advanced settings. In the private
Secrets field, enter these top-level TOML settings and replace the placeholder.

```toml
LLM_PROVIDER = "groq"
GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_API_KEY = "REPLACE_IN_CLOUD_ONLY"
```

Keep the key out of Git, screenshots and chat. Streamlit exposes top-level
secrets as environment variables. The default local Ollama endpoint cannot
reach a laptop from Community Cloud. AI requests can send data to Groq.
Restrict access and set provider usage limits before sharing. Anyone with
access could consume the configured account's quota.

## Verify and recover

- Open the sample dashboard, change a filter, then exit demo mode.
- Under Reports & settings, run Check AI Connection. Test one AI question
  with synthetic data and verify one downloaded report.
- Remove the upload and confirm the welcome page appears.
- If startup fails, inspect private app logs, Python version and installed
  dependencies. For AI failures check key permissions, model and quota.
  Browser error details are hidden. Server logs can contain sensitive details.
- For a regression, revert the problematic commit through a reviewed change
  and confirm CI and the deployed app recover.
