---
title: Summarize per-lead tremor features into one row per ECG
context: AGENTS.md, docs/ANALYSIS_TABLE.md, src/tremor/analysis_table.py, src/tremor/features.py, tests/test_waveform_summary.py
writes: src/tremor/waveform_summary.py
---
# Task
Create `src/tremor/waveform_summary.py`. The existing `src/tremor/features.py` computes three tremor values for
each of the 12 ECG leads (`band_power`, `rel_band_power`, `peak_freq_hz`). The model and the statistics need one
row per ECG, so this module summarizes the leads into the four `TREMOR_COLS` plus a lead count.

Only the eight independent leads are used (I, II, V1 to V6). Leads III, aVR, aVL and aVF are calculated from I and
II, so including them would count the same signal twice.

The file `tests/test_waveform_summary.py` already exists and is the definition of done: every test in it must pass.
Do not create or change any other file. Do not edit `features.py`.

# Imports and constants (module level, exactly these names)
```python
from tremor.analysis_table import INDEPENDENT_LEADS, QUALITY_COLS, TREMOR_COLS

MIN_LEADS = 6
VALUE_COLS = ["band_power", "rel_band_power", "peak_freq_hz"]
```

# Functions (exact signatures)

## `features_to_long(study_id: int, lead_features: dict[str, dict]) -> pd.DataFrame`
`lead_features` is what `features.lead_features()` or `features.record_features()` returns:
`{"I": {"band_power": ..., "rel_band_power": ..., "peak_freq_hz": ...}, "II": {...}, ...}`.
Return one row per lead, in the dict's order, with columns exactly
`["study_id", "lead", "band_power", "rel_band_power", "peak_freq_hz"]`. A value missing from a lead's dict is NaN.

## `summarize_leads(long_df: pd.DataFrame, min_leads: int = MIN_LEADS) -> pd.DataFrame`
Input columns: `study_id, lead, band_power, rel_band_power, peak_freq_hz` (other columns, such as `label`, may be
present and are ignored).
1. If any (`study_id`, `lead`) pair appears more than once, raise `ValueError`.
2. Convert the three value columns to float with `pd.to_numeric(..., errors="coerce")`.
3. A lead is usable when ALL of these hold: its name is in `INDEPENDENT_LEADS`; `band_power` is finite (not NaN,
   not inf); `rel_band_power` is finite; `band_power >= 0`. A missing `peak_freq_hz` does NOT make a lead unusable.
4. For each study_id (every study that appears in the input, even with no usable leads), sorted ascending:
   - `tremor_n_leads` = number of usable leads (int).
   - If `tremor_n_leads >= min_leads`:
     `tremor_band_power_median` = median of `band_power` over usable leads,
     `tremor_rel_power_median` = median of `rel_band_power`,
     `tremor_rel_power_max` = max of `rel_band_power`,
     `tremor_peak_freq_median` = median of the non-missing `peak_freq_hz` values.
   - Otherwise all four `TREMOR_COLS` are NaN.
5. Return columns exactly `["study_id"] + TREMOR_COLS + QUALITY_COLS`, one row per study, index reset, with
   `tremor_n_leads` as an integer dtype.

# How this is used later (no code needed now)
On real data, `run_demo.py` writes per-lead rows to the `tremor_features` table. The integration step will read that
table and call `summarize_leads`, then join the result to the analysis table on `study_id`. Pacemaker ECGs are
handled by excluding them with the `flag_pacemaker` report flag, not inside this module.

# Constraints
- pandas and numpy only. Type hints and docstrings with units (power is in signal units squared; frequency in Hz).
- No em dashes. No real patient data.
