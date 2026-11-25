"""MySQL connection helper using mysql-connector-python.

Where connection settings come from (first match wins for each setting):
    1. environment variables or the repo's .env file   MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, ...
    2. the class-style credentials file                 lines like "DB username: abc" (see docs/DB_CONNECTION.md)
    3. defaults                                         127.0.0.1:3306, user root, empty password

Two environments with identical tables:
    demo -> open data           prod -> credentialed data
Database: MYSQL_DATABASE_<ENV>, else the credentials file's database, else tremor_demo / tremor_prod.
Pick an environment with get_conn(env="demo"|"prod") or the TREMOR_ENV variable (default demo).

If demo and prod resolve to the SAME database (the course hub gives one shared database), their tables are
kept apart with a name prefix: demo_patients, prod_ecg_records, ... Otherwise there is no prefix.
SQL text uses placeholders such as {ecg_records}; render() / query() / run_sql_file() fill in the real
(possibly prefixed) names. Never write a bare table name in SQL that runs against the shared database.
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
SCHEMA_FILES = ("schema.sql", "schema_full.sql")  # applied to BOTH environments for parity
TABLES = (
    "patients", "admissions", "diagnoses_icd", "ecg_records", "machine_measurements",
    "ecg_context", "ecg_diagnosis", "cohort", "tremor_features", "analysis_table",
)

# credentials-file keys (compared after lowercasing and dropping non-alphanumerics) -> setting
CRED_KEYS = {
    "dbusername": "user", "username": "user", "user": "user",
    "dbpassword": "password", "password": "password", "passwd": "password",
    "dbdatabasename": "database", "databasename": "database", "database": "database", "dbname": "database",
    "dbhost": "host", "host": "host",
    "dbport": "port", "port": "port",
    "dbsocket": "socket", "socket": "socket",
}


# ---------- credentials file ----------

def parse_credentials_text(text: str) -> dict[str, str]:
    """Parse 'name: value' lines (the format used in class). Blank lines and # comments are ignored.

    Only the first colon splits a line, so values may contain colons. Unknown keys are ignored.
    Returns settings keyed by user, password, database, host, port, socket.
    """
    out: dict[str, str] = {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        name, _, value = line.partition(":")
        key = CRED_KEYS.get(re.sub(r"[^a-z0-9]", "", name.lower()))
        if key and value.strip():
            out[key] = value.strip()
    return out


def find_credentials_file() -> Path | None:
    """MYSQL_CREDENTIALS_FILE, else a single '*mysql-password*' file in the working dir, home dir, or repo root."""
    explicit = os.getenv("MYSQL_CREDENTIALS_FILE")
    if explicit:
        p = Path(explicit).expanduser()
        return p if p.is_file() else None
    for base in (Path.cwd(), Path.home(), ROOT):
        hits = sorted(h for h in base.glob("*mysql-password*") if h.is_file())
        if len(hits) > 1:
            raise ValueError(f"several credentials files in {base}; set MYSQL_CREDENTIALS_FILE to the one to use")
        if hits:
            return hits[0]
    return None


def file_credentials() -> dict[str, str]:
    path = find_credentials_file()
    return parse_credentials_text(path.read_text()) if path else {}


def _env(name: str) -> str | None:
    """Environment value, treating empty and the 'change_me' placeholder as unset."""
    v = os.getenv(name)
    return None if v in (None, "", "change_me") else v


# ---------- settings ----------

def resolve_env(env: str | None = None) -> str:
    env = (env or os.getenv("TREMOR_ENV", "demo")).lower()
    if env not in ENVS:
        raise ValueError(f"env must be one of {ENVS}, got {env!r}")
    return env


def database_name(env: str | None = None) -> str:
    env = resolve_env(env)
    name = os.getenv(f"MYSQL_DATABASE_{env.upper()}") or file_credentials().get("database") or DEFAULT_DBS[env]
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError(f"unsafe database name: {name!r}")
    return name


def table_prefix(env: str | None = None) -> str:
    """'' when demo and prod live in different databases, else 'demo_' / 'prod_'.

    Override with MYSQL_TABLE_PREFIX_DEMO / MYSQL_TABLE_PREFIX_PROD (letters, digits, underscore).
    """
    env = resolve_env(env)
    explicit = os.getenv(f"MYSQL_TABLE_PREFIX_{env.upper()}")
    if explicit is not None:
        if not re.fullmatch(r"[A-Za-z0-9_]{0,20}", explicit):
            raise ValueError(f"unsafe table prefix: {explicit!r}")
        return explicit
    return f"{env}_" if database_name("demo") == database_name("prod") else ""


def tbl(name: str, env: str | None = None) -> str:
    """The real table name for an environment. Only known project tables are accepted."""
    if name not in TABLES:
        raise ValueError(f"unknown table {name!r}")
    return table_prefix(env) + name


def tables(env: str | None = None) -> dict[str, str]:
    return {t: tbl(t, env) for t in TABLES}


def render(sql: str, env: str | None = None) -> str:
    """Fill {table} placeholders with this environment's real table names."""
    return sql.format(**tables(env))


def assert_isolated() -> None:
    """Refuse to run when demo and prod would write to the same tables."""
    if database_name("demo") == database_name("prod") and table_prefix("demo") == table_prefix("prod"):
        raise ValueError(
            f"demo and prod use the same database ({database_name('demo')!r}) and the same table prefix, so their "
            "tables would mix. Remove MYSQL_TABLE_PREFIX_* overrides (the defaults are demo_ and prod_), or set "
            "MYSQL_DATABASE_PROD to a different database. See docs/DB_CONNECTION.md."
        )


def server_args() -> dict:
    creds = file_credentials()
    user = _env("MYSQL_USER") or creds.get("user") or "root"
    password = _env("MYSQL_PASSWORD") or creds.get("password", "")
    sock = _env("MYSQL_UNIX_SOCKET") or creds.get("socket")
    if sock:
        return dict(unix_socket=sock, user=user, password=password)
    return dict(
        host=_env("MYSQL_HOST") or creds.get("host") or "127.0.0.1",
        port=int(_env("MYSQL_PORT") or creds.get("port") or 3306),
        user=user,
        password=password,
    )


def describe_config() -> dict:
    """Settings that are safe to print: where they came from, never the password."""
    path = find_credentials_file()
    a = server_args()
    return {
        "credentials_file": str(path) if path else None,
        "host": a.get("host", f"socket {a.get('unix_socket')}"),
        "port": a.get("port"),
        "user": a["user"],
        "password_set": bool(a["password"]),
        "databases": {e: database_name(e) for e in ENVS},
        "table_prefixes": {e: table_prefix(e) for e in ENVS},
    }


def connect_args(env: str | None = None) -> dict:
    assert_isolated()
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


def query(sql: str, params=None, env: str | None = None):
    """One-call read for notebooks: open a connection, run a parameterized SELECT, return a DataFrame.

    Write table names as {placeholders}; they are replaced with the real (possibly prefixed) names:

        query("SELECT COUNT(*) AS n FROM {ecg_records} WHERE subject_id = %s", (10000032,), env="demo")
    """
    with get_conn(env) as conn:
        return fetch_df(conn, render(sql, env), params)


def run_sql_file(conn, path: Path, env: str | None = None) -> None:
    """Execute a multi-statement .sql file (statements split on ';'). {table} placeholders are filled for env."""
    text = render(Path(path).read_text(), env)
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
