"""Run any part of the real-data analysis and write suppressed outputs.

One command every real-data analysis goes through:

    python -m tremor.run_analysis --env prod --part stats
    python -m tremor.run_analysis --env prod --part all

Each part reads the stored analysis table, calls the same functions as that module's
``--synthetic`` main, suppresses small counts, and writes files that match
``tools/check_outputs.py``. Only file paths are printed, never data rows.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
from matplotlib.figure import Figure

PARTS = ["quality", "stats", "effects", "distribution", "models", "checks", "figures"]
BOXPLOT_FEATURES = ["tremor_rel_power_median", "tremor_band_power_median", "qtc_bazett_ms", "heart_rate_bpm"]

LEADS_SQL = (
    "SELECT t.study_id, c.label, t.lead, t.band_power, t.rel_band_power, t.peak_freq_hz "
    "FROM {tremor_features} t JOIN {cohort} c ON c.study_id = t.study_id"
)


def load_table(env: str) -> pd.DataFrame:
    """Read the stored analysis table for one environment."""
    from tremor.build_table import load_analysis_table

    return load_analysis_table(env)


def load_leads(env: str) -> pd.DataFrame:
    """Read the per-lead tremor rows for the cohort."""
    from tremor.db import fetch_df, get_conn, render

    with get_conn(env) as conn:
        return fetch_df(conn, render(LEADS_SQL, env))


def _write_csv(df: pd.DataFrame, root: str, rel: str) -> str:
    """Write ``df`` to ``root/rel`` without the index and return the path."""
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return str(path)


def _save_fig(fig: Figure, root: str, rel: str) -> str:
    """Save ``fig`` to ``root/rel`` at 200 dpi and return the path."""
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    return str(path)


def run_quality(table: pd.DataFrame, root: str, env: str | None = None) -> list[str]:
    """Write missingness and lead-count tables plus the missingness figure."""
    from tremor import quality

    missing = quality.missingness_by_group(table)
    return [
        _write_csv(
            quality.suppress_small_counts(missing, ["control_missing", "case_missing"]),
            root,
            "tables/missingness.csv",
        ),
        _write_csv(
            quality.suppress_small_counts(quality.lead_count_distribution(table), ["control_count", "case_count"]),
            root,
            "tables/lead_counts.csv",
        ),
        _save_fig(quality.plot_missingness(missing), root, "figures/missingness.png"),
    ]


def run_stats(table: pd.DataFrame, root: str, env: str | None = None) -> list[str]:
    """Write the descriptive and comparison statistics tables."""
    from tremor import quality, stats

    results = stats.run_all(table)
    return [
        _write_csv(results["describe_continuous"], root, "tables/describe_continuous.csv"),
        _write_csv(
            quality.suppress_small_counts(results["describe_categorical"], ["control_count", "case_count"]),
            root,
            "tables/describe_categorical.csv",
        ),
        _write_csv(results["compare_continuous"], root, "tables/compare_continuous.csv"),
        _write_csv(results["compare_categorical"], root, "tables/compare_categorical.csv"),
    ]


def run_effects(table: pd.DataFrame, root: str, env: str | None = None) -> list[str]:
    """Write the bootstrap confidence intervals for the median differences."""
    from tremor import effect_sizes

    return [_write_csv(effect_sizes.effect_size_table(table), root, "tables/effect_sizes.csv")]


def run_distribution(table: pd.DataFrame, root: str, env: str | None = None) -> list[str]:
    """Write the distribution summary with small group counts suppressed."""
    from tremor import distribution, quality

    result = distribution.run_all(table)["distribution"]
    return [_write_csv(quality.suppress_small_counts(result, ["n"]), root, "tables/distribution.csv")]


def run_models(table: pd.DataFrame, root: str, env: str | None = None) -> list[str]:
    """Write the model comparison summary, ROC points and calibration points."""
    from tremor import modeling

    summary, roc, calibration = modeling.run_comparison(table)
    return [
        _write_csv(summary, root, "results/summary.csv"),
        _write_csv(roc, root, "results/roc.csv"),
        _write_csv(calibration, root, "results/calibration.csv"),
    ]


def run_checks(table: pd.DataFrame, root: str, env: str | None = None) -> list[str]:
    """Write the uncertainty, importance, coefficient and sensitivity checks."""
    from sklearn.base import clone
    from tremor import model_checks, modeling
    from tremor.analysis_table import FEATURE_SETS

    train, test = modeling.holdout_split(table)
    _, y_test, _ = modeling.get_xy(test, "standard")
    fitted = {}
    probabilities = {}
    for feature_set in FEATURE_SETS:
        X_train, y_train, _ = modeling.get_xy(train, feature_set)
        X_test, _, _ = modeling.get_xy(test, feature_set)
        for model_name, model in modeling.make_models().items():
            fit = clone(model).fit(X_train, y_train)
            fitted[(feature_set, model_name)] = fit
            probabilities[(feature_set, model_name)] = fit.predict_proba(X_test)[:, 1]

    auc_rows = []
    for (feature_set, model_name), prob in probabilities.items():
        row = {"feature_set": feature_set, "model": model_name}
        row.update(model_checks.bootstrap_auc_ci(y_test, prob))
        auc_rows.append(row)
    auc_ci = pd.DataFrame(
        auc_rows,
        columns=["feature_set", "model", "auc", "ci_low", "ci_high", "n_resamples_used"],
    )

    difference_rows = []
    for model_name in modeling.MODEL_NAMES:
        row = {"model": model_name}
        row.update(
            model_checks.paired_auc_difference(
                y_test,
                probabilities[("standard", model_name)],
                probabilities[("standard_plus_tremor", model_name)],
            )
        )
        difference_rows.append(row)
    auc_difference = pd.DataFrame(
        difference_rows,
        columns=["model", "auc_a", "auc_b", "difference", "ci_low", "ci_high", "p_value", "n_resamples_used"],
    )

    X_train_plus, _, _ = modeling.get_xy(train, "standard_plus_tremor")
    X_test_plus, y_test_plus, _ = modeling.get_xy(test, "standard_plus_tremor")
    importance_rows = []
    for model_name in modeling.MODEL_NAMES:
        importance = model_checks.permutation_importance_table(
            fitted[("standard_plus_tremor", model_name)],
            X_test_plus,
            y_test_plus,
        )
        importance["model"] = model_name
        importance_rows.append(importance)
    permutation_importance = pd.concat(importance_rows, ignore_index=True)

    coefficients = model_checks.logistic_coefficients(
        fitted[("standard_plus_tremor", "logistic_regression")],
        list(X_train_plus.columns),
    )

    sensitivity_rows = []
    for subset_name, subset in model_checks.sensitivity_subsets(table).items():
        summary = modeling.run_comparison(subset)[0]
        summary["subset"] = subset_name
        sensitivity_rows.append(summary)
    sensitivity = pd.concat(sensitivity_rows, ignore_index=True)

    return [
        _write_csv(auc_ci, root, "results/auc_ci.csv"),
        _write_csv(auc_difference, root, "results/auc_difference.csv"),
        _write_csv(permutation_importance, root, "results/permutation_importance.csv"),
        _write_csv(coefficients, root, "results/lr_coefficients.csv"),
        _write_csv(sensitivity, root, "results/sensitivity.csv"),
    ]


def run_figures(
    table: pd.DataFrame,
    root: str,
    env: str | None = None,
    leads: pd.DataFrame | None = None,
) -> list[str]:
    """Write the cohort flow, feature boxplots, lead heatmap, ROC and calibration figures."""
    from tremor import modeling, plots

    paths = []
    steps_path = Path(root) / "tables" / "cohort_steps.csv"
    if steps_path.exists():
        steps_frame = pd.read_csv(steps_path)
        counts = pd.to_numeric(steps_frame["count"], errors="coerce")
        steps = [
            (str(step), int(count))
            for step, count in zip(steps_frame["step"], counts)
            if pd.notna(count) and float(count).is_integer()
        ]
        if len(steps) >= 2:
            paths.append(_save_fig(plots.plot_cohort_flow(steps), root, "figures/cohort_flow.png"))

    paths.append(_save_fig(plots.plot_feature_boxplots(table, BOXPLOT_FEATURES), root, "figures/feature_boxplots.png"))
    lead_table = load_leads(env) if leads is None else leads
    paths.append(_save_fig(plots.plot_lead_heatmap(lead_table), root, "figures/lead_heatmap.png"))

    _, roc, calibration = modeling.run_comparison(table)
    paths.append(_save_fig(plots.plot_roc_curves(roc), root, "figures/roc_curves.png"))
    paths.append(_save_fig(plots.plot_calibration(calibration), root, "figures/calibration.png"))
    return paths


RUNNERS = {
    "quality": run_quality,
    "stats": run_stats,
    "effects": run_effects,
    "distribution": run_distribution,
    "models": run_models,
    "checks": run_checks,
    "figures": run_figures,
}


def run_part(part: str, env: str, root: str = "reports/real") -> list[str]:
    """Load the analysis table and run one analysis part, returning the paths written."""
    table = load_table(env)
    return RUNNERS[part](table, root, env)


def main(argv: list[str] | None = None) -> int:
    """Run one part or all parts in order, printing only the paths written."""
    from tremor.db import resolve_env

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", choices=["demo", "prod"], default=None)
    parser.add_argument("--part", required=True, choices=PARTS + ["all"])
    parser.add_argument("--root", default="reports/real")
    args = parser.parse_args(argv)

    env = resolve_env(args.env)
    parts = PARTS if args.part == "all" else [args.part]
    for part in parts:
        for path in run_part(part, env, args.root):
            print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
