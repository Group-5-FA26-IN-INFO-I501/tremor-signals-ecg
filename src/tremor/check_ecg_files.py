"""Compare the downloaded MIMIC-IV-ECG files with our table definitions, using column names only.

    python -m tremor.check_ecg_files

Reads the header row of each CSV (never a data row) and the data dictionary text, and reports columns that
would be dropped or left NULL by the loader. Safe to paste the output.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

from tremor.download import DATA_DIR

ECG_DIR = DATA_DIR / "mimic-iv-ecg"
SQL_DIR = Path(__file__).resolve().parents[2] / "sql"
SCHEMAS = ("schema.sql", "schema_full.sql")
# CSV file -> table placeholder in sql/schema.sql and sql/schema_full.sql
FILES = {"record_list.csv": "ecg_records", "machine_measurements.csv": "machine_measurements"}
DICTIONARY = "machine_measurements_data_dictionary.csv"
NOT_COLUMNS = {"PRIMARY", "INDEX", "KEY", "UNIQUE", "FOREIGN", "CONSTRAINT"}


def schema_columns(sql: str) -> dict[str, list[str]]:
    """Table placeholder -> column names, from CREATE TABLE statements written with {placeholders}."""
    out: dict[str, list[str]] = {}
    for m in re.finditer(r"CREATE TABLE IF NOT EXISTS \{(\w+)\}\s*\((.*?)\n\)\s*;", sql, re.S):
        body = re.sub(r"--[^\n]*", "", m.group(2))
        parts, depth, cur = [], 0, ""
        for ch in body:
            depth += ch == "("
            depth -= ch == ")"
            if ch == "," and depth == 0:
                parts.append(cur)
                cur = ""
            else:
                cur += ch
        parts.append(cur)
        cols = [p.split()[0].strip("`") for p in parts if p.strip() and p.split()[0].upper() not in NOT_COLUMNS]
        out[m.group(1)] = cols
    return out


def header(path: Path) -> list[str]:
    with open(path, newline="") as f:
        return next(csv.reader(f))


def compare(csv_cols: list[str], table_cols: list[str]) -> dict[str, list[str]]:
    """Columns the loader will fill, leave NULL (table only), or ignore (CSV only)."""
    have = set(csv_cols)
    return {
        "loaded": [c for c in table_cols if c in have],
        "left_null": [c for c in table_cols if c not in have],
        "ignored": [c for c in csv_cols if c not in set(table_cols)],
    }


def undocumented(csv_cols: list[str], dictionary_text: str) -> list[str]:
    """CSV columns whose name never appears in the data dictionary (a hint to read it, not an error)."""
    words = set(re.findall(r"[A-Za-z0-9_]+", dictionary_text))
    return [c for c in csv_cols if c not in words and not re.fullmatch(r"report_\d+", c)]


def main() -> int:
    tables = schema_columns("\n".join((SQL_DIR / f).read_text() for f in SCHEMAS))
    problems = 0
    for name, table in FILES.items():
        path = ECG_DIR / name
        if not path.exists():
            print(f"MISSING {path}")
            problems += 1
            continue
        res = compare(header(path), tables[table])
        print(f"{name} -> {table}: {len(res['loaded'])} columns loaded")
        for key, label in (("left_null", "in table, not in CSV (left NULL)"), ("ignored", "in CSV, not in table (dropped)")):
            if res[key]:
                print(f"  {label}: {res[key]}")
        problems += bool(res["left_null"])
    d = ECG_DIR / DICTIONARY
    if d.exists():
        cols = header(ECG_DIR / "machine_measurements.csv") if (ECG_DIR / "machine_measurements.csv").exists() else []
        gap = undocumented(cols, d.read_text(errors="replace"))
        print(f"{DICTIONARY}: " + (f"not mentioned in it: {gap}" if gap else "every column is described"))
    else:
        print(f"note: {DICTIONARY} not downloaded, skipped the dictionary check")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
