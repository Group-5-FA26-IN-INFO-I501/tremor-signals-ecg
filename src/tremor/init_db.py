"""Create the demo and/or prod databases and apply the identical schema to each.

    python -m tremor.init_db --env both
    python -m tremor.init_db --env demo
"""
from __future__ import annotations

import argparse

from tremor.db import ENVS, ROOT, SCHEMA_FILES, database_name, get_conn, run_sql_file, server_conn


def init(env: str) -> None:
    name = database_name(env)
    with server_conn() as conn:
        cur = conn.cursor()
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{name}` CHARACTER SET utf8mb4")
        cur.close()
    with get_conn(env) as conn:
        for f in SCHEMA_FILES:
            run_sql_file(conn, ROOT / "sql" / f)
    print(f"{env}: database {name} ready")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", choices=[*ENVS, "both"], default="both")
    a = ap.parse_args()
    for env in ENVS if a.env == "both" else [a.env]:
        init(env)


if __name__ == "__main__":
    main()
