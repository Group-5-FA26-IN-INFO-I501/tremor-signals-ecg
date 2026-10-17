import numpy as np
import pytest

from tremor.evaluate import (_resampled_indices, auroc, auroc_by_stratum, bootstrap_auroc_ci, paired_auroc_diff,
                             sens_spec)


def _grouped(seed=0, n_groups=40):
    rng = np.random.default_rng(seed)
    groups = np.repeat(np.arange(n_groups), 3)
    y = np.tile([1, 0, 0], n_groups)
    p = np.where(y == 1, rng.normal(0.7, 0.15, len(y)), rng.normal(0.4, 0.15, len(y)))
    return y, p, groups


def test_auroc_known_values():
    assert auroc([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]) == 1.0
    assert auroc([0, 0, 1, 1], [0.9, 0.8, 0.2, 0.1]) == 0.0
    assert auroc([0, 0, 1, 1], [0.5, 0.5, 0.5, 0.5]) == 0.5


def test_auroc_single_class_is_nan():
    assert np.isnan(auroc([0, 0, 0, 0], [0.1, 0.2, 0.8, 0.9]))


def test_sens_spec():
    assert sens_spec([1, 1, 0, 0], [0.9, 0.4, 0.6, 0.1], threshold=0.5) == (0.5, 0.5)
    sens, spec = sens_spec([0, 0], [0.9, 0.1])
    assert np.isnan(sens) and spec == 0.5


def test_bootstrap_ci_brackets_estimate_and_is_reproducible():
    y, p, groups = _grouped()
    lo, hi = bootstrap_auroc_ci(y, p, groups, n_boot=300, seed=3)
    assert 0 <= lo <= auroc(y, p) <= hi <= 1
    assert (lo, hi) == bootstrap_auroc_ci(y, p, groups, n_boot=300, seed=3)


def test_resample_keeps_whole_groups_and_repeats_them():
    groups = np.repeat(np.arange(10), 3)
    idx = _resampled_indices(groups, np.random.default_rng(0))
    assert len(idx) == 30  # 10 draws of 3 rows each
    counts = np.bincount(groups[idx], minlength=10)
    assert set(counts) <= {0, 3, 6, 9, 12, 15, 18, 21, 24, 27, 30}  # rows always come in whole groups
    assert counts.max() > 3  # at least one group was drawn more than once and kept its repeats


def test_paired_diff_identical_models():
    y, p, groups = _grouped()
    assert paired_auroc_diff(y, p, p, groups, n_boot=100) == (0.0, 0.0, 0.0)


def test_paired_diff_informative_vs_noise():
    y, p, groups = _grouped()
    noise = np.random.default_rng(1).normal(size=len(y))
    diff, lo, hi = paired_auroc_diff(y, p, noise, groups, n_boot=300)
    assert diff > 0 and lo > 0


def test_auroc_by_stratum():
    out = auroc_by_stratum([0, 1, 0, 1, 0, 1], [0.1, 0.9, 0.2, 0.8, 0.3, 0.7], [40, 45, 55, 60, 70, 75], [30, 50, 65, 80])
    assert out["n"].tolist() == [2, 2, 2]
    assert out["auroc"].tolist() == [1.0, 1.0, 1.0]
    assert out["stratum"].tolist() == ["[30, 50)", "[50, 65)", "[65, 80]"]


def test_auroc_by_stratum_single_class_and_right_edge():
    out = auroc_by_stratum([0, 0, 1, 0], [0.1, 0.2, 0.9, 0.3], [40, 45, 80, 80], [30, 50, 80])
    assert out["n"].tolist() == [2, 2]  # 80 belongs to the last bin
    assert np.isnan(out["auroc"][0])


def test_length_mismatch_raises():
    with pytest.raises(ValueError):
        auroc([0, 1], [0.1, 0.2, 0.3])
    with pytest.raises(ValueError):
        bootstrap_auroc_ci([0, 1], [0.1, 0.2], [1])
