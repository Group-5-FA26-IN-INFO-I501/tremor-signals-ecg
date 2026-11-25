"""Build and store the one-row-per-patient analysis table.

Assembles the cohort, tabular ECG features, report flags and waveform tremor summaries
into the shape every analysis reads (``analysis_table.ALL_COLUMNS``), stores it in the
``analysis_table`` database table, and loads it back with the caller's own credentials.
Assembly is a pure function; only the build, store and load helpers touch the database.
"""
from __future__ import annotations

import argparse
from typing import Any

import pandas as pd

from tremor.analysis_table import ALL_COLUMNS, QUALITY_COLS, TREMOR_COLS, validate_analysis_table
from tremor.db import fetch_df, get_conn, insert_df, render, resolve_env, tbl
from tremor.tabular import assemble, derive_features, flag_reports, load_tabular
from tremor.waveform_summary import summarize_leads

COHORT_SQL = "SELECT subject_id, study_id, match_group, label FROM {cohort}"
TREMOR_SQL = (
    "SELECT t.study_id, t.lead, t.band_power, t.rel_band_power, t.peak_freq_hz "
    "FROM {tremor_features} t JOIN {cohort} c ON c.study_id = t.study_id"
)
DELETE_SQL = "DELETE FROM `{analysis_table}`"
LOAD_SQL = "SELECT * FROM {analysis_table}"

TREMOR_OUTPUT_COLS = ["study_id"] + TREMOR_COLS + QUALITY_COLS


def assemble_analysis_table(
    cohort: pd.DataFrame,
    measurements: pd.DataFrame,
    context: pd.DataFrame,
    tremor_long: pd.DataFrame,
) -> pd.DataFrame:
    """Assemble the analysis table from raw frames, with no database access.

    cohort: subject_id, study_id, match_group, label.
    measurements: raw machine measurements (see tabular.load_tabular).
    context: study_id, gender, age.
    tremor_long: study_id, lead, band_power, rel_band_power, peak_freq_hz.

    Returns one row per cohort patient with exactly ALL_COLUMNS. Patients without
    usable waveform leads keep NaN tremor values and an integer tremor_n_leads of 0.
    """
    features = derive_features(measurements)
    flags = flag_reports(measurements)
    base = assemble(features, flags, cohort, context)

    if tremor_long.empty:
        tremor = pd.DataFrame(columns=TREMOR_OUTPUT_COLS)
    else:
        tremor = summarize_leads(tremor_long)

    table = base.merge(tremor, on="study_id", how="left")
    for column in TREMOR_COLS:
        if column not in table.columns:
            table[column] = float("nan")
    if "tremor_n_leads" not in table.columns:
        table["tremor_n_leads"] = 0
    table["tremor_n_leads"] = table["tremor_n_leads"].fillna(0).astype(int)

    table = table.loc[:, ALL_COLUMNS].reset_index(drop=True)
    validate_analysis_table(table)
    return table


def build_analysis_table(conn: Any, env: str = "prod") -> pd.DataFrame:
    """Build the analysis table from the cohort and feature tables for one environment."""
    cohort = fetch_df(conn, render(COHORT_SQL, env))
    measurements, context = load_tabular(conn, env)
    tremor_long = fetch_df(conn, render(TREMOR_SQL, env))
    return assemble_analysis_table(cohort, measurements, context, tremor_long)


def store_analysis_table(conn: Any, table: pd.DataFrame, env: str = "prod") -> int:
    """Replace the stored analysis table with ``table`` and return the rows written."""
    name = tbl("analysis_table", env)
    cur = conn.cursor()
    cur.execute(render(DELETE_SQL, env))
    cur.close()
    return int(insert_df(conn, name, table))


def load_analysis_table(env: str = "prod") -> pd.DataFrame:
    """Read the stored analysis table with the caller's own credentials and validate it."""
    with get_conn(env) as conn:
        table = fetch_df(conn, render(LOAD_SQL, env))
    validate_analysis_table(table)
    return table


def main(argv: list[str] | None = None) -> int:
    """Build and store the analysis table, printing counts only and never rows."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--env", choices=["demo", "prod"], default=None)
    args = ap.parse_args(argv)

    env = resolve_env(args.env)
    with get_conn(env) as conn:
        table = build_analysis_table(conn, env)
        stored = store_analysis_table(conn, table, env)

    patients = int(table["study_id"].nunique())
    cases = int((table["label"] == 1).sum())
    print(f"{patients} patients, {cases} cases, {stored} rows stored")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
