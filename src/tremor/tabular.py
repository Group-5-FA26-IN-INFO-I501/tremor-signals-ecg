"""Tabular feature extraction from MIMIC-IV-ECG machine measurements.

Extract numeric features and assemble them with labels and patient groups for classification.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from tremor.db import fetch_df, get_conn, render, resolve_env, tbl

UNIT_MS = 1.0   # milliseconds per unit of the interval columns. The MIMIC-IV-ECG data dictionary (v1.0) lists
                # rr_interval, p_onset, p_end, qrs_onset, qrs_end and t_end in msec. Keep it a single module constant.

PLAUSIBLE = {"heart_rate_bpm": (20, 250), "pr_ms": (60, 400), "p_duration_ms": (20, 250),
             "qrs_ms": (40, 250), "qt_ms": (200, 700), "qtc_bazett_ms": (250, 700)}

REPORT_FLAGS = {
    "pacemaker": ["pacemaker", "paced"],
    "atrial_fibrillation": ["atrial fibrillation", "afib"],
    "bundle_branch_block": ["bundle branch block"],
    "prolonged_qt": ["prolonged qt"],
    "ventricular_hypertrophy": ["ventricular hypertrophy"]
}


def derive_features(df: pd.DataFrame, unit_ms: float = UNIT_MS) -> pd.DataFrame:
    """Derive numeric features from machine measurements.

    Input has columns: rr_interval, p_onset, p_end, qrs_onset, qrs_end, t_end,
    p_axis, qrs_axis, t_axis, and report_0 through report_17.

    Returns a new DataFrame with study_id, subject_id and derived numeric columns in milliseconds:
        heart_rate_bpm = 60000 / (rr_interval * unit_ms)
        pr_ms = (qrs_onset - p_onset) * unit_ms
        p_duration_ms = (p_end - p_onset) * unit_ms
        qrs_ms = (qrs_end - qrs_onset) * unit_ms
        qt_ms = (t_end - qrs_onset) * unit_ms
        qtc_bazett_ms = qt_ms / sqrt(rr_s), where rr_s = rr_interval * unit_ms / 1000
        p_axis, qrs_axis, t_axis (passed through but set to NaN if outside [-180, 180])
        All derived values outside PLAUSIBLE ranges become NaN.
    """
    # Make a copy to avoid modifying the input
    result = df.copy()
    
    # Handle missing or invalid inputs
    mask = (df["rr_interval"] <= 0) | (df["rr_interval"].isna())
    result["heart_rate_bpm"] = np.where(mask, np.nan, 60000.0 / (df["rr_interval"] * unit_ms))
    
    # PR interval
    mask = (df["qrs_onset"] < df["p_onset"]) | (df["qrs_onset"].isna()) | (df["p_onset"].isna())
    result["pr_ms"] = np.where(mask, np.nan, (df["qrs_onset"] - df["p_onset"]) * unit_ms)
    
    # P duration
    mask = (df["p_end"] < df["p_onset"]) | (df["p_end"].isna()) | (df["p_onset"].isna())
    result["p_duration_ms"] = np.where(mask, np.nan, (df["p_end"] - df["p_onset"]) * unit_ms)
    
    # QRS duration
    mask = (df["qrs_end"] < df["qrs_onset"]) | (df["qrs_end"].isna()) | (df["qrs_onset"].isna())
    result["qrs_ms"] = np.where(mask, np.nan, (df["qrs_end"] - df["qrs_onset"]) * unit_ms)
    
    # QT interval
    mask = (df["t_end"] < df["qrs_onset"]) | (df["t_end"].isna()) | (df["qrs_onset"].isna())
    result["qt_ms"] = np.where(mask, np.nan, (df["t_end"] - df["qrs_onset"]) * unit_ms)
    
    # QTc (Bazett's formula)
    mask = (df["rr_interval"] <= 0) | (df["rr_interval"].isna()) | (result["qt_ms"].isna())
    rr_s = (df["rr_interval"].where(~mask) * unit_ms) / 1000.0
    result["qtc_bazett_ms"] = result["qt_ms"] / np.sqrt(rr_s)
    
    # Axis values
    for axis_col in ["p_axis", "qrs_axis", "t_axis"]:
        mask = (df[axis_col] < -180) | (df[axis_col] > 180) | (df[axis_col].isna())
        result[axis_col] = np.where(mask, np.nan, df[axis_col])
    
    # Apply plausible range checks
    for col, (low, high) in PLAUSIBLE.items():
        mask = (result[col] < low) | (result[col] > high) | (result[col].isna())
        result[col] = np.where(mask, np.nan, result[col])
    
    return result


def flag_reports(df: pd.DataFrame, flags: dict[str, list[str]] = REPORT_FLAGS) -> pd.DataFrame:
    """Flag reports for automated exclusion and sensitivity checks.

    Input has columns: study_id, subject_id, report_0 through report_17.
    Returns a new DataFrame with study_id, subject_id and boolean columns for each flag.
    These are automated machine reads, so they are for exclusion and sensitivity checks,
    not for clinical claims.
    """
    # Combine all report columns into one string per row
    report_cols = [col for col in df.columns if col.startswith("report_")]
    
    # Create a combined report string, handling NaNs and missing columns
    combined_reports = df[report_cols].fillna("").apply(lambda x: " ".join(x), axis=1).str.lower()
    
    # Create flag columns
    result = df[["study_id", "subject_id"]].copy()
    
    for flag_name, substrings in flags.items():
        # Check if any substring is present in the combined report
        mask = combined_reports.str.contains("|".join(substrings), case=False, na=False)
        result[f"flag_{flag_name}"] = mask
    
    return result


def assemble(features: pd.DataFrame, cohort: pd.DataFrame, context: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Assemble features, labels and groups for classification.

    Input:
        features: DataFrame with study_id, subject_id, and numeric features
        cohort: DataFrame with study_id, subject_id, label, match_group
        context: DataFrame with study_id, gender, age

    Returns:
        X: numeric features (no id or label columns)
        y: labels as int
        groups: subject_id as Series

    Raises:
        ValueError if a subject_id appears more than once.
    """
    # Inner join on study_id
    merged = features.merge(cohort[["study_id", "label", "match_group"]], on="study_id", how="inner")
    merged = merged.merge(context[["study_id", "gender", "age"]], on="study_id", how="inner")
    merged = merged.reset_index(drop=True)
    
    # Check for duplicate subject_ids
    subject_counts = merged["subject_id"].value_counts()
    if (subject_counts > 1).any():
        raise ValueError(f"Duplicate subject_id(s) found: {subject_counts[subject_counts > 1].index.tolist()}")
    
    # Prepare X matrix
    x_cols = [col for col in features.columns if col not in ("study_id", "subject_id")]
    x_cols.extend(["age", "sex_male"])
    
    merged["sex_male"] = (merged["gender"] == "M").astype(int)
    X = merged[x_cols].copy()
    
    # Prepare y and groups
    y = merged["label"].astype(int)
    groups = merged["subject_id"]
    
    return X, y, groups


def load_tabular(conn, env: str = "prod") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load machine measurements and context data.

    Returns:
        (measurements_df, context_df) with columns from machine_measurements joined to cohort,
        and study_id, gender, age from ecg_context.
    """
    # Load machine measurements joined to cohort
    sql1 = render("""
        SELECT m.*, c.subject_id, c.label, c.match_group
        FROM {machine_measurements} m
        JOIN {cohort} c USING (study_id)
    """, env)
    
    # Load context data
    sql2 = render("""
        SELECT study_id, gender, age
        FROM {ecg_context}
    """, env)
    
    measurements_df = fetch_df(conn, sql1)
    context_df = fetch_df(conn, sql2)
    
    return measurements_df, context_df
