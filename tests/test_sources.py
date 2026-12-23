import sqlite3

import pytest
import sqlalchemy as sa

from database.sources import connection, snapshot, tables


def test_demo():
    with connection("SQLite demo") as conn:
        assert tables(conn) == ["retail"]
        df, partial = snapshot(conn, None, "retail", 2)
        assert partial and len(df) == 2 and "Sales" in df
        with pytest.raises(sa.exc.DBAPIError):
            conn.exec_driver_sql("DELETE FROM retail")


def test_file(tmp_path, monkeypatch):
    path = tmp_path / "demo #1.db"
    db = sqlite3.connect(path)
    db.executescript('CREATE TABLE "order details" (id INTEGER PRIMARY KEY);'
                     'INSERT INTO "order details" VALUES (2),(1);')
    db.close()
    monkeypatch.setenv("DATAPILOT_SQLITE_PATH", str(path))
    with connection("SQLite") as conn:
        df, partial = snapshot(conn, None, "order details", 2)
        assert not partial and df.id.tolist() == [1, 2]
        with pytest.raises(ValueError):
            snapshot(conn, None, "missing", 1)
        with pytest.raises(ValueError):
            snapshot(conn, None, "order details", 10001)


@pytest.mark.parametrize("kind", ["MySQL", "PostgreSQL"])
def test_wrong_driver(monkeypatch, kind):
    monkeypatch.setenv(f"DATAPILOT_{kind.upper()}_URL", "sqlite://")
    with pytest.raises(ValueError):
        with connection(kind):
            pass
