import numpy as np
import pandas as pd

from tremor.cohort import match_controls
from tremor.features import band_features, lead_features, detect_r_peaks

FS = 500


def synth_ecg(tremor_hz=None, amp=0.0, seconds=10, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(seconds * FS) / FS
    x = np.zeros_like(t)
    for beat in np.arange(0.5, seconds, 0.9):
        x += np.exp(-((t - beat) ** 2) / (2 * 0.01**2))
    x += 0.01 * rng.standard_normal(len(t))
    if tremor_hz:
        x += amp * np.sin(2 * np.pi * tremor_hz * t)
    return x


def test_r_peaks_found():
    peaks = detect_r_peaks(synth_ecg(), FS)
    assert 9 <= len(peaks) <= 12


def test_tremor_band_detects_injected_6hz():
    clean = synth_ecg(seed=1)
    trem = synth_ecg(tremor_hz=6.0, amp=0.05, seed=1)
    f_clean = lead_features(clean[:, None], FS, ["I"])["I"]
    f_trem = lead_features(trem[:, None], FS, ["I"])["I"]
    assert f_trem["band_power"] > 5 * f_clean["band_power"]
    assert abs(f_trem["peak_freq_hz"] - 6.0) < 0.5


def test_band_features_keys():
    out = band_features(np.random.default_rng(0).standard_normal(5000), FS)
    assert set(out) == {"band_power", "rel_band_power", "peak_freq_hz"}


def test_matching_sex_age_ratio():
    cases = pd.DataFrame({"subject_id": [1], "study_id": [10], "gender": ["M"], "age": [70]})
    pool = pd.DataFrame(
        {
            "subject_id": range(100, 110),
            "study_id": range(200, 210),
            "gender": ["M"] * 5 + ["F"] * 5,
            "age": [68, 72, 90, 71, 69, 70, 70, 70, 70, 70],
        }
    )
    out = match_controls(cases, pool)
    ctrl = out[out.label == 0]
    assert len(ctrl) == 3
    assert (ctrl.gender == "M").all() and ((ctrl.age - 70).abs() <= 5).all()
