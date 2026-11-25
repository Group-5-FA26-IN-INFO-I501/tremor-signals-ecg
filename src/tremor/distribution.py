"""Describe the shape of each continuous variable in the analysis table.

For every variable and each group (controls first, then cases) this reports the count, mean,
standard deviation, 5th and 95th percentiles, skewness and excess kurtosis, plus a flag for
strongly skewed variables. The statistics module uses these summaries to justify medians and
Mann-Whitney U tests for skewed variables such as tremor power, and mean and SD for
near-symmetric variables such as age.

Privacy: minima and maxima are never reported, because on real data they are single patients'
values. The 5th and 95th percentiles stand in for the extremes. A group with fewer than MIN_N
non-missing values reports its count only, with every statistic set to NaN.

Run on the fake analysis table with:

    python -m tremor.distribution --synthetic

Numbers from synthetic data are fake and must never be reported as findings.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
from scipy import stats as st

from tremor.analysis_table import ECG_FEATURE_COLS, TREMOR_COLS, validate_analysis_table

DISTRIBUTION_VARIABLES = ["age"] + ECG_FEATURE_COLS + TREMOR_COLS
GROUPS = [(0, "control"), (1, "case")]   # (label value, group name), in this output order
MIN_N = 11                               # fewer values than this in a group: statistics are not reported
SKEW_THRESHOLD = 1.0                     # |skewness| above this counts as strongly skewed
OUTPUT_COLUMNS = ["variable", "group", "n", "mean", "sd", "p05", "p95", "skewness", "excess_kurtosis", "skewed"]


def group_values(table: pd.DataFrame, column: str, label: int) -> pd.Series:
    """Non-missing float values of one column for one label value."""
    values = pd.to_numeric(table[column], errors="coerce").astype(float)
    return values.loc[table["label"] == label].dropna()


def describe_values(values: pd.Series) -> dict[str, float | int | bool]:
    """Count, mean, SD, 5th and 95th percentiles, skewness, excess kurtosis and skew flag.

    A group with fewer than MIN_N values reports its count only, because statistics from a
    handful of patients are close to individual values. Constant values have no shape, so their
    skewness and excess kurtosis are NaN.
    """
    n = int(len(values))
    if n < MIN_N:
        return {
            "n": n,
            "mean": float("nan"),
            "sd": float("nan"),
            "p05": float("nan"),
            "p95": float("nan"),
            "skewness": float("nan"),
            "excess_kurtosis": float("nan"),
            "skewed": False,
        }
    mean = float(values.mean())
    sd = float(values.std(ddof=1))
    p05 = float(values.quantile(0.05))
    p95 = float(values.quantile(0.95))
    if values.nunique() < 2:
        skewness = float("nan")
        excess_kurtosis = float("nan")
    else:
        skewness = float(st.skew(values, bias=False))
        excess_kurtosis = float(st.kurtosis(values, fisher=True, bias=False))
    skewed = bool(not pd.isna(skewness) and abs(skewness) > SKEW_THRESHOLD)
    return {
        "n": n,
        "mean": mean,
        "sd": sd,
        "p05": p05,
        "p95": p95,
        "skewness": skewness,
        "excess_kurtosis": excess_kurtosis,
        "skewed": skewed,
    }


def distribution_summary(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """One row per variable and group, controls first, with the OUTPUT_COLUMNS in order."""
    rows = []
    for column in columns:
        for label, group_name in GROUPS:
            row = {"variable": column, "group": group_name}
            row.update(describe_values(group_values(table, column, label)))
            rows.append(row)
    return pd.DataFrame(rows, columns=OUTPUT_COLUMNS)


def run_all(table: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Validate the analysis table and return the distribution summary."""
    validate_analysis_table(table)
    return {"distribution": distribution_summary(table, DISTRIBUTION_VARIABLES)}


def main(argv: list[str] | None = None) -> int:
    """Command line entry point. With --synthetic, write the distribution table as a CSV file."""
    parser = argparse.ArgumentParser(description="Distribution summary for the analysis table.")
    parser.add_argument("--synthetic", action="store_true", help="use the fake analysis table")
    parser.add_argument("--out", default="reports/tables", help="folder for the CSV table")
    args = parser.parse_args(argv)
    if not args.synthetic:
        print("Only --synthetic is available here; real data runs through tremor.run_analysis.")
        return 2
    from tremor.synthetic import make_analysis_table

    results = run_all(make_analysis_table())
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in results.items():
        path = out_dir / f"{name}.csv"
        frame.to_csv(path, index=False)
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
