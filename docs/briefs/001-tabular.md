---
title: Tabular ECG features from machine measurements
context: AGENTS.md, docs/MODELING_PLAN.md, sql/schema_full.sql, src/tremor/db.py, src/tremor/cohort.py
writes: src/tremor/tabular.py, tests/test_tabular.py
---
# Task
Build `src/tremor/tabular.py`: turn the MIMIC-IV-ECG `machine_measurements` table into a numeric feature table for the
Parkinson's vs matched-control classifier, plus a helper that assembles features, labels and patient groups.
The table `machine_measurements` (see `sql/schema_full.sql`) has per-ECG columns: `rr_interval`, `p_onset`, `p_end`,
`qrs_onset`, `qrs_end`, `t_end`, `p_axis`, `qrs_axis`, `t_axis`, and text columns `report_0` to `report_17`.

# Interface
```python
UNIT_MS = 1.0   # milliseconds per unit of the interval columns. VERIFY against the MIMIC-IV-ECG documentation:
                # if onsets/ends are sample indices at 500 Hz, this must be 2.0. Keep it a single module constant.

PLAUSIBLE = {"heart_rate_bpm": (20, 250), "pr_ms": (60, 400), "p_duration_ms": (20, 250),
             "qrs_ms": (40, 250), "qt_ms": (200, 700), "qtc_bazett_ms": (250, 700)}

def derive_features(df: pd.DataFrame, unit_ms: float = UNIT_MS) -> pd.DataFrame: ...
def flag_reports(df: pd.DataFrame, flags: dict[str, list[str]] = REPORT_FLAGS) -> pd.DataFrame: ...
def assemble(features: pd.DataFrame, cohort: pd.DataFrame, context: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, pd.Series]: ...
def load_tabular(conn, env: str = "prod") -> tuple[pd.DataFrame, pd.DataFrame]: ...
```

# Behavior and edge cases
- `derive_features(df, unit_ms)`: input has the `machine_measurements` columns. Return a new DataFrame with `study_id`,
  `subject_id` and these columns (milliseconds unless named otherwise):
  - `heart_rate_bpm` = 60000 / (rr_interval * unit_ms)
  - `pr_ms` = (qrs_onset - p_onset) * unit_ms
  - `p_duration_ms` = (p_end - p_onset) * unit_ms
  - `qrs_ms` = (qrs_end - qrs_onset) * unit_ms
  - `qt_ms` = (t_end - qrs_onset) * unit_ms
  - `qtc_bazett_ms` = qt_ms / sqrt(rr_s), where rr_s = rr_interval * unit_ms / 1000
  - `p_axis`, `qrs_axis`, `t_axis` passed through, but set to NaN if outside [-180, 180]
  - Any derived value outside its range in `PLAUSIBLE` becomes NaN. Missing, zero or negative inputs give NaN. Never raise
    on bad values and never divide by zero (use NaN).
  - Do not modify the input DataFrame.
- `REPORT_FLAGS` (module constant) maps flag name to lowercase substrings: `pacemaker` -> ["pacemaker", "paced"],
  `atrial_fibrillation` -> ["atrial fibrillation", "afib"], `bundle_branch_block` -> ["bundle branch block"],
  `prolonged_qt` -> ["prolonged qt"], `ventricular_hypertrophy` -> ["ventricular hypertrophy"].
- `flag_reports(df, flags)`: join `report_0` to `report_17` (ignore missing columns and NaN) into one lowercase string per
  row, and return `study_id`, `subject_id` plus one boolean column named `flag_<name>` per flag. These are automated machine
  reads, so document that they are for exclusion and sensitivity checks, not for clinical claims.
- `assemble(features, cohort, context)`:
  - `cohort` has `subject_id, study_id, label, match_group`. `context` has `study_id, gender, age`.
  - Inner join on `study_id`. Raise `ValueError` if a `subject_id` appears more than once (one ECG per patient rule).
  - Return `X` (numeric columns: the derived features and axes, plus `age` and `sex_male` = 1 if gender == "M" else 0),
    `y` (label as int) and `groups` (subject_id), all with the same index. `X` must not contain `subject_id`,
    `study_id`, `label` or `match_group`.
- `load_tabular(conn, env="prod")`: two parameterless SELECTs written with `{table}` placeholders and passed through
  `tremor.db.render(sql, env)`: all columns of `{machine_measurements}` joined to `{cohort}` on `study_id`, and
  `study_id, gender, age` from `{ecg_context}` for the same studies. Return `(measurements_df, context_df)` using
  `tremor.db.fetch_df`. No f-strings in SQL.

# Tests (tests/test_tabular.py; no database, no network; small synthetic DataFrames)
1. rr_interval=1000, p_onset=100, p_end=200, qrs_onset=250, qrs_end=340, t_end=650 gives heart_rate 60, pr 150,
   p_duration 100, qrs 90, qt 400, qtc_bazett 400 (all with unit_ms=1.0).
2. The same row with unit_ms=2.0 doubles the interval durations and halves the heart rate when rr_interval is unchanged
   (state the expected numbers in the test).
3. rr_interval=0, negative values, missing values and implausible values give NaN and no exception.
4. An axis of 400 becomes NaN; an axis of -30 is kept.
5. The input DataFrame is unchanged after `derive_features`.
6. `flag_reports` detects "pacemaker" in `report_3` and "Atrial fibrillation" (mixed case) in `report_0`, ignores NaN.
7. `assemble` returns aligned X, y, groups; X has no id or label columns; sex_male is coded; a duplicate subject_id raises.

# Constraints
- Follow AGENTS.md: type hints, docstrings stating inputs, outputs and units, parameterized SQL, no em dashes in prose or comments.
- Pure functions for everything except `load_tabular`. pandas and numpy only (no new dependencies).
- Never hard-code table names in SQL; use `{placeholders}` and `render`.
