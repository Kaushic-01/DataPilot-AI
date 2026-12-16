import sqlite3
import pandas as pd

from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool


# Function 1: Create an in-memory database
def create_database(df):

    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False
        },
        poolclass=StaticPool
    )

    df.to_sql(
        name="dataset",
        con=engine,
        if_exists="replace",
        index=False
    )

    return engine


# Function 2: Get table structure
def get_table_schema(engine):

    query = "PRAGMA table_info(dataset)"

    schema = pd.read_sql_query(
        query,
        engine
    )

    return schema


# Function 3: Preview SQL table
def preview_table(engine):

    query = """
    SELECT *
    FROM dataset
    LIMIT 10
    """

    return pd.read_sql_query(
        query,
        engine
    )


# Function 4: Get database row count
def get_row_count(engine):

    query = """
    SELECT COUNT(*) AS total_rows
    FROM dataset
    """

    result = pd.read_sql_query(
        query,
        engine
    )

    return int(result.iloc[0, 0])


# Function 5: Execute read-only analytical queries
def execute_query(engine, query):

    query = query.strip()

    if not query:

        raise ValueError(
            "Please enter a SQL query."
        )

    if query.split()[0].upper() not in {
        "SELECT", "WITH"
    }:

        raise ValueError(
            "Only SELECT and WITH queries are allowed."
        )

    allowed_actions = {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
        sqlite3.SQLITE_RECURSIVE
    }

    def authorize(action, arg1, arg2, db, source):

        if action not in allowed_actions:
            return sqlite3.SQLITE_DENY

        if action == sqlite3.SQLITE_READ:

            if arg1 != "dataset":
                return sqlite3.SQLITE_DENY

        if action == sqlite3.SQLITE_FUNCTION:

            if (arg2 or "").lower() == "load_extension":
                return sqlite3.SQLITE_DENY

        return sqlite3.SQLITE_OK

    with engine.connect() as connection:

        raw = connection.connection.driver_connection

        raw.set_authorizer(authorize)

        steps = 0

        def limit_execution():

            nonlocal steps

            steps += 1

            return int(steps > 2000)

        raw.set_progress_handler(
            limit_execution,
            10000
        )

        try:

            cursor = raw.execute(query)

            columns = [
                description[0]
                for description in cursor.description
            ]

            rows = cursor.fetchmany(1001)

            truncated = len(rows) > 1000

            result = pd.DataFrame(
                rows[:1000],
                columns=columns
            )

            return result, truncated

        finally:

            raw.set_authorizer(None)

            raw.set_progress_handler(None, 0)