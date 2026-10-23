"""One command to bring a server from empty to a loaded, queryable setup.

Every step is safe to rerun: it checks what already exists and skips finished work.

    python -m tremor.bootstrap                       # check, init, demo data, cohort, summary (demo database only)
    python -m tremor.bootstrap --prod --confirm-credentialed   # also load the credentialed PROD data
    python -m tremor.bootstrap --steps check init summary      # pick steps
    python -m tremor.bootstrap --list

The same functions power notebooks/00_setup.ipynb, so the script and the notebook cannot drift apart.

What it does NOT do (on purpose):
- It never downloads credentialed data. That needs your PhysioNet login; see docs/BOOTSTRAP.md.
- It never creates MySQL users or grants. Those need an admin; see sql/grants.sql.
- It only touches the prod database when you add the prod step.
- It only prints row counts and cohort group sizes, never patient rows.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import mysql.connector
import pandas as pd

from tremor import cohort as cohort_mod
from tremor import download, init_db, load_demo, load_full
from tremor.db import ENVS, TABLES, describe_config, fetch_df, get_conn, server_args, server_conn, tbl

ALL_TABLES = TABLES

DEMO_FILES = {
    "demo clinical tables": [download.DATA_DIR / "mimic-iv-demo" / f for f in download.CLINICAL_FILES],
    "demo ECG record list": [download.DATA_DIR / "mimic-iv-ecg-demo" / f for f in download.ECG_FILES],
}

# load_full pieces mapped to the file each one reads
PROD_FILES: dict[str, Path] = {
    "records": load_full.ECG_DIR / "record_list.csv",
    "machine": load_full.ECG_DIR / "machine_measurements.csv",
    "context": load_full.EXT_DIR / "records_w_diag_icd10.csv",
    "diagnosis": load_full.EXT_DIR / "records_w_diag_icd10.csv",
}
# which table proves a prod piece was already loaded
PROD_TARGET_TABLE = {
    "records": "ecg_records",
    "machine": "machine_measurements",
    "context": "ecg_context",
    "diagnosis": "ecg_diagnosis",
}


OPEN_PIECES = ("records", "machine")  # open-access MIMIC-IV-ECG files, no credentialing needed


class BootstrapError(RuntimeError):
    """A step cannot continue; the message says what to do."""


# ---------- pure helpers (unit tested, no database) ----------

def missing_files(files: dict[str, Path]) -> list[str]:
    """Names of pieces whose input file is absent or empty."""
    out = []
    for name, path in files.items():
        p = Path(path)
        if not p.exists() or p.stat().st_size == 0:
            out.append(name)
    return out


def prod_plan(counts: dict[str, int | None]) -> list[str]:
    """Which prod pieces still need loading, given row counts per table (None or 0 means empty)."""
    return [piece for piece, table in PROD_TARGET_TABLE.items() if not counts.get(table)]


def ecg_plan(counts: dict[str, int | None], expected: dict[str, int] | None = None) -> list[str]:
    """Open ECG pieces that still need loading into prod: empty tables, and tables with fewer rows than the CSV.

    Loads use INSERT IGNORE, so rerunning a partly loaded piece only adds the missing rows.
    """
    expected = expected or {}
    out = []
    for piece in OPEN_PIECES:
        have = counts.get(PROD_TARGET_TABLE[piece]) or 0
        if have == 0 or have < expected.get(piece, 0):
            out.append(piece)
    return out


def csv_rows(path: Path) -> int:
    """Data rows in a CSV (header excluded). Counts rows, not lines, so quoted line breaks are safe."""
    with open(path, newline="") as f:
        return max(sum(1 for _ in csv.reader(f)) - 1, 0)


def envs_with_data(counts_by_env: dict[str, dict[str, int | None]]) -> list[str]:
    """Environments that hold data worth building a cohort from."""
    out = []
    if counts_by_env.get("demo", {}).get("patients"):
        out.append("demo")
    prod = counts_by_env.get("prod", {})
    if prod.get("ecg_context") and prod.get("ecg_diagnosis"):
        out.append("prod")
    return out


def counts_table(counts_by_env: dict[str, dict[str, int | None]]) -> pd.DataFrame:
    """Row counts as a table; '-' means the table does not exist."""
    df = pd.DataFrame(counts_by_env).reindex(list(ALL_TABLES))
    return df.astype(object).where(df.notna(), "-")


def _envs(env: list[str] | str | None) -> list[str]:
    """Accept 'demo', 'prod', 'both', None, or a list of those names."""
    if isinstance(env, (list, tuple)):
        out: list[str] = []
        for e in env:
            out += _envs(e)
        return list(dict.fromkeys(out))
    if env in (None, "both"):
        return list(ENVS)
    if env not in ENVS:
        raise BootstrapError(f"env must be one of {ENVS} or 'both', got {env!r}")
    return [env]


# ---------- database helpers ----------

def row_counts(env: str) -> dict[str, int | None]:
    """Row count per table; None when the database or table is missing."""
    out: dict[str, int | None] = {t: None for t in ALL_TABLES}
    try:
        with get_conn(env) as conn:
            for t in ALL_TABLES:
                try:
                    out[t] = int(fetch_df(conn, f"SELECT COUNT(*) AS n FROM `{tbl(t, env)}`")["n"].iloc[0])
                except mysql.connector.Error:
                    out[t] = None
    except mysql.connector.Error:
        pass
    return out


# ---------- steps ----------

def check() -> str:
    """Config present, server reachable. Prints names only, never the password."""
    args = server_args()
    if not args["password"] or args["password"] == "change_me":
        raise BootstrapError("No MySQL password found. Put your credentials file in your home or project folder, or copy .env.example to .env and fill it in (see docs/DB_CONNECTION.md).")
    cfg = describe_config()
    print("credentials file:", cfg["credentials_file"] or "none (environment/.env)")
    print(f"server {cfg['host']}:{cfg['port']} as user {cfg['user']}")
    print("databases:", cfg["databases"])
    try:
        with server_conn() as conn:
            cur = conn.cursor()
            cur.execute("SELECT VERSION()")
            print("MySQL version", cur.fetchone()[0])
            cur.close()
    except mysql.connector.Error as e:
        raise BootstrapError(f"Cannot connect to MySQL: {e}") from e
    return "done"


def init(envs: list[str] | str | None = None) -> str:
    """Create the databases and apply the identical schema to each (safe to rerun)."""
    for env in _envs(envs):
        try:
            init_db.init(env)
        except mysql.connector.Error as e:
            raise BootstrapError(
                f"Could not initialize {env}: {e}. Creating databases needs a MySQL user with CREATE "
                "privileges (see sql/grants.sql). Run this step as the admin user."
            ) from e
    return "done"


def demo() -> str:
    """Download (if needed) and load the open demo data into the demo database."""
    absent = [k for k, paths in DEMO_FILES.items() if any(not p.exists() for p in paths)]
    if absent:
        print("downloading demo data (needs internet access to physionet.org) ...")
        if download.main() != 0:
            raise BootstrapError("Demo download failed checksum verification. Delete the files in data/ and retry.")
    else:
        print("demo files already present")
    counts = row_counts("demo")
    if counts.get("patients") and counts.get("ecg_records"):
        print("demo database already loaded, skipping")
        return "skipped: already loaded"
    if counts.get("patients") is None:
        raise BootstrapError("Demo tables are missing. Run the init step first.")
    load_demo.main()
    return "done"


def prod_files_status() -> dict[str, bool]:
    """Show which credentialed input files are present (True) or missing (False)."""
    absent = set(missing_files(PROD_FILES))
    status = {name: name not in absent for name in PROD_FILES}
    for name, ok in status.items():
        print(f"{'ok     ' if ok else 'MISSING'} {name}: {PROD_FILES[name]}")
    return status


def prod(confirm_credentialed: bool = False) -> str:
    """Load the credentialed data into the PROD database. Skips pieces already loaded."""
    if not confirm_credentialed:
        raise BootstrapError(
            "Refusing to load credentialed data without confirmation. Pass --confirm-credentialed (script) or "
            "set CONFIRM_CREDENTIALED = True (notebook) only if everyone with access to tremor_prod is "
            "credentialed and has signed the DUA. See docs/DATA_GOVERNANCE.md."
        )
    counts = row_counts("prod")
    if counts.get("ecg_records") is None:
        raise BootstrapError("Prod tables are missing. Run the init step first.")
    todo = prod_plan(counts)
    if not todo:
        print("prod database already loaded, skipping")
        return "skipped: already loaded"
    absent = missing_files({p: PROD_FILES[p] for p in todo})
    if absent:
        paths = "\n".join(f"  {p}: {PROD_FILES[p]}" for p in absent)
        raise BootstrapError(
            "Credentialed input files are missing. Download them with your own PhysioNet account "
            f"(see docs/BOOTSTRAP.md):\n{paths}"
        )
    print("loading into prod:", todo)
    with get_conn("prod") as conn:
        if "records" in todo:
            load_full.load_records(conn)
        if "machine" in todo:
            load_full.load_machine(conn)
        ctx_diag = {p for p in todo if p in ("context", "diagnosis")}
        if ctx_diag:
            load_full.load_context_and_diagnosis(conn, ctx_diag)
    return "done"


def ecg() -> str:
    """Load the open-access ECG files (record list, machine measurements) into the PROD tables. No credentials needed."""
    counts = row_counts("prod")
    if counts.get("ecg_records") is None:
        raise BootstrapError("Prod tables are missing. Run the init step first (with --env both or --env prod).")
    expected = {}
    for piece in OPEN_PIECES:
        path = Path(PROD_FILES[piece])
        if counts.get(PROD_TARGET_TABLE[piece]) and path.exists():
            expected[piece] = csv_rows(path)
            print(f"{piece}: {counts[PROD_TARGET_TABLE[piece]]} rows in the table, {expected[piece]} in the CSV")
    todo = ecg_plan(counts, expected)
    if not todo:
        print("open ECG files already loaded, skipping")
        return "skipped: already loaded"
    absent = missing_files({p: PROD_FILES[p] for p in todo})
    if absent:
        paths = "\n".join(f"  {p}: {PROD_FILES[p]}" for p in absent)
        raise BootstrapError(f"Open ECG files are missing. Download them (see docs/BOOTSTRAP.md):\n{paths}")
    print("loading into prod:", todo)
    with get_conn("prod") as conn:
        if "records" in todo:
            load_full.load_records(conn)
        if "machine" in todo:
            load_full.load_machine(conn)
    return "done"


def build_cohorts(envs: list[str] | str | None = None) -> str:
    """Build the cohort table in each environment that has data. Prints group sizes only."""
    wanted = _envs(envs)
    counts = {e: row_counts(e) for e in wanted}
    ready = envs_with_data(counts)
    if not ready:
        print("no environment has data yet, skipping cohort")
        return "skipped: no data"
    for env in ready:
        with get_conn(env) as conn:
            cohort = cohort_mod.build(conn, env)
        if cohort.empty:
            print(f"[{env}] no cases found, cohort left empty")
        else:
            print(f"[{env}] cohort sizes by label:")
            print(cohort.groupby("label").size().to_string())
    return "done"


def summary(envs: list[str] | str | None = None) -> pd.DataFrame:
    """Row counts per table and environment. Counts only, no patient rows."""
    df = counts_table({e: row_counts(e) for e in _envs(envs)})
    print(df.to_string())
    return df


# ---------- command line ----------

STEP_ORDER = ["check", "init", "demo", "ecg", "prod", "cohort", "summary"]
DEFAULT_STEPS = ["check", "init", "demo", "cohort", "summary"]


def run(steps: list[str], env: str = "both", confirm_credentialed: bool = False) -> int:
    runners = {
        "check": check,
        "init": lambda: init(env),
        "demo": demo,
        "ecg": ecg,
        "prod": lambda: prod(confirm_credentialed),
        "cohort": lambda: build_cohorts(env),
        "summary": lambda: summary(env),
    }
    for name in [s for s in STEP_ORDER if s in steps]:
        print(f"\n== {name} ==")
        try:
            runners[name]()
        except BootstrapError as e:
            print(f"\nStopped at '{name}': {e}", file=sys.stderr)
            return 1
    print("\nbootstrap finished")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--steps", nargs="+", choices=STEP_ORDER, help=f"default: {' '.join(DEFAULT_STEPS)}")
    ap.add_argument("--prod", action="store_true", help="add the credentialed prod load step")
    ap.add_argument("--confirm-credentialed", action="store_true",
                    help="I am credentialed, signed the DUA, and everyone with access to tremor_prod is too")
    ap.add_argument("--env", choices=[*ENVS, "both"], default=None,
                    help="for init, cohort and summary (default: demo, or both with the ecg or prod step)")
    ap.add_argument("--list", action="store_true", help="show the steps and exit")
    a = ap.parse_args()
    if a.list:
        for s in STEP_ORDER:
            print(s, "(default)" if s in DEFAULT_STEPS else "(opt in)")
        return 0
    steps = list(a.steps or DEFAULT_STEPS)
    if a.prod and "prod" not in steps:
        steps.append("prod")
    env = a.env or ("both" if {"ecg", "prod"} & set(steps) else "demo")
    return run(steps, env, a.confirm_credentialed)


if __name__ == "__main__":
    sys.exit(main())
