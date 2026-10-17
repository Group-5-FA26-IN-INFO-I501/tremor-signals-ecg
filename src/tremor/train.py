"""Training and cross-validation for tremor classification models."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.pipeline import Pipeline
from sklearn.model_selection import StratifiedGroupKFold


def make_models(seed: int = 0) -> dict[str, Pipeline]:
    """Create classification models with specified random seed.

    Returns:
        A dictionary of two sklearn Pipelines:
        - "logreg": Logistic regression with L2 penalty, imputation, and scaling
        - "hgb": HistGradientBoostingClassifier (handles NaN natively)
    """
    logreg = Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
        ("clf", LogisticRegression(penalty="l2", C=1.0, max_iter=1000, random_state=seed))
    ])
    
    hgb = Pipeline([
        ("clf", HistGradientBoostingClassifier(random_state=seed))
    ])
    
    return {"logreg": logreg, "hgb": hgb}


def grouped_folds(y: pd.Series, groups: pd.Series, n_splits: int = 5, seed: int = 0) -> list[tuple[np.ndarray, np.ndarray]]:
    """Generate grouped cross-validation folds.

    Uses StratifiedGroupKFold to ensure:
    - Each group (match_group) appears in only one fold at a time
    - The same group never appears in both train and test of any fold
    - Folds are stratified by class labels

    Args:
        y: Label series (0/1)
        groups: Group ID series (e.g., match_group)
        n_splits: Number of cross-validation folds
        seed: Random seed for reproducibility

    Returns:
        List of (train_idx, test_idx) tuples with positional indices

    Raises:
        ValueError: If y and groups have different lengths or if any group appears in both train and test of a fold
    """
    if len(y) != len(groups):
        raise ValueError("Lengths of y and groups must match")
    
    # Create the cross-validator
    cv = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    
    # Generate folds
    group_ids = np.asarray(groups)
    folds = list(cv.split(y, y, group_ids))
    
    # Validate that no group appears in both train and test of any fold
    for train_idx, test_idx in folds:
        train_groups = set(group_ids[train_idx])
        test_groups = set(group_ids[test_idx])
        
        if train_groups & test_groups:
            raise ValueError("A group appears in both train and test of a fold")
    
    return folds


def out_of_fold_proba(model: Pipeline, X: pd.DataFrame, y: pd.Series, folds: list[tuple[np.ndarray, np.ndarray]]) -> np.ndarray:
    """Compute out-of-fold probabilities for a model.

    For each fold:
        - Clone the model
        - Fit on training data
        - Predict probabilities for test data
        - Store results at correct positions

    Args:
        model: sklearn Pipeline to train and predict with
        X: Feature matrix (may contain NaN)
        y: Label series (0/1)
        folds: List of (train_idx, test_idx) tuples

    Returns:
        1-D float array of length len(y) with predicted probabilities for class 1

    Raises:
        ValueError: If folds do not cover all rows exactly once
    """
    # Initialize result array
    proba = np.full(len(y), np.nan)
    
    # Count how many times each row appears in a test set
    covered = np.zeros(len(y), dtype=int)
    
    # Process each fold
    for train_idx, test_idx in folds:
        # Clone the model (to avoid fitting on test data)
        model_clone = clone(model)
        
        # Fit the cloned model
        model_clone.fit(X.iloc[train_idx], y.iloc[train_idx])
        
        # Predict probabilities for test set
        pred_proba = model_clone.predict_proba(X.iloc[test_idx])[:, 1]
        
        # Store predictions at correct positions
        proba[test_idx] = pred_proba
        
        # Mark indices as covered
        covered[test_idx] += 1
    
    # Check that all rows were covered exactly once
    if not np.all(covered == 1):
        raise ValueError("Folds must cover every row exactly once")
    
    return proba
