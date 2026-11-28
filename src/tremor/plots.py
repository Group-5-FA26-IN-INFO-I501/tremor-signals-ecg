"""Figures for the report and slides, one function per figure.

Every function takes a pandas DataFrame and returns a matplotlib ``Figure``. Figures are built
through the object-oriented API (``Figure`` plus ``add_subplot``), never ``matplotlib.pyplot``,
so they work on a headless server and still display in a notebook when the figure is the last
line of a cell.

Figures drawn from ``tremor.synthetic`` data are placeholders, not results. Case and control
marks differ by fill as well as outline. On the model curves, feature set is carried by line
style and model by a distinct, colorblind-safe color, so the two models are easy to tell apart.

Run ``python -m tremor.plots --synthetic`` to write every figure that can be drawn before the
modeling module is merged.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from tremor.analysis_table import LEAD_ORDER

CASE_LABEL = "Parkinson's"
CONTROL_LABEL = "Control"
FEATURE_SET_STYLE = {"standard": "--", "standard_plus_tremor": "-"}  # line style per feature set
# Distinct, colorblind-safe colors per model (Okabe-Ito blue and vermillion); feature set is
# still carried by line style above, so the two encodings do not collide.
MODEL_COLOR = {"logistic_regression": "#0072B2", "gradient_boosting": "#D55E00"}

# A figure file name must be a single safe path component.
_SAFE_NAME = re.compile(r"[A-Za-z0-9_-]+")


def plot_cohort_flow(steps: list[tuple[str, int]]) -> Figure:
    """Draw a CONSORT-style flow diagram from (label, count) pairs, first step to final cohort.

    Raises ValueError if there are fewer than two steps, or if a count grows from one step to
    the next. When a count falls, the number removed is printed beside the arrow.

    Args:
        steps: Step labels and their counts, in order.

    Returns:
        The figure, with one axes and its axis lines hidden.
    """
    if len(steps) < 2:
        raise ValueError("a cohort flow needs at least two steps")
    for (previous_label, previous_count), (label, count) in zip(steps, steps[1:]):
        if count > previous_count:
            raise ValueError(
                f"step {label!r} has {count:,}, more than {previous_label!r} with {previous_count:,}"
            )

    fig = Figure(figsize=(7.0, 1.6 * len(steps)))
    ax = fig.add_subplot(111)
    ax.axis("off")
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)

    # Centers run from top to bottom, one row per step.
    centers = [1.0 - (i + 0.5) / len(steps) for i in range(len(steps))]
    box_x = 0.35
    arrow_gap = 0.35 / len(steps)  # space left for the box between two centers

    for (label, count), y in zip(steps, centers):
        ax.annotate(
            f"{label}\nn = {count:,}",
            xy=(box_x, y),
            ha="center",
            va="center",
            fontsize=10,
            bbox=dict(boxstyle="round", facecolor="white", edgecolor="black"),
        )

    for i in range(len(steps) - 1):
        y_above = centers[i]
        y_below = centers[i + 1]
        ax.annotate(
            "",
            xy=(box_x, y_below + arrow_gap),
            xytext=(box_x, y_above - arrow_gap),
            arrowprops=dict(arrowstyle="-|>", color="black"),
        )
        difference = steps[i][1] - steps[i + 1][1]
        if difference > 0:
            ax.text(
                0.43,
                (y_above + y_below) / 2.0,
                f"Excluded: {difference:,}",
                ha="left",
                va="center",
                fontsize=9,
            )
    return fig


def plot_feature_boxplots(table: pd.DataFrame, features: list[str]) -> Figure:
    """Draw one boxplot panel per feature, controls first and cases second.

    The control box is white and the case box is light gray with hatching, so the two groups
    stay distinguishable in black and white.

    Args:
        table: Analysis table with a ``label`` column (1 = case, 0 = control).
        features: Column names to plot, in order. Must not be empty.

    Returns:
        The figure, with exactly one axes per feature.
    """
    if not features:
        raise ValueError("choose at least one feature to plot")

    fig = Figure(figsize=(4.0 * len(features), 4.0))
    for i, feature in enumerate(features):
        ax = fig.add_subplot(1, len(features), i + 1)
        control_values = table.loc[table["label"] == 0, feature].dropna().to_numpy()
        case_values = table.loc[table["label"] == 1, feature].dropna().to_numpy()
        bp = ax.boxplot([control_values, case_values], patch_artist=True)
        ax.set_xticks([1, 2], [CONTROL_LABEL, CASE_LABEL])
        for box in bp["boxes"]:
            box.set_edgecolor("black")
        bp["boxes"][0].set_facecolor("white")
        bp["boxes"][1].set_facecolor("0.8")
        bp["boxes"][1].set_hatch("//")
        ax.set_title(feature)
    return fig


def plot_lead_heatmap(lead_table: pd.DataFrame, value: str = "rel_band_power") -> Figure:
    """Draw the median of ``value`` per group and lead as a two-row heatmap.

    Row 0 is controls, row 1 is cases, and columns follow ``LEAD_ORDER``. A missing
    (label, lead) combination is left blank. Each non-missing value is written in its cell.

    Args:
        lead_table: Table with ``study_id``, ``label``, ``lead`` and the value columns.
        value: Column to summarize, for example ``rel_band_power``.

    Returns:
        The figure, with a labeled colorbar.
    """
    grouped = lead_table.groupby(["label", "lead"])[value].median()
    grid_frame = grouped.unstack("lead").reindex(index=[0, 1], columns=LEAD_ORDER)
    grid = grid_frame.to_numpy(dtype=float)

    fig = Figure(figsize=(10.0, 3.2))
    ax = fig.add_subplot(111)
    image = ax.imshow(grid, cmap="viridis", aspect="auto")
    ax.set_xticks(range(len(LEAD_ORDER)), LEAD_ORDER)
    ax.set_yticks([0, 1], [CONTROL_LABEL, CASE_LABEL])

    for row in range(grid.shape[0]):
        for col in range(grid.shape[1]):
            cell = grid[row, col]
            if np.isfinite(cell):
                # Dark viridis cells get white text, light cells get black text.
                red, green, blue, _ = image.cmap(image.norm(cell))
                luminance = 0.299 * red + 0.587 * green + 0.114 * blue
                ax.text(
                    col,
                    row,
                    f"{cell:.3g}",
                    ha="center",
                    va="center",
                    fontsize=8,
                    color="black" if luminance > 0.5 else "white",
                )

    colorbar = fig.colorbar(image, ax=ax)
    colorbar.set_label(value)
    return fig


def _plot_group_lines(
    ax,
    table: pd.DataFrame,
    x: str,
    y: str,
    label_for,
    marker: str | None = None,
) -> None:
    """Add one line per (feature_set, model) pair, styled by the module constants."""
    pairs = table[["feature_set", "model"]].drop_duplicates()
    for feature_set, model in pairs.itertuples(index=False, name=None):
        subset = table[(table["feature_set"] == feature_set) & (table["model"] == model)]
        subset = subset.sort_values(x)
        ax.plot(
            subset[x],
            subset[y],
            linestyle=FEATURE_SET_STYLE[feature_set],
            color=MODEL_COLOR[model],
            marker=marker,
            label=label_for(subset, feature_set, model),
        )


def plot_roc_curves(roc: pd.DataFrame) -> Figure:
    """Draw one ROC curve per feature set and model, plus a chance diagonal.

    Args:
        roc: Table with ``feature_set``, ``model``, ``fpr``, ``tpr`` and ``auc`` columns,
            as returned by ``modeling.run_comparison``.

    Returns:
        The figure, with one line per pair and one dotted diagonal.
    """
    fig = Figure(figsize=(6.0, 5.0))
    ax = fig.add_subplot(111)
    _plot_group_lines(
        ax,
        roc,
        x="fpr",
        y="tpr",
        label_for=lambda subset, feature_set, model: (
            f"{model}, {feature_set} (AUC {subset['auc'].iloc[0]:.2f})"
        ),
    )
    ax.plot([0.0, 1.0], [0.0, 1.0], linestyle=":", color="0.5", label="Chance")
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.set_xlabel("False positive rate (1 - specificity)")
    ax.set_ylabel("True positive rate (sensitivity)")
    ax.legend()
    return fig


def plot_calibration(calibration: pd.DataFrame) -> Figure:
    """Draw one calibration curve with circle markers per feature set and model.

    Args:
        calibration: Table with ``feature_set``, ``model``, ``prob_pred`` and ``prob_true``
            columns.

    Returns:
        The figure, with one line per pair and one dotted diagonal.
    """
    fig = Figure(figsize=(6.0, 5.0))
    ax = fig.add_subplot(111)
    _plot_group_lines(
        ax,
        calibration,
        x="prob_pred",
        y="prob_true",
        label_for=lambda subset, feature_set, model: f"{model}, {feature_set}",
        marker="o",
    )
    ax.plot([0.0, 1.0], [0.0, 1.0], linestyle=":", color="0.5", label="Perfect calibration")
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.set_xlabel("Predicted probability")
    ax.set_ylabel("Observed share of cases")
    ax.legend()
    return fig


def save_figure(fig: Figure, name: str, out_dir: str = "reports/figures") -> Path:
    """Save ``fig`` as ``<out_dir>/<name>.png`` and return the path.

    Args:
        fig: Figure to write.
        name: File stem. Only letters, digits, ``_`` and ``-`` are allowed, which keeps the
            name from escaping ``out_dir``.
        out_dir: Directory for the PNG, created if needed.

    Raises:
        ValueError: If ``name`` is empty or contains any other character.
    """
    if not _SAFE_NAME.fullmatch(name):
        raise ValueError(f"invalid figure name {name!r}; use only letters, digits, _ and -")
    directory = Path(out_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.png"
    fig.savefig(path, dpi=200, bbox_inches="tight")
    return path


def main(argv: list[str] | None = None) -> int:
    """Draw every figure that can be built from synthetic data.

    Returns 0 when the figures were written and 2 when the credentialed data is not available.
    The ROC and calibration figures are skipped with a message until ``tremor.modeling``
    exists.
    """
    parser = argparse.ArgumentParser(
        prog="tremor.plots",
        description="Draw the report figures from the synthetic analysis table.",
    )
    parser.add_argument(
        "--synthetic",
        action="store_true",
        help="draw figures from the synthetic analysis table",
    )
    parser.add_argument(
        "--out",
        default="reports/figures",
        help="directory for the PNG files (default: reports/figures)",
    )
    args = parser.parse_args(argv)

    if not args.synthetic:
        print("Only --synthetic is available until the credentialed data is loaded.")
        return 2

    from tremor.synthetic import make_analysis_table, make_lead_table

    table = make_analysis_table()
    leads = make_lead_table(table)

    flow_steps = [
        ("All ECGs (synthetic)", 2000),
        ("ED or hospital ECGs", 1400),
        ("One ECG per patient", 900),
        ("Matched cohort", len(table)),
    ]
    boxplot_features = [
        "tremor_rel_power_median",
        "tremor_band_power_median",
        "qtc_bazett_ms",
        "heart_rate_bpm",
    ]

    print(save_figure(plot_cohort_flow(flow_steps), "cohort_flow", out_dir=args.out))
    print(save_figure(plot_feature_boxplots(table, boxplot_features), "feature_boxplots", out_dir=args.out))
    print(save_figure(plot_lead_heatmap(leads), "lead_heatmap", out_dir=args.out))

    try:
        from tremor.modeling import run_comparison
    except ImportError:
        print("ROC and calibration figures skipped: the modeling module is not available yet.")
    else:
        _, roc, calibration = run_comparison(table)
        print(save_figure(plot_roc_curves(roc), "roc_curves", out_dir=args.out))
        print(save_figure(plot_calibration(calibration), "calibration", out_dir=args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
