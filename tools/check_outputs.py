"""Check analysis outputs against their expected shape, WITHOUT printing any data.

    python tools/check_outputs.py --root reports/real --part stats          # real-data outputs (run on the server)
    python tools/check_outputs.py --root reports --part stats --synthetic   # outputs of a module's --synthetic run

It reports only file names, column names and what is wrong (never values), so its output is safe to paste into an
issue or a pull request. Exit code 0 means "ok"; 1 means at least one problem.

What it checks for each part: the expected files exist; each CSV has exactly the expected columns in order;
probabilities and p-values are between 0 and 1; percentages are between 0 and 100; confidence intervals have
low <= high; figures are real PNG files; and, for real data, that no count from 1 to 10 appears unsuppressed
(they must be written as "<11"). Synthetic runs skip the suppression check, because they are not suppressed.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

SUMMARY = ["feature_set", "model", "n_train", "n_test", "cv_auc_mean", "cv_auc_std", "test_auc",
           "accuracy", "sensitivity", "specificity", "precision"]

# part -> list of (relative path, expected columns or None for a figure, checks)
# checks: dict with optional keys "unit" (columns in 0..1), "pct" (0..100), "counts" (suppressed counts),
#         "ci" (list of (low, high) column pairs), "positive" (columns > 0), "rows" (exact row count)
CONTRACT: dict[str, list[tuple[str, list[str] | None, dict]]] = {
    "cohort": [
        ("tables/cohort_steps.csv", ["step", "count"], {"counts": ["count"], "non_increasing": "count"}),
    ],
    "quality": [
        ("tables/missingness.csv", ["variable", "control_n", "control_missing", "control_missing_pct",
                                    "case_n", "case_missing", "case_missing_pct"],
         {"pct": ["control_missing_pct", "case_missing_pct"], "counts": ["control_missing", "case_missing"]}),
        ("tables/lead_counts.csv", ["tremor_n_leads", "control_count", "case_count"],
         {"counts": ["control_count", "case_count"], "rows": 9}),
        ("figures/missingness.png", None, {}),
    ],
    "stats": [
        ("tables/describe_continuous.csv", ["variable", "control_n", "control_median", "control_q1", "control_q3",
                                            "case_n", "case_median", "case_q1", "case_q3"], {}),
        ("tables/describe_categorical.csv", ["variable", "control_n", "control_count", "control_pct",
                                             "case_n", "case_count", "case_pct"],
         {"pct": ["control_pct", "case_pct"], "counts": ["control_count", "case_count"]}),
        ("tables/compare_continuous.csv", ["variable", "case_n", "control_n", "u_statistic", "p_value",
                                           "rank_biserial", "p_adjusted", "significant", "mean_difference",
                                           "t_statistic", "t_p_value", "t_p_adjusted", "t_significant"],
         {"unit": ["p_value", "p_adjusted", "t_p_value", "t_p_adjusted"]}),
        ("tables/compare_categorical.csv", ["variable", "case_n", "control_n", "case_pct", "control_pct", "test",
                                            "p_value", "odds_ratio", "p_adjusted", "significant"],
         {"unit": ["p_value", "p_adjusted"], "pct": ["case_pct", "control_pct"]}),
    ],
    "distribution": [
        ("tables/distribution.csv", ["variable", "group", "n", "mean", "sd", "p05", "p95", "skewness",
                                     "excess_kurtosis", "skewed"],
         {"counts": ["n"], "ci": [("p05", "p95")]}),
    ],
    "effects": [
        ("tables/effect_sizes.csv", ["variable", "case_n", "control_n", "case_median", "control_median",
                                     "median_difference", "ci_low", "ci_high", "ci_excludes_zero"],
         {"ci": [("ci_low", "ci_high")]}),
    ],
    "models": [
        ("results/summary.csv", SUMMARY,
         {"unit": ["cv_auc_mean", "test_auc", "accuracy", "sensitivity", "specificity", "precision"], "rows": 4}),
        ("results/roc.csv", ["feature_set", "model", "fpr", "tpr", "auc"], {"unit": ["fpr", "tpr", "auc"]}),
        ("results/calibration.csv", ["feature_set", "model", "prob_pred", "prob_true"],
         {"unit": ["prob_pred", "prob_true"]}),
    ],
    "checks": [
        ("results/auc_ci.csv", ["feature_set", "model", "auc", "ci_low", "ci_high", "n_resamples_used"],
         {"unit": ["auc", "ci_low", "ci_high"], "ci": [("ci_low", "ci_high")], "rows": 4}),
        ("results/auc_difference.csv", ["model", "auc_a", "auc_b", "difference", "ci_low", "ci_high", "p_value",
                                        "n_resamples_used"],
         {"unit": ["auc_a", "auc_b", "p_value"], "ci": [("ci_low", "ci_high")], "rows": 2}),
        ("results/permutation_importance.csv", ["feature", "importance_mean", "importance_std", "model"], {}),
        ("results/lr_coefficients.csv", ["feature", "coefficient", "odds_ratio_per_sd"],
         {"positive": ["odds_ratio_per_sd"]}),
        ("results/sensitivity.csv", SUMMARY + ["subset"], {"unit": ["test_auc"]}),
    ],
    "figures": [
        (f"figures/{name}.png", None, {})
        for name in ["cohort_flow", "feature_boxplots", "lead_heatmap", "roc_curves", "calibration"]
    ],
}
PARTS = list(CONTRACT)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _numeric(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def check_file(path: Path, columns: list[str] | None, rules: dict, suppression: bool) -> list[str]:
    """Problems with one output file. Messages name files and columns only, never values."""
    name = path.as_posix()
    if not path.exists():
        return [f"{name}: missing"]
    if columns is None:
        data = path.read_bytes()
        if not data.startswith(PNG_SIGNATURE) or len(data) < 1000:
            return [f"{name}: not a valid PNG figure"]
        return []
    try:
        df = pd.read_csv(path)
    except Exception:  # noqa: BLE001 (any parse failure is a problem; do not echo content)
        return [f"{name}: cannot be read as CSV"]
    problems = []
    if list(df.columns) != columns:
        problems.append(f"{name}: columns are not exactly {columns}")
        return problems
    if "rows" in rules and len(df) != rules["rows"]:
        problems.append(f"{name}: expected {rules['rows']} rows")
    if len(df) == 0:
        problems.append(f"{name}: has no rows")
    for col in rules.get("unit", []):
        v = _numeric(df[col]).dropna()
        if ((v < 0) | (v > 1)).any():
            problems.append(f"{name}: {col} has values outside 0 to 1 in {int(((v < 0) | (v > 1)).sum())} rows")
    for col in rules.get("pct", []):
        v = _numeric(df[col]).dropna()
        if ((v < 0) | (v > 100)).any():
            problems.append(f"{name}: {col} has values outside 0 to 100")
    for col in rules.get("positive", []):
        v = _numeric(df[col]).dropna()
        if (v <= 0).any():
            problems.append(f"{name}: {col} must be greater than 0")
    for lo, hi in rules.get("ci", []):
        a, b = _numeric(df[lo]), _numeric(df[hi])
        bad = (a > b) & a.notna() & b.notna()
        if bad.any():
            problems.append(f"{name}: {lo} is greater than {hi} in {int(bad.sum())} rows")
    if "non_increasing" in rules:
        v = _numeric(df[rules["non_increasing"]]).dropna().to_numpy()
        if (v[1:] > v[:-1]).any():
            problems.append(f"{name}: {rules['non_increasing']} increases from one step to the next")
    if suppression:
        for col in rules.get("counts", []):
            v = _numeric(df[col])
            small = (v >= 1) & (v <= 10)
            if small.any():
                problems.append(f"{name}: {col} has {int(small.sum())} unsuppressed small counts (must be \"<11\")")
    return problems


def check_part(root: Path, part: str, suppression: bool = True) -> list[str]:
    problems = []
    for rel, columns, rules in CONTRACT[part]:
        problems += check_file(root / rel, columns, rules, suppression)
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="reports/real for real data, reports for synthetic runs")
    ap.add_argument("--part", required=True, choices=PARTS + ["all"])
    ap.add_argument("--synthetic", action="store_true", help="outputs came from --synthetic runs: skip suppression")
    a = ap.parse_args(argv)
    parts = PARTS if a.part == "all" else [a.part]
    root = Path(a.root)
    problems = []
    n_files = 0
    for part in parts:
        n_files += len(CONTRACT[part])
        problems += check_part(root, part, suppression=not a.synthetic)
    if problems:
        print(f"PROBLEMS in {', '.join(parts)} outputs under {root}:")
        for p in problems:
            print("  - " + p)
        return 1
    plural = "s" if n_files != 1 else ""
    print(f"ok: {', '.join(parts)} outputs look right ({n_files} file{plural} checked under {root})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
