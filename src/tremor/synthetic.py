"""FAKE data with the exact shape of the real analysis table, for building and testing code
before credentialed access. Nothing here is real or meaningful. Never report numbers from it.

    from tremor.synthetic import make_analysis_table, make_lead_table
    table = make_analysis_table()            # 60 cases, 180 matched controls, seeded
    leads = make_lead_table(table)           # per-lead tremor values for the same studies

IDs are 9-digit numbers starting with 9 (subject_id) or 8 (study_id), which real MIMIC IDs never use,
so a synthetic row can never be mistaken for a real patient.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from tremor.analysis_table import (
    ALL_COLUMNS,
    INDEPENDENT_LEADS,
    LEAD_ORDER,
    TREMOR_COLS,
)

MIN_TREMOR_LEADS = 6  # same rule as waveform_summary: fewer usable leads -> tremor features are NaN


def make_analysis_table(
    n_cases: int = 60,
    controls_per_case: int = 3,
    seed: int = 0,
    tremor_effect: float = 0.8,
    missing_rate: float = 0.05,
) -> pd.DataFrame:
    """A fake matched case-control analysis table with every column in ALL_COLUMNS.

    tremor_effect: how much higher the tremor features are in cases (0 = no difference).
    missing_rate: share of ECG feature values set to NaN at random, to exercise missing-data handling.
    """
    rng = np.random.default_rng(seed)
    rows = []
    sid = 0
    for g in range(n_cases):
        sex = int(rng.random() < 0.6)
        case_age = float(np.clip(rng.normal(75, 8), 50, 95))
        for k in range(controls_per_case + 1):
            label = 1 if k == 0 else 0
            age = case_age if label else float(np.clip(case_age + rng.uniform(-5, 5), 45, 99))
            rows.append({
                "subject_id": 900_000_000 + sid,
                "study_id": 800_000_000 + sid,
                "match_group": g,
                "label": label,
                "age": round(age, 1),
                "sex_male": sex,
            })
            sid += 1
    df = pd.DataFrame(rows)
    n = len(df)
    case = df["label"].to_numpy() == 1

    hr = np.clip(rng.normal(78, 14, n), 40, 160)
    rr_s = 60.0 / hr
    qt = np.clip(rng.normal(400, 35, n), 300, 520)
    df["heart_rate_bpm"] = hr.round(1)
    df["pr_ms"] = np.clip(rng.normal(165, 25, n), 90, 300).round(0)
    df["p_duration_ms"] = np.clip(rng.normal(105, 15, n), 50, 180).round(0)
    df["qrs_ms"] = np.clip(rng.normal(95, 15, n), 60, 200).round(0)
    df["qt_ms"] = qt.round(0)
    df["qtc_bazett_ms"] = (qt / np.sqrt(rr_s)).round(0)
    df["p_axis"] = np.clip(rng.normal(50, 20, n), -90, 180).round(0)
    df["qrs_axis"] = np.clip(rng.normal(20, 40, n), -90, 180).round(0)
    df["t_axis"] = np.clip(rng.normal(40, 25, n), -90, 180).round(0)

    df["flag_pacemaker"] = rng.random(n) < 0.03
    df["flag_atrial_fibrillation"] = rng.random(n) < 0.10
    df["flag_bundle_branch_block"] = rng.random(n) < 0.08
    df["flag_prolonged_qt"] = rng.random(n) < np.where(case, 0.12, 0.07)
    df["flag_ventricular_hypertrophy"] = rng.random(n) < 0.06

    shift = np.where(case, 0.5 * tremor_effect, 0.0)
    rel_med = np.exp(rng.normal(-3.0 + shift, 0.5))
    df["tremor_rel_power_median"] = np.clip(rel_med, 1e-4, 0.9)
    df["tremor_rel_power_max"] = np.clip(rel_med * np.exp(np.abs(rng.normal(0.4, 0.2, n))), 1e-4, 0.99)
    df["tremor_band_power_median"] = np.exp(rng.normal(-6.0 + shift, 0.6))
    rest_tremor = case & (rng.random(n) < 0.6)
    df["tremor_peak_freq_median"] = np.where(
        rest_tremor, np.clip(rng.normal(5.0, 0.8, n), 3, 12), rng.uniform(3, 12, n)
    ).round(2)
    n_leads = np.where(rng.random(n) < 0.9, 8, rng.integers(3, 8, n))
    df["tremor_n_leads"] = n_leads
    df.loc[n_leads < MIN_TREMOR_LEADS, TREMOR_COLS] = np.nan

    for col in ["heart_rate_bpm", "pr_ms", "p_duration_ms", "qrs_ms", "qt_ms", "qtc_bazett_ms",
                "p_axis", "qrs_axis", "t_axis"]:
        df.loc[rng.random(n) < missing_rate, col] = np.nan
    return df[ALL_COLUMNS]


def make_lead_table(table: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """Fake per-lead tremor values for the studies in an analysis table (12 rows per study).

    Columns: study_id, label, lead, band_power, rel_band_power, peak_freq_hz.
    This mimics the tremor_features table that run_demo.py writes, plus the label for plotting.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for r in table.itertuples(index=False):
        base_rel = r.tremor_rel_power_median if pd.notna(r.tremor_rel_power_median) else 0.05
        base_bp = r.tremor_band_power_median if pd.notna(r.tremor_band_power_median) else 0.0025
        base_pk = r.tremor_peak_freq_median if pd.notna(r.tremor_peak_freq_median) else 7.5
        for lead in LEAD_ORDER:
            scale = 1.0 if lead in INDEPENDENT_LEADS else 0.8
            rows.append({
                "study_id": r.study_id,
                "label": r.label,
                "lead": lead,
                "band_power": float(base_bp * scale * np.exp(rng.normal(0, 0.2))),
                "rel_band_power": float(np.clip(base_rel * scale * np.exp(rng.normal(0, 0.2)), 1e-4, 0.99)),
                "peak_freq_hz": float(np.clip(base_pk + rng.normal(0, 0.5), 3, 12)),
            })
    return pd.DataFrame(rows)
