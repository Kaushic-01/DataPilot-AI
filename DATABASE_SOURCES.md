# Connecting DataPilot to a database

With Join datasets off, select Use database in the sidebar. Choose SQLite demo,
select retail and click Load or refresh table. The demo copies the bundled
dirty_sales.csv into a temporary SQLite database. No credentials are needed.

## Private deployments only

Everyone with app access can browse configured tables, download data and
potentially send information to the configured AI provider. Keep external
connections disabled on the public demo. Use only trusted servers, a dedicated
read-only account with SELECT on approved tables, verified TLS for remote
connections and private environment variables. Never commit credentials or
paste them into chat. Restart Streamlit after changing settings.

| Connection | Environment variable | Example format |
| --- | --- | --- |
| SQLite | DATAPILOT_SQLITE_PATH | C:\Data\retail.db |
| MySQL | DATAPILOT_MYSQL_URL | mysql+pymysql://reader:PASSWORD@db.example.org:3306/retail?ssl_ca=/path/ca.pem&ssl_check_hostname=true |
| PostgreSQL | DATAPILOT_POSTGRESQL_URL | postgresql+psycopg://reader:PASSWORD@db.example.org:5432/retail?sslmode=verify-full&sslrootcert=/path/ca.pem |

Install only the driver you need in the app environment.

- MySQL uses `python -m pip install "PyMySQL[rsa]>=1.1,<2"`
- PostgreSQL uses `python -m pip install "psycopg[binary]>=3.2,<4"`

URL-encode special characters in credentials. MySQL lists the database in the URL.
PostgreSQL defaults to public. Set DATAPILOT_POSTGRESQL_SCHEMA to pick another
schema. SQLite opens an existing trusted file in read-only mode.

## Working with a snapshot

Save your results before switching tables or refreshing. Refresh tables reloads
the catalogue and clears the snapshot. Load or refresh table reads up to 10,000
rows and 100 columns. Use narrow tables without large binary or text fields.
Preview shows the first ten loaded rows. Tables with a primary key are ordered
by that key. Otherwise order may vary. A limited result can bias totals and
model training. Check the partial table warning before using results.

Cleaning, dashboard filters and SQL analysis operate on the session copy.
They do not write changes back to the source. Reload to see source changes.
