---
title: Tabular ECG features and report flags
context: AGENTS.md, docs/ANALYSIS_TABLE.md, src/tremor/analysis_table.py, sql/schema_full.sql, tests/test_tabular.py
writes: src/tremor/tabular.py
---
# Task
Create `src/tremor/tabular.py`. It turns the MIMIC-IV-ECG `machine_measurements` table (one row per ECG) into
numeric ECG features, turns the machine report text into True/False flags, and combines them with the cohort
into the tabular part of the analysis table described in `docs/ANALYSIS_TABLE.md`.

The file `tests/test_tabular.py` already exists and is the definition of done: every test in it must pass.
Do not create or change any other file.

# Imports and constants (module level, exactly these names)
```python
from tremor.analysis_table import DEMOGRAPHIC_COLS, ECG_FEATURE_COLS, FLAG_COLS, ID_COLS
from tremor.db import fetch_df, render

UNIT_MS = 1.0   # milliseconds per unit of the interval columns. Verified: the MIMIC-IV-ECG data dictionary lists
                # the interval columns in milliseconds and the axes in degrees. Keep this the only place the unit appears.

PLAUSIBLE = {"heart_rate_bpm": (20, 250), "pr_ms": (60, 400), "p_duration_ms": (20, 250),
             "qrs_ms": (40, 250), "qt_ms": (200, 700), "qtc_bazett_ms": (250, 700)}

REPORT_COLS = [f"report_{i}" for i in range(18)]

REPORT_FLAGS = {
    "pacemaker": {"include": ["paced", "pacemaker", "pacing"], "exclude": ["wandering atrial pacemaker"]},
    "atrial_fibrillation": {"include": ["atrial fibrillation", "afib"], "exclude": []},
    "bundle_branch_block": {"include": ["bundle branch block", "rbbb", "lbbb"], "exclude": []},
    "prolonged_qt": {"include": ["prolonged qt", "long qt", "qt prolongation"], "exclude": []},
    "ventricular_hypertrophy": {"include": ["ventricular hypertrophy", "lvh", "rvh"], "exclude": []},
}
```

# Functions (exact signatures)

## `derive_features(df: pd.DataFrame, unit_ms: float = UNIT_MS) -> pd.DataFrame`
Input: machine measurement rows with `study_id`, `subject_id`, and the columns `rr_interval`, `p_onset`, `p_end`,
`qrs_onset`, `qrs_end`, `t_end`, `p_axis`, `qrs_axis`, `t_axis`.
1. Read each of those nine columns with `pd.to_numeric(..., errors="coerce")` as float. A column that is missing
   from the input counts as all missing (NaN). Never raise because of bad or missing values.
2. `rr_interval` values that are 0 or negative count as missing.
3. Compute, in this order:
   - `heart_rate_bpm = 60000 / (rr_interval * unit_ms)`
   - `pr_ms = (qrs_onset - p_onset) * unit_ms`
   - `p_duration_ms = (p_end - p_onset) * unit_ms`
   - `qrs_ms = (qrs_end - qrs_onset) * unit_ms`
   - `qt_ms = (t_end - qrs_onset) * unit_ms`
   A duration that is 0 or negative becomes NaN.
4. Any of those five values outside its `PLAUSIBLE` range (inclusive) becomes NaN. This also removes huge
   placeholder values such as 29999.
5. `qtc_bazett_ms = qt_ms / sqrt(rr_s)` where `rr_s = rr_interval * unit_ms / 1000`, using the cleaned `qt_ms`.
   Then apply the `PLAUSIBLE` range for `qtc_bazett_ms`.
6. `p_axis`, `qrs_axis`, `t_axis`: copy through, but values outside -180 to 180 (inclusive) become NaN.
7. Return a NEW DataFrame with columns exactly `["study_id", "subject_id"] + ECG_FEATURE_COLS`, index reset.
   Do not modify the input DataFrame.

## `flag_reports(df: pd.DataFrame, flags: dict = REPORT_FLAGS) -> pd.DataFrame`
1. For each row, join the non-missing values of whichever `REPORT_COLS` exist in `df` into one string with spaces,
   lowercase it, and collapse runs of whitespace to a single space.
2. For each flag: first delete every `exclude` phrase from the text, then the flag is True if any `include`
   phrase appears in what remains (plain substring match).
3. Return columns exactly `["study_id", "subject_id"] + FLAG_COLS` (flag columns are named `flag_<name>`),
   with flag columns of dtype bool. These are automated machine reads: say so in the docstring, and that they are
   for exclusions and comparisons, not clinical labels.

## `assemble(features, flags, cohort, context) -> pd.DataFrame`
- `features`: output of `derive_features`. `flags`: output of `flag_reports`.
- `cohort`: columns `subject_id, study_id, label, match_group` (one row per patient).
- `context`: columns `study_id, gender, age` (gender is "M" or "F").
1. If `cohort["subject_id"]` has duplicates, raise `ValueError` (the rule is one ECG per patient).
2. Start from the cohort rows (the cohort decides which rows exist). Left-join `context`, `features` and `flags`
   on `study_id`. Drop `subject_id` from `features` and `flags` before joining so it is not duplicated.
3. `sex_male` = 1 when gender is "M", 0 when "F", NaN otherwise (compare case-insensitively).
4. Flag columns that are missing after the join become False and must be bool. Feature columns stay NaN.
5. `label` as int. Return columns exactly `ID_COLS + DEMOGRAPHIC_COLS + ECG_FEATURE_COLS + FLAG_COLS`, index reset.

## `load_tabular(conn, env: str = "prod") -> tuple[pd.DataFrame, pd.DataFrame]`
Reads the database; it is not unit tested. Use exactly these queries through `render` and `fetch_df`:
```python
MEASUREMENTS_SQL = "SELECT m.* FROM {machine_measurements} m JOIN {cohort} c ON c.study_id = m.study_id"
CONTEXT_SQL = "SELECT x.study_id, x.gender, x.age FROM {ecg_context} x JOIN {cohort} c ON c.study_id = x.study_id"
```
Return `(fetch_df(conn, render(MEASUREMENTS_SQL, env)), fetch_df(conn, render(CONTEXT_SQL, env)))`.
Never put table names directly in SQL; the `{placeholders}` add the `demo_`/`prod_` prefix.

# Constraints
- Python 3.11, pandas and numpy only (plus the two `tremor.db` helpers). No new dependencies.
- Type hints on every function, and a docstring stating inputs, outputs and units (ms, bpm, degrees).
- No em dashes anywhere in comments or docstrings. No real patient data anywhere.
