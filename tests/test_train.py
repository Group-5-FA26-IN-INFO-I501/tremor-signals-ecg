import numpy as np
import pandas as pd
import pytest

from tremor.train import grouped_folds, make_models, out_of_fold_proba


def _data():
    rows = np.arange(60)
    groups = pd.Series(rows // 3, name="match_group")
    y = pd.Series((rows % 3 == 0).astype(int), name="label")
    rng = np.random.default_rng(0)
    x1 = y * 2.0 + rng.normal(scale=0.3, size=60)
    x2 = pd.Series(np.random.default_rng(1).normal(size=60))
    return pd.DataFrame({"x1": x1, "x2": x2}), y, groups


def test_make_models_keys():
    assert set(make_models()) == {"logreg", "hgb"}


def test_grouped_folds_keep_groups_together_and_cover_all_rows():
    X, y, groups = _data()
    folds = grouped_folds(y, groups, n_splits=5, seed=0)
    assert len(folds) == 5
    for train, test in folds:
        assert not set(groups.iloc[train]) & set(groups.iloc[test])
    assert sorted(np.concatenate([t for _, t in folds])) == list(range(60))
    again = grouped_folds(y, groups, n_splits=5, seed=0)
    assert all(np.array_equal(a[1], b[1]) for a, b in zip(folds, again))


def test_grouped_folds_length_mismatch():
    _, y, groups = _data()
    with pytest.raises(ValueError):
        grouped_folds(y, groups.iloc[:50])


def test_out_of_fold_proba_separates_classes():
    X, y, groups = _data()
    folds = grouped_folds(y, groups, seed=0)
    p = out_of_fold_proba(make_models()["logreg"], X, y, folds)
    assert p.shape == (60,) and ((p >= 0) & (p <= 1)).all()
    assert p[y.to_numpy() == 1].mean() > p[y.to_numpy() == 0].mean()


@pytest.mark.parametrize("name", ["logreg", "hgb"])
def test_out_of_fold_proba_handles_nan(name):
    X, y, groups = _data()
    X.loc[[3, 17, 40], "x2"] = np.nan
    p = out_of_fold_proba(make_models()[name], X, y, grouped_folds(y, groups, seed=0))
    assert not np.isnan(p).any()


def test_out_of_fold_proba_requires_full_coverage():
    X, y, groups = _data()
    folds = grouped_folds(y, groups, seed=0)[:4]
    with pytest.raises(ValueError):
        out_of_fold_proba(make_models()["logreg"], X, y, folds)
