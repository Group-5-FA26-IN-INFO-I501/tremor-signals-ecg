"""Evaluation metrics with confidence intervals that respect matched groups.

Inputs are 1-D arrays or Series: y (0/1 labels), p (predicted probability of class 1), groups (match_group ids).
The bootstrap resamples whole groups, so a case and its matched controls stay together.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

MIN_VALID_RESAMPLES = 10


def _arrays(*arrs) -> list[np.ndarray]:
    """Convert inputs to numpy arrays and require equal lengths."""
    out = [np.asarray(a) for a in arrs]
    if len({len(a) for a in out}) != 1:
        raise ValueError("inputs must have equal length")
    return out


def auroc(y, p) -> float:
    """Area under the ROC curve. NaN when y has only one class."""
    y, p = _arrays(y, p)
    if len(np.unique(y)) < 2:
        return float("nan")
    return float(roc_auc_score(y, p))


def _resampled_indices(groups: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Row positions of one group bootstrap sample (a group drawn twice contributes its rows twice)."""
    ids, inverse = np.unique(groups, return_inverse=True)
    members = [np.flatnonzero(inverse == i) for i in range(len(ids))]
    draw = rng.integers(0, len(ids), size=len(ids))
    return np.concatenate([members[i] for i in draw])


def _percentiles(values: list[float], alpha: float) -> tuple[float, float]:
    if len(values) < MIN_VALID_RESAMPLES:
        return float("nan"), float("nan")
    lo, hi = np.percentile(values, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return float(lo), float(hi)


def bootstrap_auroc_ci(y, p, groups, n_boot: int = 1000, alpha: float = 0.05, seed: int = 0) -> tuple[float, float]:
    """Percentile bootstrap interval for AUROC, resampling whole groups.

    Resamples with only one class are skipped. Returns (nan, nan) if fewer than 10 resamples are usable.
    """
    y, p, groups = _arrays(y, p, groups)
    rng = np.random.default_rng(seed)
    kept = []
    for _ in range(n_boot):
        idx = _resampled_indices(groups, rng)
        a = auroc(y[idx], p[idx])
        if not np.isnan(a):
            kept.append(a)
    return _percentiles(kept, alpha)


def paired_auroc_diff(y, p_a, p_b, groups, n_boot: int = 1000, alpha: float = 0.05,
                      seed: int = 0) -> tuple[float, float, float]:
    """AUROC(a) minus AUROC(b) with a paired group bootstrap (the same resampled rows score both models).

    Returns (diff on the full data, lower, upper). Bounds are NaN if fewer than 10 resamples are usable.
    """
    y, p_a, p_b, groups = _arrays(y, p_a, p_b, groups)
    rng = np.random.default_rng(seed)
    kept = []
    for _ in range(n_boot):
        idx = _resampled_indices(groups, rng)
        a, b = auroc(y[idx], p_a[idx]), auroc(y[idx], p_b[idx])
        if not (np.isnan(a) or np.isnan(b)):
            kept.append(a - b)
    lo, hi = _percentiles(kept, alpha)
    return auroc(y, p_a) - auroc(y, p_b), lo, hi


def sens_spec(y, p, threshold: float = 0.5) -> tuple[float, float]:
    """Sensitivity and specificity when predicting 1 for p >= threshold. NaN if a denominator is 0."""
    y, p = _arrays(y, p)
    pred = p >= threshold
    tp, fn = np.sum(pred & (y == 1)), np.sum(~pred & (y == 1))
    tn, fp = np.sum(~pred & (y == 0)), np.sum(pred & (y == 0))
    sens = tp / (tp + fn) if tp + fn else float("nan")
    spec = tn / (tn + fp) if tn + fp else float("nan")
    return float(sens), float(spec)


def auroc_by_stratum(y, p, values, edges: list[float]) -> pd.DataFrame:
    """AUROC within bins of a numeric variable such as age (check for age as a shortcut).

    Bins are [edges[i], edges[i+1]); the last bin also includes its right edge. Returns one row per bin with
    columns stratum, n, n_pos, auroc (NaN when a bin is empty or has one class).
    """
    y, p, values = _arrays(y, p, values)
    rows = []
    for i in range(len(edges) - 1):
        lo, hi = edges[i], edges[i + 1]
        last = i == len(edges) - 2
        in_bin = (values >= lo) & ((values <= hi) if last else (values < hi))
        label = f"[{lo:g}, {hi:g}]" if last else f"[{lo:g}, {hi:g})"
        rows.append({"stratum": label, "n": int(in_bin.sum()), "n_pos": int((y[in_bin] == 1).sum()),
                     "auroc": auroc(y[in_bin], p[in_bin])})
    return pd.DataFrame(rows, columns=["stratum", "n", "n_pos", "auroc"])
