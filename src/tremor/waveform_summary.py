"""Summarize per-lead tremor features into one row per ECG study."""

from __future__ import annotations

import numpy as np
import pandas as pd

from tremor.analysis_table import INDEPENDENT_LEADS, QUALITY_COLS, TREMOR_COLS


MIN_LEADS = 6
VALUE_COLS = ["band_power", "rel_band_power", "peak_freq_hz"]


def features_to_long(
    study_id: int,
    lead_features: dict[str, dict],
) -> pd.DataFrame:
    """Convert per-lead feature dictionaries to a long-format table."""
    rows = []

    for lead, values in lead_features.items():
        rows.append(
            {
                "study_id": study_id,
                "lead": lead,
                "band_power": values.get("band_power", np.nan),
                "rel_band_power": values.get("rel_band_power", np.nan),
                "peak_freq_hz": values.get("peak_freq_hz", np.nan),
            }
        )

    return pd.DataFrame(
        rows,
        columns=[
            "study_id",
            "lead",
            "band_power",
            "rel_band_power",
            "peak_freq_hz",
        ],
    )


def summarize_leads(
    long_df: pd.DataFrame,
    min_leads: int = MIN_LEADS,
) -> pd.DataFrame:
    """Summarize usable independent-lead tremor features for each ECG study."""
    if long_df.duplicated(subset=["study_id", "lead"]).any():
        raise ValueError("duplicate study_id and lead pair")

    df = long_df.copy()

    for column in VALUE_COLS:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    independent = df["lead"].isin(INDEPENDENT_LEADS)

    band_power = df["band_power"].to_numpy(dtype=float)
    rel_power = df["rel_band_power"].to_numpy(dtype=float)

    usable = (
        independent
        & np.isfinite(band_power)
        & np.isfinite(rel_power)
        & (df["band_power"] >= 0)
    )

    df["_usable"] = usable

    rows = []

    for study_id in sorted(df["study_id"].unique()):
        study = df[df["study_id"] == study_id]
        valid = study[study["_usable"]]

        n_leads = int(len(valid))

        if n_leads >= min_leads:
            band_power_median = valid["band_power"].median()
            rel_power_median = valid["rel_band_power"].median()
            rel_power_max = valid["rel_band_power"].max()
            peak_freq_median = valid["peak_freq_hz"].median()
        else:
            band_power_median = np.nan
            rel_power_median = np.nan
            rel_power_max = np.nan
            peak_freq_median = np.nan

        rows.append(
            {
                "study_id": study_id,
                "tremor_band_power_median": band_power_median,
                "tremor_rel_power_median": rel_power_median,
                "tremor_rel_power_max": rel_power_max,
                "tremor_peak_freq_median": peak_freq_median,
                "tremor_n_leads": n_leads,
            }
        )

    out = pd.DataFrame(
        rows,
        columns=["study_id"] + TREMOR_COLS + QUALITY_COLS,
    )

    if not out.empty:
        out["tremor_n_leads"] = out["tremor_n_leads"].astype(int)

    return out