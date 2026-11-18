# Modeling Plan

## Question
Can routine ECG data distinguish Parkinson's disease from matched controls, and do waveform-derived tremor features
add value beyond the standard ECG measurements?

## Input
The analysis table (`docs/ANALYSIS_TABLE.md`): one row per patient, one ECG per patient.

## Feature sets
- **standard:** age, sex, and the nine machine-measurement features (heart rate, PR, P duration, QRS, QT, QTc,
  P/QRS/T axes).
- **standard_plus_tremor:** standard plus the four tremor summaries across the eight independent leads.

Automated report flags are not model inputs. Pacemaker ECGs are excluded from the cohort using `flag_pacemaker`.

## Models
1. Logistic regression (median imputation, standardized features, L2), the interpretable baseline.
2. Gradient boosting (scikit-learn `HistGradientBoostingClassifier`, handles missing values natively).

Imputers and scalers sit inside the model pipeline so they are fitted on training data only.

## Evaluation
- Split by **match group**, so no patient is in both training and test data and each case stays with its controls.
- One held-out test set (25 percent of match groups, `GroupShuffleSplit`), used once for final evaluation.
- Within the training set, 5-fold `StratifiedGroupKFold` cross-validated AUROC for model checking.
- Test-set metrics: AUROC, accuracy, sensitivity, specificity, precision at a 0.5 threshold, ROC curve, and a
  calibration curve.
- Both feature sets and both models use the identical split, so the comparison is fair.
- Implemented in `src/tremor/modeling.py` (`docs/briefs/004-modeling.md`).

## Planned after the real cohort is counted
- Bootstrap 95 percent confidence intervals for test AUROC, and a paired comparison of the two feature sets
  (paired bootstrap or DeLong).
- Feature importance: logistic regression coefficients and permutation importance.
- Performance within age strata, to check that age is not doing all the work.
- If the cohort is small, reduce scope (logistic regression only, fewer features) rather than overfit.

## Pitfalls to avoid
- Leakage: more than one ECG per patient, splitting a match group, fitting preprocessing on all data.
- Age and sex as hidden shortcuts (they are matched, but check anyway).
- Class balance is about 1 case to 3 controls; stratified splits keep that ratio, and precision should be read with it.
- Never report numbers from the demo or synthetic data as findings.

## Hypothesis
Tremor-band residual power is higher in Parkinson's ECGs than in matched controls, and adding it improves AUROC
over standard features alone. A null result is acceptable and should be reported honestly.
