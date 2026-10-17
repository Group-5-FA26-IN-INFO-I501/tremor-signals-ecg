"""Diagnose the database connection without printing secrets or patient data.

    python -m tremor.dbinfo

Prints where settings came from, who you are connected as, which databases you can see, what you are
allowed to do, and which tables exist. Send this output to the technical lead when a connection fails.
"""
from __future__ import annotations

import re
import sys

import mysql.connector

from tremor.db import ENVS, database_name, describe_config, get_conn, server_conn, table_prefix

CREATE_RE = re.compile(r"\b(ALL PRIVILEGES|CREATE)\b", re.I)


def scrub_grant(line: str) -> str:
    """Drop anything after IDENTIFIED BY so a password hash can never be printed."""
    return re.split(r"\s+IDENTIFIED\s+BY\b", line, maxsplit=1, flags=re.I)[0]


def grants_allow_create(grants: list[str]) -> bool:
    """Heuristic: does any grant include CREATE (or ALL PRIVILEGES) on a database or on everything?"""
    return any(CREATE_RE.search(g.split(" ON ")[0]) for g in grants if " ON " in g)


def main() -> int:
    cfg = describe_config()
    print("credentials file:", cfg["credentials_file"] or "none (using environment/.env/defaults)")
    print(f"server: {cfg['host']}:{cfg['port']}  user: {cfg['user']}  password set: {cfg['password_set']}")
    print("target databases:", cfg["databases"])
    print("table name prefixes:", cfg["table_prefixes"], "(demo_/prod_ when both share one database)")
    try:
        with server_conn() as conn:
            cur = conn.cursor()
            cur.execute("SELECT CURRENT_USER(), VERSION()")
            who, version = cur.fetchone()
            print(f"connected as {who}, MySQL {version}")
            cur.execute("SHOW DATABASES")
            visible = [r[0] for r in cur.fetchall()]
            print("databases you can see:", visible)
            cur.execute("SHOW GRANTS FOR CURRENT_USER()")
            grants = [scrub_grant(r[0]) for r in cur.fetchall()]
            cur.close()
    except mysql.connector.Error as e:
        print(f"\nCould not connect: {e}")
        print("Check the host, user and password. If MySQL only listens on a socket, set MYSQL_UNIX_SOCKET "
              "(or 'DB socket: /path' in the credentials file).")
        return 1
    print("grants:")
    for g in grants:
        print("  ", g)
    print("can likely create databases:", grants_allow_create(grants))
    for env in ENVS:
        name = database_name(env)
        if name not in visible:
            print(f"[{env}] database {name!r}: not visible to this user")
            continue
        try:
            with get_conn(env) as conn:
                cur = conn.cursor()
                cur.execute("SHOW TABLES")
                tables = sorted(r[0] for r in cur.fetchall())
                cur.close()
            prefix = table_prefix(env)
            mine = [t for t in tables if t.startswith(prefix)] if prefix else tables
            print(f"[{env}] database {name!r}: {len(mine)} of {len(tables)} tables belong to this environment {mine}")
        except (mysql.connector.Error, ValueError) as e:
            print(f"[{env}] database {name!r}: cannot open ({e})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
