# Modeling Plan (`tabular.py`, `train.py` and `evaluate.py` exist; results notebook not built)

## Question
Can routine ECG data distinguish Parkinson's disease from matched controls, and do waveform-derived tremor
features add value beyond tabular machine measurements?

## Feature sets
- **A. Tabular:** rr_interval, qrs onset/end and duration, machine report flags, age, sex.
- **B. Tabular + waveform:** A plus per-lead `band_power`, `rel_band_power`, `peak_freq_hz` (12 leads x 3), and
  summaries across leads (median, max).

## Models
1. Logistic regression (L2, standardized features), the interpretable baseline.
2. Gradient boosting (scikit-learn `HistGradientBoostingClassifier`).

## Evaluation
- Split by **patient**. Keep match groups together (GroupKFold or GroupShuffleSplit on `match_group`).
- Primary: AUROC with bootstrap 95% CI on held-out data. Secondary: sensitivity, specificity at a stated
  threshold, calibration, precision-recall.
- Compare A vs B on identical splits (paired bootstrap or DeLong).
- Report feature importance (coefficients, permutation importance) and per-lead results.

## Pitfalls to avoid
- Leakage: multiple ECGs per patient, matching on features used later, fitting scalers on all data.
- Age and sex as hidden shortcuts; check performance within age strata.
- Class imbalance (about 1:3); use stratified splits, report PR curves.
- Tiny sample sizes in the demo: never report demo metrics as findings.

## Hypothesis
Tremor-band residual power is higher in Parkinson's ECGs than in matched controls, and adding it improves AUROC
over tabular features alone. Null results are acceptable and should be reported honestly.

## Suggested files
`src/tremor/tabular.py`, `train.py`, `evaluate.py`, `tests/test_evaluate.py`, notebook `notebooks/results.ipynb`
(no outputs committed if they contain real data).
