"""The analysis table: one row per patient, the single shape every analysis step works on.

Statistics (stats.py), modeling (modeling.py) and figures (plots.py) all take this table as input.
On real data it is built from the cohort, the tabular features, the report flags and the waveform
summary. Before credentialed access, synthetic.make_analysis_table() produces a fake one with the
exact same columns, so every step can be built and tested now.

Column groups (names are fixed; other modules import these lists instead of retyping names):
    ID_COLS            subject_id, study_id, match_group, label (1 = Parkinson's case, 0 = matched control)
    DEMOGRAPHIC_COLS   age (years), sex_male (1 = male, 0 = female)
    ECG_FEATURE_COLS   machine-measurement features in ms, bpm or degrees (see tabular.py)
    FLAG_COLS          automated report flags (True/False), used for exclusions and comparisons, not as model inputs
    TREMOR_COLS        waveform tremor-band summaries across the independent leads (see waveform_summary.py)
    QUALITY_COLS       tremor_n_leads: how many leads were usable for the tremor summaries
"""
from __future__ import annotations

import pandas as pd

ID_COLS = ["subject_id", "study_id", "match_group", "label"]
DEMOGRAPHIC_COLS = ["age", "sex_male"]
ECG_FEATURE_COLS = [
    "heart_rate_bpm", "pr_ms", "p_duration_ms", "qrs_ms", "qt_ms", "qtc_bazett_ms",
    "p_axis", "qrs_axis", "t_axis",
]
FLAG_COLS = [
    "flag_pacemaker", "flag_atrial_fibrillation", "flag_bundle_branch_block",
    "flag_prolonged_qt", "flag_ventricular_hypertrophy",
]
TREMOR_COLS = [
    "tremor_band_power_median", "tremor_rel_power_median", "tremor_rel_power_max", "tremor_peak_freq_median",
]
QUALITY_COLS = ["tremor_n_leads"]

# ECG leads. LEAD_ORDER is the standard display order for figures. INDEPENDENT_LEADS are the eight leads
# that carry independent information (III, aVR, aVL and aVF are calculated from I and II), so tremor
# summaries use only these.
LEAD_ORDER = ["I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"]
INDEPENDENT_LEADS = ["I", "II", "V1", "V2", "V3", "V4", "V5", "V6"]

ALL_COLUMNS = ID_COLS + DEMOGRAPHIC_COLS + ECG_FEATURE_COLS + FLAG_COLS + TREMOR_COLS + QUALITY_COLS

# Model inputs. "standard" = what a routine ECG report already gives; the comparison adds the tremor features.
STANDARD_FEATURES = DEMOGRAPHIC_COLS + ECG_FEATURE_COLS
FEATURE_SETS = {
    "standard": STANDARD_FEATURES,
    "standard_plus_tremor": STANDARD_FEATURES + TREMOR_COLS,
}


def feature_columns(feature_set: str) -> list[str]:
    """Column names for a feature set: 'standard' or 'standard_plus_tremor'."""
    if feature_set not in FEATURE_SETS:
        raise ValueError(f"unknown feature set {feature_set!r}; use one of {list(FEATURE_SETS)}")
    return list(FEATURE_SETS[feature_set])


def validate_analysis_table(df: pd.DataFrame) -> None:
    """Raise ValueError if the table is missing columns, has bad labels, or repeats a patient."""
    missing = [c for c in ALL_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"analysis table is missing columns: {missing}")
    labels = set(pd.unique(df["label"].dropna()))
    if not labels <= {0, 1}:
        raise ValueError(f"label must be 0 or 1, found {sorted(labels)}")
    if df["subject_id"].duplicated().any():
        raise ValueError("each patient (subject_id) must appear only once: one ECG per patient")
