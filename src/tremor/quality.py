"""Data quality checks and small-count suppression for analysis outputs."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from tremor.analysis_table import (
    DEMOGRAPHIC_COLS,
    ECG_FEATURE_COLS,
    TREMOR_COLS,
    validate_analysis_table,
)
from tremor.synthetic import make_analysis_table


CHECK_COLUMNS = DEMOGRAPHIC_COLS + ECG_FEATURE_COLS + TREMOR_COLS
SUPPRESS_BELOW = 11
CASE_LABEL = "Parkinson's"
CONTROL_LABEL = "Control"


def missingness_by_group(
    table: pd.DataFrame,
    columns: list[str] = CHECK_COLUMNS,
) -> pd.DataFrame:
    """Summarize missing values by case-control group for selected variables."""
    rows = []

    for column in columns:
        values = pd.to_numeric(table[column], errors="coerce")

        control_mask = table["label"] == 0
        case_mask = table["label"] == 1

        control_values = values[control_mask]
        case_values = values[case_mask]

        control_n = int(len(control_values))
        case_n = int(len(case_values))

        control_missing = int(control_values.isna().sum())
        case_missing = int(case_values.isna().sum())

        control_missing_pct = (
            100.0 * control_missing / control_n
            if control_n > 0
            else np.nan
        )
        case_missing_pct = (
            100.0 * case_missing / case_n
            if case_n > 0
            else np.nan
        )

        rows.append(
            {
                "variable": column,
                "control_n": control_n,
                "control_missing": control_missing,
                "control_missing_pct": control_missing_pct,
                "case_n": case_n,
                "case_missing": case_missing,
                "case_missing_pct": case_missing_pct,
            }
        )

    return pd.DataFrame(
        rows,
        columns=[
            "variable",
            "control_n",
            "control_missing",
            "control_missing_pct",
            "case_n",
            "case_missing",
            "case_missing_pct",
        ],
    )


def lead_count_distribution(table: pd.DataFrame) -> pd.DataFrame:
    """Count controls and cases for each possible number of usable tremor leads."""
    leads = pd.to_numeric(table["tremor_n_leads"], errors="coerce")
    rows = []

    for n_leads in range(9):
        rows.append(
            {
                "tremor_n_leads": n_leads,
                "control_count": int(
                    ((table["label"] == 0) & (leads == n_leads)).sum()
                ),
                "case_count": int(
                    ((table["label"] == 1) & (leads == n_leads)).sum()
                ),
            }
        )

    return pd.DataFrame(
        rows,
        columns=["tremor_n_leads", "control_count", "case_count"],
    )


def suppress_small_counts(
    df: pd.DataFrame,
    count_columns: list[str],
    threshold: int = SUPPRESS_BELOW,
) -> pd.DataFrame:
    """Suppress positive counts below the threshold and hide matching percentages."""
    out = df.copy()

    for column in count_columns:
        numeric = pd.to_numeric(out[column], errors="coerce")
        suppressed = (numeric > 0) & (numeric < threshold)

        out[column] = out[column].astype(object)
        out.loc[suppressed, column] = f"<{threshold}"

        if column.endswith("_count"):
            pct_column = column.removesuffix("_count") + "_pct"
        else:
            pct_column = column + "_pct"

        if pct_column in out.columns:
            out.loc[suppressed, pct_column] = np.nan

    return out


def plot_missingness(missing_df: pd.DataFrame) -> Figure:
    """Plot missing percentages for controls and Parkinson's cases."""
    n = len(missing_df)
    y = np.arange(n)

    fig = Figure()
    ax = fig.subplots()

    ax.barh(
        y - 0.2,
        missing_df["control_missing_pct"],
        height=0.4,
        facecolor="white",
        edgecolor="black",
        label=CONTROL_LABEL,
    )
    ax.barh(
        y + 0.2,
        missing_df["case_missing_pct"],
        height=0.4,
        facecolor="0.8",
        edgecolor="black",
        hatch="//",
        label=CASE_LABEL,
    )

    ax.set_yticks(y, list(missing_df["variable"]))
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Missing (%)")
    ax.legend()

    return fig


def main(argv: list[str] | None = None) -> int:
    """Run synthetic data-quality checks and write tables and a figure."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true")
    parser.add_argument("--out-tables", default="reports/tables")
    parser.add_argument("--out-figures", default="reports/figures")
    args = parser.parse_args(argv)

    if not args.synthetic:
        print(
            "Only --synthetic is available here. "
            "Real data runs through tremor.run_analysis."
        )
        return 2

    table = make_analysis_table()
    validate_analysis_table(table)

    tables_dir = Path(args.out_tables)
    figures_dir = Path(args.out_figures)

    tables_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    missing = missingness_by_group(table)
    missing_shared = suppress_small_counts(
        missing,
        ["control_missing", "case_missing"],
    )

    lead_counts = lead_count_distribution(table)
    lead_counts_shared = suppress_small_counts(
        lead_counts,
        ["control_count", "case_count"],
    )

    missing_path = tables_dir / "missingness.csv"
    lead_counts_path = tables_dir / "lead_counts.csv"
    figure_path = figures_dir / "missingness.png"

    missing_shared.to_csv(missing_path, index=False)
    lead_counts_shared.to_csv(lead_counts_path, index=False)

    fig = plot_missingness(missing)
    fig.savefig(figure_path, dpi=200, bbox_inches="tight")

    print(missing_path)
    print(lead_counts_path)
    print(figure_path)

    return 0


if __name__ == "__main__":
    sys.exit(main())