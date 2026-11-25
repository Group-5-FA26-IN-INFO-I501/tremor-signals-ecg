"""Bootstrap effect sizes for Parkinson's case-control group differences."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from tremor.analysis_table import TREMOR_COLS, validate_analysis_table
from tremor.synthetic import make_analysis_table


EFFECT_VARIABLES = TREMOR_COLS + [
    "qtc_bazett_ms",
    "heart_rate_bpm",
    "qrs_ms",
]


def _clean_values(values) -> np.ndarray:
    """Convert values to floats and remove missing values."""
    numeric = pd.to_numeric(pd.Series(values), errors="coerce")
    return numeric.dropna().to_numpy(dtype=float)


def median_difference(case_values, control_values) -> float:
    """Return median(case) minus median(control), ignoring missing values."""
    cases = _clean_values(case_values)
    controls = _clean_values(control_values)

    if len(cases) == 0 or len(controls) == 0:
        return float("nan")

    return float(np.median(cases) - np.median(controls))


def bootstrap_median_difference(
    case_values,
    control_values,
    n_resamples: int = 2000,
    confidence: float = 0.95,
    seed: int = 0,
) -> tuple[float, float]:
    """Return a percentile bootstrap interval for the difference in medians."""
    cases = _clean_values(case_values)
    controls = _clean_values(control_values)

    if len(cases) < 2 or len(controls) < 2:
        return float("nan"), float("nan")

    rng = np.random.default_rng(seed)
    diffs = np.empty(n_resamples, dtype=float)

    for i in range(n_resamples):
        case_resample = rng.choice(cases, size=len(cases), replace=True)
        control_resample = rng.choice(
            controls,
            size=len(controls),
            replace=True,
        )
        diffs[i] = np.median(case_resample) - np.median(control_resample)

    alpha = 1.0 - confidence
    ci_low = np.percentile(diffs, 100.0 * alpha / 2.0)
    ci_high = np.percentile(diffs, 100.0 * (1.0 - alpha / 2.0))

    return float(ci_low), float(ci_high)


def effect_size_table(
    table: pd.DataFrame,
    columns: list[str] = EFFECT_VARIABLES,
    n_resamples: int = 2000,
    confidence: float = 0.95,
    seed: int = 0,
) -> pd.DataFrame:
    """Build median differences and percentile bootstrap intervals by variable."""
    rows = []

    for column in columns:
        case_values = _clean_values(table.loc[table["label"] == 1, column])
        control_values = _clean_values(table.loc[table["label"] == 0, column])

        case_median = (
            float(np.median(case_values))
            if len(case_values) > 0
            else float("nan")
        )
        control_median = (
            float(np.median(control_values))
            if len(control_values) > 0
            else float("nan")
        )

        difference = median_difference(case_values, control_values)
        ci_low, ci_high = bootstrap_median_difference(
            case_values,
            control_values,
            n_resamples=n_resamples,
            confidence=confidence,
            seed=seed,
        )

        ci_excludes_zero = bool(
            (not np.isnan(ci_low))
            and (not np.isnan(ci_high))
            and (ci_low > 0 or ci_high < 0)
        )

        rows.append(
            {
                "variable": column,
                "case_n": int(len(case_values)),
                "control_n": int(len(control_values)),
                "case_median": case_median,
                "control_median": control_median,
                "median_difference": difference,
                "ci_low": ci_low,
                "ci_high": ci_high,
                "ci_excludes_zero": ci_excludes_zero,
            }
        )

    return pd.DataFrame(
        rows,
        columns=[
            "variable",
            "case_n",
            "control_n",
            "case_median",
            "control_median",
            "median_difference",
            "ci_low",
            "ci_high",
            "ci_excludes_zero",
        ],
    )


def main(argv: list[str] | None = None) -> int:
    """Run the effect-size analysis on synthetic data only."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true")
    parser.add_argument("--out", default="reports/tables")
    parser.add_argument("--n-resamples", type=int, default=2000)
    args = parser.parse_args(argv)

    if not args.synthetic:
        print(
            "Only --synthetic is available here. "
            "Real data runs through tremor.run_analysis."
        )
        return 2

    table = make_analysis_table()
    validate_analysis_table(table)

    results = effect_size_table(
        table,
        n_resamples=args.n_resamples,
    )

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    output_path = out_dir / "effect_sizes.csv"

    results.to_csv(output_path, index=False)

    print(results)

    return 0


if __name__ == "__main__":
    sys.exit(main())