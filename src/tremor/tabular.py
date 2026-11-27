"""Build ECG features and the tabular analysis table from machine measurements.

Pure functions accept pandas DataFrames so they can be checked with synthetic rows.
Durations are in milliseconds, heart rate is in beats per minute, and axes are in degrees.
Only load_tabular reads from MySQL. Automated report flags are machine reads for
exclusions and comparisons, not clinical labels.
"""
from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

from tremor.analysis_table import DEMOGRAPHIC_COLS, ECG_FEATURE_COLS, FLAG_COLS, ID_COLS
from tremor.db import fetch_df, render

UNIT_MS = 1.0  # MIMIC-IV-ECG intervals are milliseconds; axes are degrees.

PLAUSIBLE = {
    "heart_rate_bpm": (20, 250),
    "pr_ms": (60, 400),
    "p_duration_ms": (20, 250),
    "qrs_ms": (40, 250),
    "qt_ms": (200, 700),
    "qtc_bazett_ms": (250, 700),
}

REPORT_COLS = [f"report_{i}" for i in range(18)]

# Validated against the real prod report vocabulary (166 distinct statements matching the
# device and condition keywords). The include and exclude phrases cover the device and
# condition statements and leave the look-alikes unflagged: wandering atrial pacemaker (a
# rhythm, not a device), atrial flutter (not fibrillation), short qt interval (not prolonged
# qt), and the "hypertrophy and/or ischemia" st-t descriptors (not a ventricular hypertrophy
# call), while long qtc and biventricular hypertrophy are flagged. See docs/DATA_DICTIONARY.md.
REPORT_FLAGS = {
    "pacemaker": {"include": ["paced", "pacemaker", "pacing"], "exclude": ["wandering atrial pacemaker"]},
    "atrial_fibrillation": {"include": ["atrial fibrillation", "afib"], "exclude": []},
    "bundle_branch_block": {"include": ["bundle branch block", "rbbb", "lbbb"], "exclude": []},
    "prolonged_qt": {"include": ["prolonged qt", "long qt", "qt prolongation"], "exclude": []},
    "ventricular_hypertrophy": {"include": ["ventricular hypertrophy", "lvh", "rvh"], "exclude": []},
}


def derive_features(df: pd.DataFrame, unit_ms: float = UNIT_MS) -> pd.DataFrame:
    """Convert machine measurements to ECG features without changing df.

    Input is one row per ECG with identifiers and raw interval/axis columns.
    Missing or invalid measurements become NaN. Output has identifiers followed
    by ECG_FEATURE_COLS; durations and QTc are ms, heart rate is bpm, and
    electrical axes are degrees.
    """
    measurement_columns = (
        "rr_interval", "p_onset", "p_end", "qrs_onset", "qrs_end", "t_end",
        "p_axis", "qrs_axis", "t_axis",
    )
    raw = pd.DataFrame(index=df.index)
    for name in measurement_columns:
        source = df[name] if name in df.columns else pd.Series(np.nan, index=df.index)
        raw[name] = pd.to_numeric(source, errors="coerce").astype(float)

    result = pd.DataFrame(index=df.index)
    for name in ("study_id", "subject_id"):
        result[name] = df[name].copy() if name in df.columns else np.nan

    unit = pd.to_numeric(pd.Series([unit_ms]), errors="coerce").iloc[0]
    valid_unit = bool(pd.notna(unit) and np.isfinite(unit) and unit > 0)
    rr = raw["rr_interval"].where(raw["rr_interval"] > 0)

    def duration(end_name: str, start_name: str) -> pd.Series:
        end = raw[end_name]
        start = raw[start_name]
        value = (end - start) * float(unit) if valid_unit else pd.Series(np.nan, index=df.index)
        valid = (
            end.notna() & start.notna()
            & np.isfinite(end) & np.isfinite(start)
            & end.gt(start) & valid_unit
        )
        return value.where(valid)

    heart_rate = 60000.0 / (rr * float(unit)) if valid_unit else pd.Series(np.nan, index=df.index)
    derived = {
        "heart_rate_bpm": heart_rate,
        "pr_ms": duration("qrs_onset", "p_onset"),
        "p_duration_ms": duration("p_end", "p_onset"),
        "qrs_ms": duration("qrs_end", "qrs_onset"),
        "qt_ms": duration("t_end", "qrs_onset"),
    }
    for name, values in derived.items():
        low, high = PLAUSIBLE[name]
        result[name] = values.where(
            values.notna() & np.isfinite(values) & values.between(low, high, inclusive="both")
        )

    rr_seconds = rr * float(unit) / 1000.0 if valid_unit else pd.Series(np.nan, index=df.index)
    qtc = result["qt_ms"] / np.sqrt(rr_seconds)
    low, high = PLAUSIBLE["qtc_bazett_ms"]
    result["qtc_bazett_ms"] = qtc.where(
        qtc.notna() & np.isfinite(qtc) & qtc.between(low, high, inclusive="both")
    )

    for name in ("p_axis", "qrs_axis", "t_axis"):
        values = raw[name]
        result[name] = values.where(
            values.notna() & np.isfinite(values) & values.between(-180, 180, inclusive="both")
        )

    return result.loc[:, ["study_id", "subject_id", *ECG_FEATURE_COLS]].reset_index(drop=True)


def flag_reports(df: pd.DataFrame, flags: dict[str, dict[str, list[str]]] = REPORT_FLAGS) -> pd.DataFrame:
    """Find automated report phrases for exclusions and comparisons, not diagnoses.

    Input has study_id, subject_id, and any available report_0 to report_17
    fields. Output contains those identifiers and boolean report flags. Report
    phrases are machine-generated reads, not clinical labels.
    """
    reports = [name for name in REPORT_COLS if name in df.columns]
    if reports:
        text = (
            df[reports]
            .fillna("")
            .astype(str)
            .agg(" ".join, axis=1)
            .str.lower()
            .map(lambda value: re.sub(r"\s+", " ", value).strip())
        )
    else:
        text = pd.Series("", index=df.index, dtype=object)

    output = df[["study_id", "subject_id"]].copy()
    for name in FLAG_COLS:
        output[name] = False
    for name, phrases in flags.items():
        flag_column = f"flag_{name}"
        if flag_column not in output.columns:
            continue
        def contains_flag(value: str) -> bool:
            remaining = value
            for phrase in phrases.get("exclude", []):
                if phrase:
                    remaining = remaining.replace(phrase.lower(), " ")
            return any(phrase.lower() in remaining for phrase in phrases.get("include", []) if phrase)
        output[flag_column] = text.map(contains_flag).astype(bool)
    return output.loc[:, ["study_id", "subject_id", *FLAG_COLS]]


def assemble(
    features: pd.DataFrame,
    flags: pd.DataFrame,
    cohort: pd.DataFrame,
    context: pd.DataFrame,
) -> pd.DataFrame:
    """Join features, report flags, cohort, and demographics into the analysis table.

    The cohort determines which patients appear. Inputs are DataFrames from
    derive_features, flag_reports, the cohort table, and ECG context.
    Output columns follow ID_COLS + DEMOGRAPHIC_COLS + ECG_FEATURE_COLS +
    FLAG_COLS; features use ms, bpm, and degrees, and flags are booleans.
    """
    if cohort["subject_id"].duplicated().any():
        raise ValueError("cohort must have no more than one ECG per subject_id")

    feature_rows = features.drop(columns=["subject_id"], errors="ignore")
    flag_rows = flags.drop(columns=["subject_id"], errors="ignore")
    result = cohort.copy()
    result = result.merge(context[["study_id", "gender", "age"]], on="study_id", how="left")
    result = result.merge(feature_rows, on="study_id", how="left")
    result = result.merge(flag_rows, on="study_id", how="left")

    gender = result["gender"].astype("string").str.upper()
    result["sex_male"] = gender.map({"M": 1.0, "F": 0.0})
    result["label"] = pd.to_numeric(result["label"], errors="raise").astype(int)
    for name in FLAG_COLS:
        if name not in result.columns:
            result[name] = False
        else:
            result[name] = result[name].fillna(False).astype(bool)
    for name in ECG_FEATURE_COLS:
        if name not in result.columns:
            result[name] = np.nan
    return result.loc[:, ID_COLS + DEMOGRAPHIC_COLS + ECG_FEATURE_COLS + FLAG_COLS].reset_index(drop=True)


MEASUREMENTS_SQL = "SELECT m.* FROM {machine_measurements} m JOIN {cohort} c ON c.study_id = m.study_id"
CONTEXT_SQL = "SELECT x.study_id, x.gender, x.age FROM {ecg_context} x JOIN {cohort} c ON c.study_id = x.study_id"


def load_tabular(conn: Any, env: str = "prod") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load raw ECG measurements and demographic context from MySQL.

    Returns (measurements_df, context_df). The first has machine-measurement
    fields; the second has study ID, gender, and age. No rows are printed.
    """
    return (
        fetch_df(conn, render(MEASUREMENTS_SQL, env)),
        fetch_df(conn, render(CONTEXT_SQL, env)),
    )
