"""Check the format of the credentialed Ext-ICD file before the first load. Run it on the server.

    python -m tremor.check_diag_file [--rows 5000]

Reads only the first rows. It prints column names, category counts and the SHAPE of the diagnosis cells (letters
become A and digits become 9), never a patient id, date, or real code. Use it to confirm `parse_code_list` matches.
"""
from __future__ import annotations

import argparse
import re
from collections import Counter

import pandas as pd

from tremor.load_full import CTX_COLS, DIAG_SOURCES, EXT_DIR, parse_code_list

PATH = EXT_DIR / "records_w_diag_icd10.csv"
ICD10 = re.compile(r"^[A-Z][0-9][0-9A-Z]{1,5}$")
ICD9 = re.compile(r"^([0-9]{3,5}|[EV][0-9]{2,4})$")
SMALL_SETS = ["gender", "ecg_taken_in_ed", "ecg_taken_in_hosp", "ecg_taken_in_ed_or_hosp"]


def shape(cell, limit: int = 60) -> str:
    """A cell with letters turned into A and digits into 9, so its format can be shown without its content."""
    return re.sub(r"[0-9]", "9", re.sub(r"[A-Za-z]", "A", str(cell)))[:limit]


def code_kind(code: str) -> str:
    return "icd10" if ICD10.match(code) else "icd9" if ICD9.match(code) else "other"


def diag_summary(cells: pd.Series) -> dict:
    """Format statistics for one diagnosis-list column."""
    cells = cells.reset_index(drop=True)
    parsed = [parse_code_list(c) for c in cells]
    nonblank = [c for c in cells if not (pd.isna(c) or str(c).strip() in ("", "[]"))]
    kinds = Counter(code_kind(code) for codes in parsed for code in codes)
    return {
        "rows": len(cells),
        "non_empty": len(nonblank),
        "parsed_to_nothing": sum(1 for c, codes in zip(cells, parsed) if c in nonblank and not codes),
        "codes": sum(len(codes) for codes in parsed),
        "max_codes_in_one_cell": max((len(codes) for codes in parsed), default=0),
        "code_kinds": dict(kinds),
        "shapes_of_first_cells": dict(Counter(shape(c) for c in nonblank[:200]).most_common(3)),
    }


def column_report(columns: list[str]) -> dict:
    return {
        "context_missing": [c for c in CTX_COLS if c not in columns],
        "diagnosis_missing": [c for c in DIAG_SOURCES if c not in columns],
        "extra": [c for c in columns if c not in CTX_COLS and c not in DIAG_SOURCES],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=5000)
    a = ap.parse_args()
    if not PATH.exists():
        print(f"MISSING {PATH}")
        return 1
    df = pd.read_csv(PATH, nrows=a.rows, low_memory=False)
    rep = column_report(list(df.columns))
    print(f"read {len(df)} rows, {len(df.columns)} columns")
    print("columns we expect but the file lacks (context):", rep["context_missing"])
    print("diagnosis columns we expect but the file lacks:", rep["diagnosis_missing"])
    print("columns in the file we do not load:", rep["extra"])
    for c in SMALL_SETS:
        if c in df.columns and df[c].nunique() <= 10:
            print(f"{c} values:", dict(df[c].value_counts(dropna=False)))
    bad = 0
    for src in DIAG_SOURCES:
        if src in df.columns:
            s = diag_summary(df[src])
            print(f"\n{src}: {s}")
            bad += s["parsed_to_nothing"] > 0 or s["code_kinds"].get("other", 0) > 0
    print("\n" + ("OK: parse_code_list handled every cell" if not bad and not rep["diagnosis_missing"]
                  else "CHECK: some cells did not parse or look like ICD codes; see above before loading"))
    return 1 if bad or rep["diagnosis_missing"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
