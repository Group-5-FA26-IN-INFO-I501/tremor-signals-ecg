"""MySQL connection helper using mysql-connector-python.

One MySQL server, two databases with identical tables:
    demo -> MYSQL_DATABASE_DEMO (default tremor_demo)   open data
    prod -> MYSQL_DATABASE_PROD (default tremor_prod)   full data, credentialed tables
Pick one with get_conn(env="demo"|"prod") or the TREMOR_ENV variable (default demo).
"""
from __future__ import annotations

import os
import re
from contextlib import contextmanager
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

ENVS = ("demo", "prod")
DEFAULT_DBS = {"demo": "tremor_demo", "prod": "tremor_prod"}
SCHEMA_FILES = ("schema.sql", "schema_full.sql")  # applied to BOTH databases for parity


def resolve_env(env: str | None = None) -> str:
    env = (env or os.getenv("TREMOR_ENV", "demo")).lower()
    if env not in ENVS:
        raise ValueError(f"env must be one of {ENVS}, got {env!r}")
    return env


def database_name(env: str | None = None) -> str:
    env = resolve_env(env)
    name = os.getenv(f"MYSQL_DATABASE_{env.upper()}", DEFAULT_DBS[env])
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError(f"unsafe database name: {name!r}")
    return name


def server_args() -> dict:
    return dict(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
    )


def connect_args(env: str | None = None) -> dict:
    return {**server_args(), "database": database_name(env)}


@contextmanager
def get_conn(env: str | None = None):
    conn = mysql.connector.connect(**connect_args(env))
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def server_conn():
    """Connection with no default database (to CREATE DATABASE)."""
    conn = mysql.connector.connect(**server_args())
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def run_sql_file(conn, path: Path) -> None:
    """Execute a multi-statement .sql file (statements split on ';')."""
    text = Path(path).read_text()
    lines = [ln for ln in text.splitlines() if not ln.strip().startswith("--")]
    cur = conn.cursor()
    for stmt in "\n".join(lines).split(";"):
        if stmt.strip():
            cur.execute(stmt)
    cur.close()


def fetch_df(conn, sql: str, params=None):
    import pandas as pd

    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params or ())
    rows = cur.fetchall()
    cur.close()
    return pd.DataFrame(rows)


def insert_df(conn, table: str, df, chunk: int = 5000) -> int:
    """Bulk insert a DataFrame (column names must match table columns). INSERT IGNORE."""
    import pandas as pd

    if df.empty:
        return 0
    df = df.astype(object).where(pd.notnull(df), None)
    cols = ", ".join(f"`{c}`" for c in df.columns)
    ph = ", ".join(["%s"] * len(df.columns))
    sql = f"INSERT IGNORE INTO `{table}` ({cols}) VALUES ({ph})"
    cur = conn.cursor()
    n = 0
    rows = df.values.tolist()
    for i in range(0, len(rows), chunk):
        cur.executemany(sql, rows[i : i + chunk])
        n += cur.rowcount
    cur.close()
    return n
