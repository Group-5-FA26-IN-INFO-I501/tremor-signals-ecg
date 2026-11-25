"""Waveform tremor features.

Idea: the heartbeat is highly repetitive. Subtract the median beat (aligned on R peaks)
from each lead; what remains is non-cardiac activity (baseline motion, muscle noise,
possible tremor). Measure Welch power of the residual in the 3 to 12 Hz tremor band.
"""
from __future__ import annotations

import numpy as np
from scipy import signal

TREMOR_BAND = (3.0, 12.0)
TOTAL_BAND = (0.5, 40.0)


def detect_r_peaks(x: np.ndarray, fs: float) -> np.ndarray:
    """Simple R-peak detector: bandpass 5-20 Hz, square, find peaks with 250 ms refractory."""
    sos = signal.butter(2, [5, 20], btype="band", fs=fs, output="sos")
    y = signal.sosfiltfilt(sos, x) ** 2
    if not np.any(y > 0):
        return np.array([], dtype=int)
    peaks, _ = signal.find_peaks(y, height=0.3 * y.max(), distance=int(0.25 * fs))
    return peaks


def remove_mean_beat(x: np.ndarray, fs: float, peaks: np.ndarray, pre=0.25, post=0.45) -> np.ndarray:
    """Subtract the median beat template around each R peak. Returns residual (same length)."""
    a, b = int(pre * fs), int(post * fs)
    valid = [p for p in peaks if p - a >= 0 and p + b <= len(x)]
    if len(valid) < 3:
        return x - np.mean(x)
    beats = np.stack([x[p - a : p + b] for p in valid])
    template = np.median(beats, axis=0)
    resid = x.astype(float).copy()
    for p in valid:
        resid[p - a : p + b] -= template
    return resid - np.mean(resid)


def band_features(resid: np.ndarray, fs: float) -> dict:
    nper = min(len(resid), int(4 * fs))  # 4 s windows give ~0.25 Hz resolution
    f, pxx = signal.welch(resid, fs=fs, nperseg=nper)
    band = (f >= TREMOR_BAND[0]) & (f <= TREMOR_BAND[1])
    total = (f >= TOTAL_BAND[0]) & (f <= TOTAL_BAND[1])
    bp = float(np.trapezoid(pxx[band], f[band]))
    tp = float(np.trapezoid(pxx[total], f[total]))
    peak = float(f[band][np.argmax(pxx[band])]) if band.any() else float("nan")
    return {"band_power": bp, "rel_band_power": bp / tp if tp > 0 else float("nan"), "peak_freq_hz": peak}


def lead_features(sig: np.ndarray, fs: float, lead_names: list[str]) -> dict[str, dict]:
    """sig: (n_samples, n_leads). Uses one shared R-peak set (from the strongest lead)."""
    ref = int(np.argmax(np.ptp(sig, axis=0)))
    peaks = detect_r_peaks(sig[:, ref] - np.mean(sig[:, ref]), fs)
    return {
        name: band_features(remove_mean_beat(sig[:, i], fs, peaks), fs)
        for i, name in enumerate(lead_names)
    }


def record_features(record_path: str, pn_dir: str | None = None) -> dict[str, dict]:
    """Read a WFDB record (local path, or PhysioNet via pn_dir) and compute per-lead features."""
    import wfdb

    if pn_dir:
        rec = wfdb.rdrecord(record_path, pn_dir=pn_dir)
    else:
        rec = wfdb.rdrecord(record_path)
    sig = np.nan_to_num(rec.p_signal)
    return lead_features(sig, rec.fs, list(rec.sig_name))


def local_record_features(local_root: str, rel_path: str) -> dict[str, dict]:
    """Per-lead tremor features for one record read from a local WFDB copy (no network).

    local_root: the folder that holds the downloaded ``files/...`` tree.
    rel_path:   the record path from ecg_records, e.g. ``files/p1000/p10000032/s40689238/40689238``.
    """
    from pathlib import Path

    return record_features(str(Path(local_root) / rel_path), pn_dir=None)
