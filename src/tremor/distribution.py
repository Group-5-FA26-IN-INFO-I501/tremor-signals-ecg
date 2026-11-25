"""Describe continuous-variable distributions by case-control group."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as st

from tremor.analysis_table import (
    ECG_FEATURE_COLS,
    TREMOR_COLS,
    validate_analysis_table,
)
from tremor.synthetic import make_analysis_table


DISTRIBUTION_VARIABLES = ["age"] + ECG_FEATURE_COLS + TREMOR_COLS
GROUPS = [(0, "control"), (1, "case")]
MIN_N = 11
SKEW_THRESHOLD = 1.0
OUTPUT_COLUMNS = [
    "variable",
    "group",
    "n",
    "mean",
    "sd",
    "p05",
    "p95",
    "skewness",
    "excess_kurtosis",
    "skewed",
]


def group_values(
    table: pd.DataFrame,
    column: str,
    label: int,
) -> pd.Series:
    """Return non-missing numeric values for one variable and group."""
    values = pd.to_numeric(table[column], errors="coerce").astype(float)
    return values.loc[table["label"] == label].dropna()


def describe_values(values: pd.Series) -> dict:
    """Describe one group's values without reporting patient-level extremes."""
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
        excess_kurtosis = float(
            st.kurtosis(values, fisher=True, bias=False)
        )

    skewed = bool(
        not np.isnan(skewness)
        and abs(skewness) > SKEW_THRESHOLD
    )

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


def distribution_summary(
    table: pd.DataFrame,
    columns: list[str],
) -> pd.DataFrame:
    """Summarize each continuous variable separately for controls and cases."""
    rows = []

    for column in columns:
        for label, group_name in GROUPS:
            values = group_values(table, column, label)
            rows.append(
                {
                    "variable": column,
                    "group": group_name,
                    **describe_values(values),
                }
            )

    output = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    output["n"] = output["n"].astype(int)
    output["skewed"] = output["skewed"].astype(bool)
    return output


def run_all(table: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Validate an analysis table and produce its distribution summary."""
    validate_analysis_table(table)
    return {
        "distribution": distribution_summary(
            table,
            DISTRIBUTION_VARIABLES,
        )
    }


def main(argv: list[str] | None = None) -> int:
    """Write distribution summaries for synthetic data only."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true")
    parser.add_argument("--out", default="reports/tables")
    args = parser.parse_args(argv)

    if not args.synthetic:
        print(
            "Only --synthetic is available here; "
            "real data runs through tremor.run_analysis."
        )
        return 2

    table = make_analysis_table()
    results = run_all(table)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    for key, frame in results.items():
        path = out_dir / f"{key}.csv"
        frame.to_csv(path, index=False)
        print(path)

    return 0


if __name__ == "__main__":
    sys.exit(main())