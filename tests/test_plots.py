"""Acceptance tests for src/tremor/plots.py (brief: docs/briefs/005-plots.md).

These tests are the definition of done. Do not edit them to make them pass; change the code.
They are skipped until src/tremor/plots.py exists.
"""
import pandas as pd
import pytest

pytest.importorskip("matplotlib")
plots = pytest.importorskip("tremor.plots")
from matplotlib.figure import Figure  # noqa: E402

from tremor.analysis_table import LEAD_ORDER  # noqa: E402
from tremor.synthetic import make_analysis_table, make_lead_table  # noqa: E402


def all_text(fig):
    return [t.get_text() for ax in fig.axes for t in ax.texts]


def roc_table():
    rows = []
    for fs in ["standard", "standard_plus_tremor"]:
        for m in ["logistic_regression", "gradient_boosting"]:
            for f, t in [(0.0, 0.0), (0.3, 0.6), (1.0, 1.0)]:
                rows.append({"feature_set": fs, "model": m, "fpr": f, "tpr": t, "auc": 0.72})
    return pd.DataFrame(rows)


def calibration_table():
    rows = []
    for fs in ["standard", "standard_plus_tremor"]:
        for m in ["logistic_regression", "gradient_boosting"]:
            for p, o in [(0.1, 0.15), (0.5, 0.45), (0.8, 0.7)]:
                rows.append({"feature_set": fs, "model": m, "prob_pred": p, "prob_true": o})
    return pd.DataFrame(rows)


def test_labels():
    assert plots.CASE_LABEL == "Parkinson's" and plots.CONTROL_LABEL == "Control"


def test_cohort_flow_boxes_and_exclusions():
    fig = plots.plot_cohort_flow([("All ECGs", 2000), ("ED or hospital ECGs", 1400), ("Matched cohort", 1400)])
    assert isinstance(fig, Figure)
    text = all_text(fig)
    assert "All ECGs\nn = 2,000" in text
    assert "Excluded: 600" in text
    assert not any(t.startswith("Excluded: 0") for t in text)  # no exclusion note when nothing was removed


def test_cohort_flow_rejects_bad_input():
    with pytest.raises(ValueError):
        plots.plot_cohort_flow([("Only one step", 10)])
    with pytest.raises(ValueError):
        plots.plot_cohort_flow([("A", 10), ("B", 20)])  # counts cannot go up


def test_feature_boxplots_one_panel_per_feature():
    t = make_analysis_table(n_cases=20)
    fig = plots.plot_feature_boxplots(t, ["tremor_rel_power_median", "qtc_bazett_ms", "heart_rate_bpm"])
    assert len(fig.axes) == 3
    assert [ax.get_title() for ax in fig.axes] == ["tremor_rel_power_median", "qtc_bazett_ms", "heart_rate_bpm"]
    for ax in fig.axes:
        assert [lab.get_text() for lab in ax.get_xticklabels()] == ["Control", "Parkinson's"]


def test_lead_heatmap_is_two_rows_by_twelve_leads():
    t = make_analysis_table(n_cases=10)
    fig = plots.plot_lead_heatmap(make_lead_table(t))
    ax = fig.axes[0]
    assert ax.images[0].get_array().shape == (2, 12)
    assert [lab.get_text() for lab in ax.get_xticklabels()] == LEAD_ORDER
    assert [lab.get_text() for lab in ax.get_yticklabels()] == ["Control", "Parkinson's"]


def test_roc_curves_one_line_per_model_and_feature_set_plus_chance():
    fig = plots.plot_roc_curves(roc_table())
    ax = fig.axes[0]
    assert len(ax.lines) == 5
    assert ax.get_xlim() == (0.0, 1.0) and ax.get_ylim() == (0.0, 1.0)
    labels = [t.get_text() for t in ax.get_legend().get_texts()]
    assert any("AUC 0.72" in lab for lab in labels)
    # The two models are drawn in distinct colors (feature set stays encoded by line style).
    line_colors = {ln.get_color() for ln in ax.lines}
    assert plots.MODEL_COLOR["logistic_regression"] != plots.MODEL_COLOR["gradient_boosting"]
    assert plots.MODEL_COLOR["logistic_regression"] in line_colors
    assert plots.MODEL_COLOR["gradient_boosting"] in line_colors


def test_calibration_one_line_per_model_and_feature_set_plus_diagonal():
    fig = plots.plot_calibration(calibration_table())
    assert len(fig.axes[0].lines) == 5


def test_save_figure_writes_png(tmp_path):
    fig = plots.plot_cohort_flow([("A", 10), ("B", 5)])
    path = plots.save_figure(fig, "flow_test", out_dir=str(tmp_path))
    assert path.exists() and path.suffix == ".png"
    assert path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    with pytest.raises(ValueError):
        plots.save_figure(fig, "../escape", out_dir=str(tmp_path))


def test_main_writes_figures(tmp_path):
    assert plots.main(["--synthetic", "--out", str(tmp_path)]) == 0
    names = {p.stem for p in tmp_path.glob("*.png")}
    assert {"cohort_flow", "feature_boxplots", "lead_heatmap"} <= names


def test_main_without_synthetic_refuses():
    assert plots.main([]) == 2
