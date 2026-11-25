---
title: Cohort v2 (diagnosis-linked case ECGs, exclusions, tie-safe matching, cohort flow counts)
context: AGENTS.md, docs/COHORT_DEFINITION.md, sql/schema_full.sql, src/tremor/cohort.py, src/tremor/db.py, tests/test_cohort.py
writes: src/tremor/cohort.py, docs/COHORT_DEFINITION.md
---
# Task
Rewrite the prod path of `src/tremor/cohort.py` so the real cohort follows the decisions below, and make the demo
path tie-safe. `tests/test_cohort.py` already exists and is the definition of done: every test in it must pass, and
`tests/test_db_config.py` must keep passing. Change only `src/tremor/cohort.py` and `docs/COHORT_DEFINITION.md`.
Never connect to a database or read `data/` while working; the tests use synthetic frames and a fake connection.

# Decisions (already made; implement them, do not revisit)
1. **Case ECG:** a case is a patient with at least one eligible ECG whose `study_id` has an ICD-10 `G20%` code in
   `ecg_diagnosis` (the code is linked to that ECG's stay). The case's index ECG is the earliest such eligible ECG.
2. **Control ECG:** a control candidate is a patient with no `G20%` or `G25%` code on any ECG in `ecg_diagnosis`, and
   no ECG in the case study list. Their index ECG is their earliest eligible ECG.
3. **Eligible ECG:** taken in the ED or hospital (`ecg_taken_in_ed_or_hosp == 1`); `gender` is `"M"` or `"F"`;
   `age` and `ecg_time` are not missing; not after the date of death (`ecg_time` date <= `dod` when `dod` is known);
   and `study_id` is not in the ineligible set (paced ECGs and ECGs with no machine measurements).
4. **Ties:** when a patient has two ECGs at the same earliest time, take the lowest `study_id`. Exactly one ECG per
   patient, always.
5. **Matching:** sex exact, age within `AGE_TOL` (5) years, up to `RATIO` (3) controls per case, without
   replacement, `seed=0`, using the existing greedy `match_controls`. Cases are matched in ascending `subject_id`
   order and the control pool is sorted by `subject_id` before matching, so the result is reproducible. A case that
   gets no control is dropped (it cannot be compared). Match groups are renumbered 0, 1, 2, ... in order.
6. **Never rely on INSERT IGNORE:** validate the cohort before writing and raise if anything is wrong.

# Constants (module level, exactly these names and values)
```python
AGE_TOL = 5
RATIO = 3
SUPPRESS_BELOW = 11
STEP_NAMES = ["all ECGs", "ED or hospital ECGs", "eligible ECGs", "patients with an index ECG", "matched cohort"]
ECG_COLUMNS = ["subject_id", "study_id", "ecg_time", "gender", "age", "dod", "ecg_taken_in_ed_or_hosp"]
COHORT_COLUMNS = ["subject_id", "study_id", "label", "match_group", "gender", "age"]
```
Keep `FIRST_ECG_SQL`, `CASE_SQL`, `EXCLUDE_SQL`, `PROD_CASE_SQL` and `PROD_EXCLUDE_SQL` as they are. Add these prod
queries (each must render with `db.render(..., "prod")`; use `%%` for a literal `%`):
- `PROD_ECGS_SQL`: `ECG_COLUMNS` from `{ecg_context}` for every ECG (no filter; the step counts need all of them).
- `PROD_NO_MEASUREMENTS_SQL`: `study_id` of ED or hospital ECGs in `{ecg_context}` with no row in
  `{machine_measurements}` (LEFT JOIN ... WHERE m.study_id IS NULL).
- `PROD_REPORTS_SQL`: `study_id`, `subject_id` and `CONCAT_WS(' ', report_0, ..., report_17) AS report_0` from
  `{machine_measurements}` joined to `{ecg_context}`, ED or hospital ECGs only.
- `PROD_CASE_STUDIES_SQL`: `SELECT DISTINCT study_id FROM {ecg_diagnosis} WHERE icd_code LIKE 'G20%%'`.
`queries(env)` must still return a tuple of SQL strings: for prod return
`(PROD_ECGS_SQL, PROD_CASE_STUDIES_SQL, PROD_EXCLUDE_SQL, PROD_NO_MEASUREMENTS_SQL, PROD_REPORTS_SQL)`; for demo keep
`(FIRST_ECG_SQL, CASE_SQL, EXCLUDE_SQL)`. Remove `PROD_FIRST_ECG_SQL`.

# Functions (exact signatures)

## `match_controls(cases, pool, ratio=RATIO, tol=AGE_TOL, seed=0) -> pd.DataFrame`
Keep the existing algorithm, with two changes: for empty `cases` return an empty DataFrame with the input columns
plus `label` and `match_group`; and return only the columns of `cases` plus `label` and `match_group`.

## `eligible_ecgs(ecgs, ineligible_study_ids) -> pd.DataFrame`
Apply decision 3. Convert `ecg_time` and `dod` with `pd.to_datetime(..., errors="coerce")` first; compare
`ecg_time.dt.normalize() <= dod`. Return the eligible rows (all input columns), index reset.

## `pick_index_ecgs(ecgs) -> pd.DataFrame`
One row per `subject_id`: the earliest `ecg_time`, ties broken by the lowest `study_id` (decision 4). Sort by
`["subject_id", "ecg_time", "study_id"]` and keep the first row per subject. Return sorted by `subject_id`, index reset.

## `validate_cohort(cohort, ratio=RATIO, tol=AGE_TOL) -> None`
Raise `ValueError` (with a message naming the problem, never patient values) if any of these fail:
`subject_id` is unique; every `match_group` has exactly one row with `label == 1` and between 1 and `ratio` rows with
`label == 0`; every control has the same `gender` as its group's case and `abs(age - case age) <= tol`.

## `assemble_cohort(ecgs, case_study_ids, exclude_subject_ids, ineligible_study_ids, ratio=RATIO, tol=AGE_TOL, seed=0) -> tuple[pd.DataFrame, pd.DataFrame]`
Pure function (no database). `ecgs` has `ECG_COLUMNS`.
1. `elig = eligible_ecgs(ecgs, ineligible_study_ids)`.
2. `cases = pick_index_ecgs(elig[elig.study_id.isin(case_study_ids)])`.
3. Case-linked subjects = subjects of any row of `ecgs` (eligible or not) whose `study_id` is in `case_study_ids`.
   `pool = pick_index_ecgs(elig[~subject in exclude_subject_ids and ~subject in case-linked subjects])`.
4. `matched = match_controls(cases, pool, ratio, tol, seed)`; drop groups with no control; renumber `match_group`
   0, 1, 2, ... in their existing order; keep `COHORT_COLUMNS` with `subject_id`, `study_id`, `label`,
   `match_group` as int.
5. `validate_cohort(matched, ratio, tol)` (skip when empty).
6. Steps: a DataFrame with columns `step, count` and one row per `STEP_NAMES` entry, in order: `len(ecgs)`; the
   number of ED or hospital ECGs; `len(elig)`; `len(cases) + len(pool)`; `len(matched)`. Counts are ints.
Return `(matched, steps)`.

## `suppress_steps(steps) -> pd.DataFrame`
Copy of `steps` where any `count` from 1 to 10 becomes the string `"<11"` (0 and 11+ stay as ints).

## `pacemaker_study_ids(reports) -> set[int]`
`reports` has `study_id`, `subject_id`, `report_0`. Import `flag_reports` from `tremor.tabular` inside the function
and return the set of `study_id` where `flag_pacemaker` is True.

## `build(conn, env="demo", steps_path=None) -> pd.DataFrame`
- `env == "demo"`: keep today's behavior, but pass the first-ECG rows through `pick_index_ecgs` first (the demo
  query has no `ecg_time` column, so for demo sort by `study_id` only: add `ecg_time = study_id` before calling it),
  then validate before writing.
- `env == "prod"`: fetch with `fetch_df(conn, render(SQL, env))` for each of the five prod queries; ineligible =
  no-measurement study_ids plus `pacemaker_study_ids(reports)`; exclude = subject_ids from `PROD_EXCLUDE_SQL`; case
  studies from `PROD_CASE_STUDIES_SQL`; then `assemble_cohort`. Print each step name with its count after
  `suppress_steps` (aggregates only). If `steps_path` is given, create its folder and write `suppress_steps(steps)`
  there as CSV with `index=False`.
- Both: if the cohort is empty, return it without touching the table. Otherwise run
  `DELETE FROM` the cohort table (via `tbl("cohort", env)` and `conn.cursor()`), then
  `insert_df(conn, tbl("cohort", env), cohort[["subject_id", "study_id", "label", "match_group"]])`, then return
  the cohort.

## `main()`
Add `--steps-out` (default `None`). For prod, when it is not given, use `reports/real/tables/cohort_steps.csv`.

# docs/COHORT_DEFINITION.md
Rewrite the Cases, Controls and Exclusions sections to state decisions 1 to 6 in plain language (no em dashes), and
note that diagnosis codes come from ECG-linked ED and hospital stays (MIMIC-IV-ECG-Ext-ICD), ICD-10 only.

# Constraints
pandas and numpy only. Type hints and docstrings. No em dashes. Print only counts, never rows or IDs.
