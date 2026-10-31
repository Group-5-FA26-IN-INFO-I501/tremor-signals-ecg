"""Load the full MIMIC-IV-ECG data into the PROD database (tremor_prod).

Inputs (download yourself from PhysioNet into data/mimic-iv-ecg/ and data/ecg-ext-icd/):
    mimic-iv-ecg/record_list.csv            open
    mimic-iv-ecg/machine_measurements.csv   open
    ecg-ext-icd/records_w_diag_icd10.csv    CREDENTIALED

    python -m tremor.load_full --confirm-credentialed
    python -m tremor.load_full --confirm-credentialed --only context diagnosis

Only run this on a machine and a MySQL server where every person with access to tremor_prod
is credentialed and has signed the DUA.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
from pathlib import Path

import pandas as pd

from tremor.db import fetch_df, get_conn, insert_df, tbl
from tremor.download import DATA_DIR

ECG_DIR = DATA_DIR / "mimic-iv-ecg"
EXT_DIR = DATA_DIR / "ecg-ext-icd"
DIAG_SOURCES = ("ed_diag_ed", "ed_diag_hosp", "hosp_diag_hosp")
DIAG_COLUMNS = ["study_id", "subject_id", "icd_code", "icd_version", "source"]
CTX_COLS = [
    "study_id", "subject_id", "ecg_time", "ed_stay_id", "ed_hadm_id", "hosp_hadm_id", "gender", "age",
    "anchor_age", "anchor_year", "dod", "ecg_no_within_stay", "ecg_taken_in_ed", "ecg_taken_in_hosp",
    "ecg_taken_in_ed_or_hosp", "fold", "strat_fold",
]
CHUNK = 50_000


_BLANK_CODES = {"", "NA", "NAN", "NONE", "NULL"}


def _clean_code(value) -> str:
    """Normalize one list item to an ICD code (no dots or spaces, upper case); '' for blanks."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    code = re.sub(r"[^A-Za-z0-9]", "", str(value)).upper()
    return "" if code in _BLANK_CODES else code


def parse_code_list(value) -> list[str]:
    """Turn one diagnosis-list cell into a list of codes. Handles Python/JSON list strings and
    delimited strings; returns [] for empty/NaN. Codes lose dots, whitespace and case, e.g.
    "[' G20 ', 'I48.0']" -> ["G20", "I480"]. Duplicates are kept; explode_* de-duplicates rows.
    (Format of the Ext-ICD cells should be checked against the real file on first load.)"""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    if isinstance(value, (list, tuple, set)):
        items = list(value)
    else:
        s = str(value).strip()
        if not s or s in ("[]", "()"):
            return []
        items = None
        if s[0] in "[(":
            for loader in (json.loads, ast.literal_eval):
                try:
                    parsed = loader(s)
                except Exception:
                    continue
                if isinstance(parsed, (list, tuple, set)):
                    items = list(parsed)
                    break
        if items is None:
            items = re.split(r"[;,|\s]+", s.strip("[]()"))
    codes = (_clean_code(item) for item in items)
    return [code for code in codes if code]


def infer_icd_version(code: str) -> int:
    """9 for digit-first codes (3320), 10 for letter-first codes (G20, I480).

    ICD-9 V codes (V3000) and E codes (E8809) also start with a letter, so text alone cannot
    tell them from ICD-10 V/E codes; they infer as 10. Pass version=9 to the loader when a
    source list is known to use ICD-9.
    """
    if not code:
        raise ValueError("empty ICD code")
    return 9 if code[0].isdigit() else 10


def explode_diagnosis_list(df: pd.DataFrame, field: str, source: str,
                           version: int | None = None) -> pd.DataFrame:
    """Split one Ext-ICD diagnosis-list column into one row per (ecg, code).

    Empty lists produce no rows; codes are normalized and duplicate codes collapse to one row.
    version=None infers 9 or 10 per code; pass 9 or 10 to force one version for the column.
    """
    if version is not None and version not in (9, 10):
        raise ValueError(f"icd_version must be 9 or 10, got {version!r}")
    rows = []
    if field in df.columns:
        for sid, subj, cell in zip(df["study_id"], df["subject_id"], df[field]):
            for code in parse_code_list(cell):
                ver = infer_icd_version(code) if version is None else version
                rows.append((int(sid), int(subj), code, ver, source))
    out = pd.DataFrame(rows, columns=DIAG_COLUMNS)
    return out.drop_duplicates(ignore_index=True)


def explode_diagnoses(df: pd.DataFrame, sources=DIAG_SOURCES, version=None) -> pd.DataFrame:
    """Wide Ext-ICD rows -> long (study_id, subject_id, icd_code, icd_version, source).

    version may be None (infer per code), 9 or 10 (force for every source), or a dict mapping
    a source column to 9, 10 or None. Duplicate (ecg, code, version, source) rows collapse.
    """
    frames = []
    for src in sources:
        if src not in df.columns:
            continue
        src_version = version.get(src) if isinstance(version, dict) else version
        frames.append(explode_diagnosis_list(df, src, src, src_version))
    if not frames:
        return pd.DataFrame(columns=DIAG_COLUMNS)
    return pd.concat(frames, ignore_index=True).drop_duplicates(ignore_index=True)


def _table_columns(conn, table: str) -> list[str]:
    return list(fetch_df(conn, f"SHOW COLUMNS FROM `{table}`")["Field"])


def load_records(conn) -> None:
    df = pd.read_csv(ECG_DIR / "record_list.csv", parse_dates=["ecg_time"])
    cols = _table_columns(conn, tbl("ecg_records", "prod"))
    n = insert_df(conn, tbl("ecg_records", "prod"), df[[c for c in cols if c in df.columns]])
    print("ecg_records", n, "rows")


def load_machine(conn) -> None:
    cols = _table_columns(conn, tbl("machine_measurements", "prod"))
    total = 0
    for chunk in pd.read_csv(ECG_DIR / "machine_measurements.csv", chunksize=CHUNK, low_memory=False):
        keep = [c for c in cols if c in chunk.columns]
        if total == 0:
            missing = sorted(set(cols) - set(keep))
            if missing:
                print("machine_measurements: columns not in CSV, left NULL:", missing)
        if "ecg_time" in chunk.columns:
            chunk["ecg_time"] = pd.to_datetime(chunk["ecg_time"], errors="coerce")
        total += insert_df(conn, tbl("machine_measurements", "prod"), chunk[keep])
    print("machine_measurements", total, "rows")


def load_context_and_diagnosis(conn, which: set[str]) -> None:
    path = EXT_DIR / "records_w_diag_icd10.csv"
    ctx_total = diag_total = 0
    for chunk in pd.read_csv(path, chunksize=CHUNK, low_memory=False):
        if "context" in which:
            ctx = chunk[[c for c in CTX_COLS if c in chunk.columns]].copy()
            for c in ("ecg_time", "dod"):
                if c in ctx.columns:
                    ctx[c] = pd.to_datetime(ctx[c], errors="coerce")
            if "dod" in ctx.columns:
                ctx["dod"] = ctx["dod"].dt.date
            for c in ("ecg_taken_in_ed", "ecg_taken_in_hosp", "ecg_taken_in_ed_or_hosp"):
                if c in ctx.columns:
                    ctx[c] = ctx[c].astype("Int64")
            ctx_total += insert_df(conn, tbl("ecg_context", "prod"), ctx)
        if "diagnosis" in which:
            diag_total += insert_df(conn, tbl("ecg_diagnosis", "prod"), explode_diagnoses(chunk))
        print(f"  ... context {ctx_total}, diagnosis {diag_total}", end="\r")
    print(f"\necg_context {ctx_total} rows, ecg_diagnosis {diag_total} rows")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--confirm-credentialed", action="store_true",
                    help="I am credentialed, signed the DUA, and everyone with access to tremor_prod is too")
    ap.add_argument("--only", nargs="+", choices=["records", "machine", "context", "diagnosis"])
    a = ap.parse_args()
    if not a.confirm_credentialed:
        raise SystemExit("Refusing to load credentialed data without --confirm-credentialed (see docs/DATA_GOVERNANCE.md).")
    which = set(a.only or ["records", "machine", "context", "diagnosis"])
    with get_conn("prod") as conn:
        if "records" in which:
            load_records(conn)
        if "machine" in which:
            load_machine(conn)
        if which & {"context", "diagnosis"}:
            load_context_and_diagnosis(conn, which & {"context", "diagnosis"})


if __name__ == "__main__":
    main()
