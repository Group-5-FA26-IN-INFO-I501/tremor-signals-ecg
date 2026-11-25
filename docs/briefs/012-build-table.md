---
title: Build and store the real analysis table (one row per patient)
context: AGENTS.md, docs/ANALYSIS_TABLE.md, src/tremor/analysis_table.py, src/tremor/tabular.py, src/tremor/waveform_summary.py, src/tremor/db.py, sql/schema_full.sql, tests/test_build_table.py
writes: src/tremor/build_table.py, src/tremor/db.py, sql/schema_full.sql
---
# Task
Create `src/tremor/build_table.py`, which assembles the one-row-per-patient analysis table
(`docs/ANALYSIS_TABLE.md`, columns = `analysis_table.ALL_COLUMNS`) from the real tables and stores it in a new
`analysis_table` database table, so every analysis reads the same table. `tests/test_build_table.py` already exists
and is the definition of done: every test in it must pass, and the rest of the suite must stay green. Change only
`src/tremor/build_table.py`, `src/tremor/db.py`, and `sql/schema_full.sql`. Never connect to a database or read
`data/` while coding; the tests use synthetic frames and a fake connection.

# Building blocks already in the repo (do not change them)
- `tabular.load_tabular(conn, env) -> (measurements, context)`: raw machine measurements and `study_id, gender, age`.
- `tabular.derive_features(measurements) -> study_id, subject_id + ECG_FEATURE_COLS`.
- `tabular.flag_reports(measurements) -> study_id, subject_id + FLAG_COLS`.
- `tabular.assemble(features, flags, cohort, context) -> ID_COLS + DEMOGRAPHIC_COLS + ECG_FEATURE_COLS + FLAG_COLS`
  (one row per cohort patient; it does NOT add the tremor columns).
- `waveform_summary.summarize_leads(long_df) -> study_id + TREMOR_COLS + QUALITY_COLS`, where `long_df` has
  `study_id, lead, band_power, rel_band_power, peak_freq_hz` (the shape of the `tremor_features` table).
- `analysis_table.ALL_COLUMNS`, `TREMOR_COLS`, `QUALITY_COLS`, `validate_analysis_table(df)`.
- `db.fetch_df`, `db.insert_df`, `db.render`, `db.tbl`, `db.get_conn`, `db.resolve_env`, `db.TABLES`.

# 1. src/tremor/db.py
Add `"analysis_table"` to the end of the `TABLES` tuple (so it gets the `demo_`/`prod_` prefix like the others).

# 2. sql/schema_full.sql
Add one `CREATE TABLE IF NOT EXISTS {analysis_table} ( ... );` whose columns are exactly `ALL_COLUMNS` in order:
`subject_id INT, study_id INT, match_group INT, label TINYINT`, then `age DOUBLE, sex_male DOUBLE`, the nine
`ECG_FEATURE_COLS` as `DOUBLE`, the five `FLAG_COLS` as `TINYINT`, the four `TREMOR_COLS` as `DOUBLE`, and
`tremor_n_leads INT`. `PRIMARY KEY (study_id)`. (The db-config test checks every table in `TABLES` has a schema
entry, so this must be present and render for both envs.)

# 3. src/tremor/build_table.py

## SQL constants
```python
COHORT_SQL = "SELECT subject_id, study_id, match_group, label FROM {cohort}"
TREMOR_SQL = ("SELECT t.study_id, t.lead, t.band_power, t.rel_band_power, t.peak_freq_hz "
              "FROM {tremor_features} t JOIN {cohort} c ON c.study_id = t.study_id")
```

## `assemble_analysis_table(cohort, measurements, context, tremor_long) -> pd.DataFrame`
Pure function, no database:
1. `features = derive_features(measurements)`; `flags = flag_reports(measurements)`.
2. `base = assemble(features, flags, cohort, context)`.
3. If `tremor_long` is empty, make an empty frame with columns `["study_id"] + TREMOR_COLS + QUALITY_COLS`;
   otherwise `tremor = summarize_leads(tremor_long)`.
4. Left-merge `tremor` onto `base` on `study_id`. Any `TREMOR_COLS` missing become NaN; `tremor_n_leads` missing
   becomes 0, then cast `tremor_n_leads` to int (a patient with no or too few usable leads keeps NaN tremor values
   and an integer lead count).
5. Reorder to exactly `ALL_COLUMNS`, reset the index, call `validate_analysis_table`, and return it.

## `build_analysis_table(conn, env="prod") -> pd.DataFrame`
Fetch the cohort (`COHORT_SQL`), call `load_tabular(conn, env)` for measurements and context, fetch the tremor rows
(`TREMOR_SQL`), then `return assemble_analysis_table(...)`. Use `fetch_df(conn, render(SQL, env))`.

## `store_analysis_table(conn, table, env="prod") -> int`
`DELETE FROM` the `tbl("analysis_table", env)` table through `conn.cursor()`, then
`insert_df(conn, tbl("analysis_table", env), table)` and return the row count.

## `load_analysis_table(env="prod") -> pd.DataFrame`
Open `get_conn(env)`, `fetch_df(conn, render("SELECT * FROM {analysis_table}", env))`, run `validate_analysis_table`,
return it. (This is the one call every real-data analysis uses to read the table.)

## `main(argv=None) -> int`
`python -m tremor.build_table --env prod`: resolve the env, open a connection, build and store, print one line with
the patient count, case count, and rows stored (counts only, never rows). Return 0.

# Constraints
pandas only (plus the repo modules above). Type hints and docstrings. No em dashes. Print only counts, never rows.
