"""Case versus control statistics on the analysis table.

Descriptive tables and comparisons for the report. Continuous variables use medians and
interquartile ranges with Mann-Whitney U tests, the main test, plus Welch's t-test on the
means as a supplementary check. Categorical variables use counts and percentages with
Fisher's exact test or a chi-square test. Each family of p values is adjusted separately
with the Benjamini-Hochberg false discovery rate.

Run on the fake analysis table with:

    python -m tremor.stats --synthetic

Numbers from synthetic data are fake and must never be reported as findings.
"""
from __future__ import annotations

import argparse
import sys
import warnings
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as st
from scipy.stats import contingency

from tremor.analysis_table import ECG_FEATURE_COLS, FLAG_COLS, TREMOR_COLS, validate_analysis_table

CONTINUOUS_VARIABLES = ["age"] + ECG_FEATURE_COLS + TREMOR_COLS
CATEGORICAL_VARIABLES = ["sex_male"] + FLAG_COLS
ALPHA = 0.05


def adjust_pvalues(pvalues: Sequence[float] | np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg adjusted p values, with missing values kept as NaN."""
    values = np.asarray(pvalues, dtype=float)
    adjusted = values.copy()
    present = ~np.isnan(values)
    if present.any():
        adjusted[present] = st.false_discovery_control(values[present], method="bh")
    return adjusted


def _case_control_values(table: pd.DataFrame, column: str) -> tuple[pd.Series, pd.Series]:
    """Non-missing values of one column for cases (label 1) and controls (label 0)."""
    values = pd.to_numeric(table[column], errors="coerce").astype(float)
    labels = table["label"]
    return values.loc[labels == 1].dropna(), values.loc[labels == 0].dropna()


def _yes_counts(table: pd.DataFrame, column: str, label: int) -> tuple[int, int, float]:
    """Non-missing count, yes count (value equal to 1) and percentage for one group."""
    values = pd.to_numeric(table[column], errors="coerce").astype(float)
    values = values.loc[table["label"] == label].dropna()
    n = int(values.size)
    count = int((values == 1).sum())
    pct = 100.0 * count / n if n else float("nan")
    return n, count, pct


def describe_continuous(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Median and interquartile range for continuous variables, cases and controls."""
    rows = []
    for column in columns:
        case_values, control_values = _case_control_values(table, column)
        rows.append({
            "variable": column,
            "control_n": int(control_values.size),
            "control_median": float(control_values.median()),
            "control_q1": float(control_values.quantile(0.25)),
            "control_q3": float(control_values.quantile(0.75)),
            "case_n": int(case_values.size),
            "case_median": float(case_values.median()),
            "case_q1": float(case_values.quantile(0.25)),
            "case_q3": float(case_values.quantile(0.75)),
        })
    return pd.DataFrame(rows, columns=[
        "variable", "control_n", "control_median", "control_q1", "control_q3",
        "case_n", "case_median", "case_q1", "case_q3",
    ])


def describe_categorical(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Yes counts and percentages for categorical variables, cases and controls."""
    rows = []
    for column in columns:
        control_n, control_count, control_pct = _yes_counts(table, column, 0)
        case_n, case_count, case_pct = _yes_counts(table, column, 1)
        rows.append({
            "variable": column,
            "control_n": control_n,
            "control_count": control_count,
            "control_pct": control_pct,
            "case_n": case_n,
            "case_count": case_count,
            "case_pct": case_pct,
        })
    return pd.DataFrame(rows, columns=[
        "variable", "control_n", "control_count", "control_pct",
        "case_n", "case_count", "case_pct",
    ])


def compare_continuous(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Mann-Whitney U and Welch t-tests for continuous variables, each with Benjamini-Hochberg adjustment.

    Mann-Whitney U is the main test because several variables are skewed. Welch's t-test (unequal
    variances) compares means as a supplementary check; its p values are adjusted as their own family.
    """
    rows = []
    for column in columns:
        case_values, control_values = _case_control_values(table, column)
        case_n = int(case_values.size)
        control_n = int(control_values.size)
        u_statistic = p_value = rank_biserial = float("nan")
        mean_difference = t_statistic = t_p_value = float("nan")
        if case_n >= 2 and control_n >= 2:
            res = st.mannwhitneyu(case_values, control_values, alternative="two-sided")
            u_statistic = float(res.statistic)
            p_value = float(res.pvalue)
            rank_biserial = 2.0 * u_statistic / (case_n * control_n) - 1.0
            mean_difference = float(case_values.mean() - control_values.mean())
            with warnings.catch_warnings(), np.errstate(divide="ignore", invalid="ignore"):
                warnings.simplefilter("ignore", RuntimeWarning)   # constant groups give NaN, not an error
                t_res = st.ttest_ind(case_values, control_values, equal_var=False, alternative="two-sided")
            t_statistic = float(t_res.statistic)
            t_p_value = float(t_res.pvalue)
        rows.append({
            "variable": column,
            "case_n": case_n,
            "control_n": control_n,
            "u_statistic": u_statistic,
            "p_value": p_value,
            "rank_biserial": rank_biserial,
            "mean_difference": mean_difference,
            "t_statistic": t_statistic,
            "t_p_value": t_p_value,
        })
    out = pd.DataFrame(rows, columns=[
        "variable", "case_n", "control_n", "u_statistic", "p_value", "rank_biserial",
        "mean_difference", "t_statistic", "t_p_value",
    ])
    out["p_adjusted"] = adjust_pvalues(out["p_value"].to_numpy())
    out["significant"] = (out["p_adjusted"] < ALPHA).astype(bool)
    out["t_p_adjusted"] = adjust_pvalues(out["t_p_value"].to_numpy())
    out["t_significant"] = (out["t_p_adjusted"] < ALPHA).astype(bool)
    return out[[
        "variable", "case_n", "control_n", "u_statistic", "p_value", "rank_biserial", "p_adjusted",
        "significant", "mean_difference", "t_statistic", "t_p_value", "t_p_adjusted", "t_significant",
    ]]


def compare_categorical(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Fisher's exact or chi-square tests for categorical variables, with adjusted p values."""
    rows = []
    for column in columns:
        control_n, control_count, control_pct = _yes_counts(table, column, 0)
        case_n, case_count, case_pct = _yes_counts(table, column, 1)
        test_name: str | None = None
        p_value = float("nan")
        odds_ratio = float("nan")
        if case_n == 0 or control_n == 0:
            test_name = None
        else:
            t = np.asarray([
                [case_count, case_n - case_count],
                [control_count, control_n - control_count],
            ], dtype=int)
            if (t.sum(axis=0) == 0).any():
                test_name = "none"
            else:
                expected = contingency.expected_freq(t)
                if (expected < 5).any():
                    test_name = "fisher"
                    p_value = float(st.fisher_exact(t, alternative="two-sided").pvalue)
                else:
                    test_name = "chi-square"
                    p_value = float(st.chi2_contingency(t, correction=True).pvalue)
                with np.errstate(divide="ignore", invalid="ignore"):
                    odds_ratio = float(contingency.odds_ratio(t, kind="sample").statistic)
        rows.append({
            "variable": column,
            "case_n": case_n,
            "control_n": control_n,
            "case_pct": case_pct,
            "control_pct": control_pct,
            "test": test_name,
            "p_value": p_value,
            "odds_ratio": odds_ratio,
        })
    out = pd.DataFrame(rows, columns=[
        "variable", "case_n", "control_n", "case_pct", "control_pct",
        "test", "p_value", "odds_ratio",
    ])
    out["p_adjusted"] = adjust_pvalues(out["p_value"].to_numpy())
    out["significant"] = (out["p_adjusted"] < ALPHA).astype(bool)
    return out


def run_all(table: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Validate the analysis table and return the four descriptive and comparison tables."""
    validate_analysis_table(table)
    return {
        "describe_continuous": describe_continuous(table, CONTINUOUS_VARIABLES),
        "compare_continuous": compare_continuous(table, CONTINUOUS_VARIABLES),
        "describe_categorical": describe_categorical(table, CATEGORICAL_VARIABLES),
        "compare_categorical": compare_categorical(table, CATEGORICAL_VARIABLES),
    }


def main(argv: list[str] | None = None) -> int:
    """Command line entry point. With --synthetic, write the four tables as CSV files."""
    parser = argparse.ArgumentParser(description="Case versus control statistics on the analysis table.")
    parser.add_argument("--synthetic", action="store_true", help="use the fake analysis table")
    parser.add_argument("--out", default="reports/tables", help="folder for the CSV tables")
    args = parser.parse_args(argv)
    if not args.synthetic:
        print("Only --synthetic is available until the credentialed data is loaded.")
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
