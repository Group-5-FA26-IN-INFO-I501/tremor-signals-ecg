"""Table 1 (cohort characteristics) and the CONSORT-style flow table. Pure functions on DataFrames."""
from __future__ import annotations

from typing import Sequence

import numpy as np
import pandas as pd


def flow_table(steps: list[tuple[str, int]]) -> pd.DataFrame:
    """
    Create a CONSORT-style flow table from a sequence of steps and counts.

    Args:
        steps: List of (step name, count) tuples in order.
               Each count must be non-negative and not greater than the previous count.

    Returns:
        DataFrame with columns: step (str), n (int), removed (int).
        removed is 0 for the first row and (previous_n - current_n) for later rows.

    Raises:
        ValueError: If steps is empty, contains negative counts, or has decreasing counts.
    """
    if not steps:
        raise ValueError("Steps list cannot be empty")

    names = [name for name, _ in steps]
    counts = [count for _, count in steps]

    if any(c < 0 for c in counts):
        raise ValueError("All counts must be non-negative")

    for i in range(1, len(counts)):
        if counts[i] > counts[i - 1]:
            raise ValueError("Each count must not be greater than the previous count")

    removed = [0] + [counts[i - 1] - counts[i] for i in range(1, len(counts))]

    return pd.DataFrame({
        "step": names,
        "n": counts,
        "removed": removed
    })


def table1(
    df: pd.DataFrame,
    group_col: str = "label",
    continuous: Sequence[str] = (),
    categorical: Sequence[str] = (),
) -> pd.DataFrame:
    """
    Create a Table 1 (cohort characteristics) from a patient-level DataFrame.

    Args:
        df: DataFrame with one row per patient.
        group_col: Column name containing 0 (control) and 1 (case) values.
        continuous: List of column names to treat as continuous variables.
        categorical: List of column names to treat as categorical variables.

    Returns:
        DataFrame with columns: variable, level, controls, cases, missing, smd.
        All values in controls/cases columns are strings. A group with no non-missing values for a
        variable shows "NA".

    Raises:
        ValueError: On invalid inputs (missing columns, invalid group values, etc.).
    """
    if group_col not in df.columns:
        raise ValueError(f"Group column '{group_col}' not found in DataFrame")

    labels = df[group_col]
    if not set(labels.unique()).issubset({0, 1}):
        raise ValueError(f"Group column '{group_col}' must contain only 0 and 1 values")

    if labels.isin([0]).sum() < 1:
        raise ValueError(f"Group column '{group_col}' must contain at least one control (0)")
    if labels.isin([1]).sum() < 1:
        raise ValueError(f"Group column '{group_col}' must contain at least one case (1)")

    for col in continuous:
        if col not in df.columns:
            raise ValueError(f"Continuous column '{col}' not found in DataFrame")

    for col in categorical:
        if col not in df.columns:
            raise ValueError(f"Categorical column '{col}' not found in DataFrame")

    controls = df[df[group_col] == 0]
    cases = df[df[group_col] == 1]

    rows = []

    # N row
    rows.append({
        "variable": "N",
        "level": "",
        "controls": str(len(controls)),
        "cases": str(len(cases)),
        "missing": 0,
        "smd": float("nan")
    })

    # Continuous variables
    for col in continuous:
        # Drop NaNs separately for each group
        controls_vals = controls[col].dropna()
        cases_vals = cases[col].dropna()

        # Calculate missing count for the whole DataFrame
        missing_count = int(df[col].isna().sum())

        # Calculate median and quartiles
        if len(cases_vals) >= 1:
            cases_median = np.percentile(cases_vals, 50)
            cases_q1, cases_q3 = np.percentile(cases_vals, [25, 75])
            cases_str = f"{cases_median:.1f} [{cases_q1:.1f}, {cases_q3:.1f}]"
        else:
            cases_str = "NA"

        if len(controls_vals) >= 1:
            controls_median = np.percentile(controls_vals, 50)
            controls_q1, controls_q3 = np.percentile(controls_vals, [25, 75])
            controls_str = f"{controls_median:.1f} [{controls_q1:.1f}, {controls_q3:.1f}]"
        else:
            controls_str = "NA"

        # SMD calculation
        smd_val = float("nan")
        if len(cases_vals) >= 2 and len(controls_vals) >= 2:
            cases_mean = np.mean(cases_vals.to_numpy(float))
            controls_mean = np.mean(controls_vals.to_numpy(float))
            cases_var = np.var(cases_vals.to_numpy(float), ddof=1)
            controls_var = np.var(controls_vals.to_numpy(float), ddof=1)
            pooled_sd = np.sqrt((cases_var + controls_var) / 2)
            if pooled_sd != 0:
                smd_val = abs(cases_mean - controls_mean) / pooled_sd

        rows.append({
            "variable": col,
            "level": "",
            "controls": controls_str,
            "cases": cases_str,
            "missing": missing_count,
            "smd": smd_val
        })

    # Categorical variables
    for col in categorical:
        # Get all unique levels from the whole DataFrame (excluding NaNs)
        all_levels = sorted(df[col].dropna().unique(), key=str)

        # Calculate missing count for the whole DataFrame
        missing_count = int(df[col].isna().sum())

        # For each level, calculate counts and percentages
        for level in all_levels:
            controls_level_vals = controls[col][controls[col] == level]
            cases_level_vals = cases[col][cases[col] == level]

            controls_count = len(controls_level_vals)
            cases_count = len(cases_level_vals)

            # Calculate percentages
            controls_pct = float("nan")
            cases_pct = float("nan")

            if len(controls[col].dropna()) > 0:
                controls_pct = 100 * controls_count / len(controls[col].dropna())
            if len(cases[col].dropna()) > 0:
                cases_pct = 100 * cases_count / len(cases[col].dropna())

            # SMD calculation for proportions
            smd_val = float("nan")
            if not (np.isnan(controls_pct) or np.isnan(cases_pct)):
                p0 = controls_pct / 100.0
                p1 = cases_pct / 100.0
                denom = (p0 * (1 - p0) + p1 * (1 - p1)) / 2
                if denom != 0:
                    smd_val = abs(p1 - p0) / np.sqrt(denom)

            rows.append({
                "variable": col,
                "level": str(level),
                "controls": f"{controls_count} ({controls_pct:.1f}%)" if not np.isnan(controls_pct) else "NA",
                "cases": f"{cases_count} ({cases_pct:.1f}%)" if not np.isnan(cases_pct) else "NA",
                "missing": missing_count,
                "smd": smd_val
            })

    return pd.DataFrame(rows)
