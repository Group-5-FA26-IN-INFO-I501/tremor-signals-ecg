---
title: Read cohort waveforms from a local copy, and fill tremor_features from it
context: AGENTS.md, src/tremor/features.py, src/tremor/run_demo.py, tests/test_local_waveforms.py
writes: src/tremor/features.py, src/tremor/run_demo.py
---
# Task
The signal code already streams one record at a time from PhysioNet. For the real cohort we instead download only
the cohort's waveform files once and read them from disk, which is faster and lets the run be repeated offline.
Add a local-copy read path and wire it into `run_demo.py`. `tests/test_local_waveforms.py` already exists and is
the definition of done: every test in it must pass. Change only `src/tremor/features.py` and
`src/tremor/run_demo.py`. Do not connect to a database, read `data/`, or touch the network while coding.

# Background (already in the repo, do not change)
- `features.record_features(record_path, pn_dir=None)` reads a WFDB record and returns
  `{lead_name: {"band_power": float, "rel_band_power": float, "peak_freq_hz": float}}`. With `pn_dir=None` it reads
  a local path; with `pn_dir` set it streams from PhysioNet.
- `run_demo.main()` selects `study_id, path` rows, splits each `path` into a directory and a record name, and calls
  `record_features(name, pn_dir=f"{PN_DIRS[env]}/{dir}")`, so today it always streams. `path` looks like
  `files/p1000/p10000032/s40689238/40689238`.
- MIMIC-IV-ECG waveforms are open access, so downloading them does not touch credentialed data.

# 1. Add `local_record_features` to features.py
```python
def local_record_features(local_root: str, rel_path: str) -> dict[str, dict]:
    """Per-lead tremor features for one record read from a local WFDB copy (no network).

    local_root: the folder that holds the downloaded ``files/...`` tree.
    rel_path:   the record path from ecg_records, e.g. ``files/p1000/p10000032/s40689238/40689238``.
    """
    from pathlib import Path
    return record_features(str(Path(local_root) / rel_path), pn_dir=None)
```
`record_path` passed to `record_features` has no file extension; `wfdb` finds the `.hea` and `.dat` beside it.

# 2. Add a `--local-dir` option to run_demo.py
- Add `ap.add_argument("--local-dir", default=None)`.
- In the row loop, when `--local-dir` is set, compute features from the local copy with
  `local_record_features(a.local_dir, r.path)` instead of the streaming
  `record_features(name, pn_dir=f"{PN_DIRS[env]}/{d}")`. Everything else (the DB query, the insert into
  `tremor_features`) stays the same.
- Import `local_record_features` alongside `record_features`.
- Update the module docstring to mention `--local-dir <folder>` for reading a downloaded copy.

# Constraints
pandas, numpy, wfdb only (all already used). Type hints and docstrings. No em dashes. No real patient data, no
database or network calls in anything you add that the tests run.
