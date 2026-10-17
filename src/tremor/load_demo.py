"""Create the schema and load demo CSVs into MySQL.

    python -m tremor.load_demo
"""
from __future__ import annotations

import pandas as pd

from tremor.db import ROOT, get_conn, insert_df, run_sql_file, tbl
from tremor.download import DATA_DIR

CLIN = DATA_DIR / "mimic-iv-demo" / "hosp"
ECG = DATA_DIR / "mimic-iv-ecg-demo"

SPEC = {
    "patients": (CLIN / "patients.csv.gz", ["subject_id", "gender", "anchor_age", "anchor_year", "anchor_year_group", "dod"]),
    "admissions": (CLIN / "admissions.csv.gz", ["hadm_id", "subject_id", "admittime", "dischtime", "admission_type"]),
    "diagnoses_icd": (CLIN / "diagnoses_icd.csv.gz", ["subject_id", "hadm_id", "seq_num", "icd_code", "icd_version"]),
}


def load_ecg_records(path=ECG / "record_list.csv") -> pd.DataFrame:
    df = pd.read_csv(path)
    # record_list columns: subject_id, study_id, file_name, ecg_time, path
    df["ecg_time"] = pd.to_datetime(df["ecg_time"])
    return df[["study_id", "subject_id", "file_name", "ecg_time", "path"]]


def main() -> None:
    # Demo CSVs always go into the DEMO database.
    with get_conn("demo") as conn:
        run_sql_file(conn, ROOT / "sql" / "schema.sql", "demo")
        for table, (path, cols) in SPEC.items():
            df = pd.read_csv(path, usecols=cols)[cols]
            print(table, insert_df(conn, tbl(table, "demo"), df), "rows")
        print("ecg_records", insert_df(conn, tbl("ecg_records", "demo"), load_ecg_records()), "rows")


if __name__ == "__main__":
    main()
