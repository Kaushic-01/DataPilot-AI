"""Read bounded snapshots from an operator-configured database."""
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

import pandas as pd
import sqlalchemy as sa


@contextmanager
def connection(kind):
    if kind == "SQLite demo":
        engine = sa.create_engine("sqlite://")
    elif kind == "SQLite":
        path = Path(os.environ["DATAPILOT_SQLITE_PATH"]).resolve(strict=True)
        engine = sa.create_engine("sqlite://", creator=lambda: sqlite3.connect(
            path.as_uri() + "?mode=ro", uri=True))
    else:
        driver = {"MySQL": "mysql+pymysql", "PostgreSQL": "postgresql+psycopg"}[kind]
        url = sa.engine.make_url(os.environ[f"DATAPILOT_{kind.upper()}_URL"])
        if url.drivername != driver:
            raise ValueError("Unexpected driver")
        engine = sa.create_engine(url, connect_args={"connect_timeout": 8})
    try:
        with engine.connect() as conn:
            if kind == "SQLite demo":
                sample = Path(__file__).resolve().parents[1] / "data" / "dirty_sales.csv"
                pd.read_csv(sample).to_sql("retail", conn, index=False)
                conn.commit()
            if engine.name == "sqlite":
                conn.exec_driver_sql("PRAGMA query_only = ON")
            elif engine.name == "mysql":
                conn.exec_driver_sql("SET SESSION TRANSACTION READ ONLY")
            else:
                conn.exec_driver_sql("SET TRANSACTION READ ONLY")
                conn.exec_driver_sql("SET LOCAL statement_timeout = '15s'")
            yield conn
    finally:
        engine.dispose()


def tables(conn, schema=None):
    return sorted(sa.inspect(conn).get_table_names(schema=schema))


def snapshot(conn, schema, name, limit):
    if not 1 <= limit <= 10000 or name not in tables(conn, schema):
        raise ValueError("Invalid table or limit")
    table = sa.Table(name, sa.MetaData(), schema=schema, autoload_with=conn,
                     resolve_fks=False)
    if not 1 <= len(table.columns) <= 100:
        raise ValueError("Select a table with 1 to 100 columns")
    query = sa.select(table).order_by(*table.primary_key.columns).limit(limit + 1)
    frame = pd.read_sql_query(query, conn)
    return frame.iloc[:limit].copy(), len(frame) > limit


def picker(st):
    state = st.session_state
    options = ["SQLite demo"]
    for label, key in [("SQLite", "SQLITE_PATH"), ("MySQL", "MYSQL_URL"),
                       ("PostgreSQL", "POSTGRESQL_URL")]:
        if os.getenv("DATAPILOT_" + key):
            options.append(label)
    kind = st.selectbox("Connection", options)
    schema = os.getenv("DATAPILOT_POSTGRESQL_SCHEMA", "public") if kind == "PostgreSQL" else None
    if schema:
        st.caption(f"Schema · {schema}")
    catalog = state.get("db_catalog")
    if not catalog or catalog[:2] != (kind, schema) or st.button("Refresh tables"):
        state.pop("db_snapshot", None)
        state.pop("db_catalog", None)
        try:
            with connection(kind) as conn:
                catalog = (kind, schema, tables(conn, schema))
            state.db_catalog = catalog
        except Exception:
            st.error("Connection failed. Check the server settings, driver and read permissions.")
            return None
    if not catalog[2]:
        st.info("No tables available.")
        return None
    name = st.selectbox("Table", catalog[2])
    limit = st.number_input("Maximum rows", 1, 10000, 1000)
    key = (kind, schema, name, limit)
    saved = state.get("db_snapshot")
    if saved and saved[0] != key:
        state.pop("db_snapshot")
        saved = None
    if st.button("Load or refresh table"):
        state.pop("db_snapshot", None)
        try:
            with connection(kind) as conn:
                frame, truncated = snapshot(conn, schema, name, limit)
        except Exception:
            st.error("Read failed. Check table access, types and the 100-column limit.")
            return None
        if frame.empty:
            st.info("This table is empty.")
            return None
        saved = (key, frame, truncated, uuid4().hex)
        state.db_snapshot = saved
    if saved:
        _, frame, truncated, token = saved
        if truncated:
            st.warning("Partial table. All analysis uses only the loaded rows.")
        st.caption(f"{len(frame):,} rows · {len(frame.columns)} columns · Session snapshot")
        with st.expander("Preview first 10 rows"):
            st.dataframe(frame.head(10), hide_index=True)
        return name, frame, token
    return None
