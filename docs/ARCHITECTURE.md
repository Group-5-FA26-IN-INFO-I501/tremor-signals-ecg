# Software Architecture

## Goals
- Reproducible path from raw PhysioNet files to a labeled feature table and model results.
- Runs on the course Jupyter hub against MySQL on the same host (one shared group database, personal logins), or on a member's own machine.
- Demo mode (open data) and full mode (credentialed data) share the same code where possible.

## Layers
```mermaid
flowchart TB
  subgraph Sources
    A1[MIMIC-IV Clinical Demo v2.2<br/>open CSV]
    A2[MIMIC-IV-ECG Demo v0.1<br/>open record_list + WFDB]
    A3[Full: MIMIC-IV-ECG v1.0<br/>open]
    A4[Full: MIMIC-IV-ECG-Ext-ICD<br/>credentialed]
  end
  subgraph Ingest
    B1[download.py<br/>fetch + SHA256 verify]
    B2[load_demo.py<br/>CSV to MySQL]
  end
  subgraph Storage[MySQL]
    C1[(patients, admissions,<br/>diagnoses_icd)]
    C2[(ecg_records)]
    C3[(cohort)]
    C4[(tremor_features)]
  end
  subgraph Compute
    D1[cohort.py<br/>case/control + matching]
    D2[features.py<br/>beat removal + Welch band power]
    D3[run_demo.py<br/>orchestrates feature extraction]
  end
  subgraph Modeling[Modeling - planned]
    E1[train.py<br/>LR, gradient boosting]
    E2[evaluate.py<br/>AUROC, sens, spec]
  end
  A1 --> B1
  A2 --> B1
  B1 --> B2
  B2 --> C1
  B2 --> C2
  C1 --> D1
  C2 --> D1
  D1 --> C3
  C3 --> D3
  C2 --> D3
  D3 --> D2
  D2 --> C4
  C4 --> E1
  C3 --> E1
  E1 --> E2
  A3 -.full mode.-> B1
  A4 -.full mode.-> B1
```

## Environments
Two environments with identical tables. On the course hub they share one database and tables carry a `demo_` / `prod_` name prefix (no prefix when each has its own database; see `docs/DB_CONNECTION.md`): `demo` (open demo data, whole team) and
`prod` (full data including credentialed Ext-ICD tables, credentialed members only). `db.get_conn(env)`
chooses the database; every script takes `--env demo|prod`. Prod cohort queries read `ecg_diagnosis` and
`ecg_context`; demo cohort queries read `diagnoses_icd` and `patients`.

## Modules (`src/tremor/`)
| Module | Responsibility | Touches DB | Touches network |
|---|---|---|---|
| `db.py` | Connection settings from env/`.env` or the class credentials file, table prefixes (`tbl`, `render`), `get_conn`, `query`, `run_sql_file`, `fetch_df`, `insert_df` (INSERT IGNORE, chunked) | yes | no |
| `dbinfo.py` | Connection diagnosis: settings source, user, visible databases, grants (no secrets), tables | yes | no |
| `bootstrap.py` | Idempotent setup steps: check, init, demo, ecg (open files), prod, cohort, summary (script and `notebooks/00_setup.ipynb`) | yes | demo download only |
| `download.py` | Download demo files, SHA256 check against `SHA256SUMS.txt` | no | yes |
| `init_db.py` | Create the databases if missing and apply the identical schema for each environment | yes | no |
| `repair_download.py` | Repair a damaged download by comparing the bad rows with the server's bytes (range requests); prints offsets only | yes | yes |
| `check_ecg_files.py` | Compare the downloaded ECG CSV headers and data dictionary with our table columns (names only) | yes | no |
| `verify_ecg.py` | After loading: row counts, unmatched ids, `rr_interval` and QRS ranges, empty shares (aggregates only, warns on odd values) | yes | no |
| `check_diag_file.py` | Format check of the Ext-ICD file (column names, code shapes, `parse_code_list` coverage); prints no rows | yes | no |
| `load_full.py` | Load record_list, machine_measurements, Ext-ICD (context + exploded diagnoses) into prod; confirmation needed only for the Ext-ICD pieces | yes | no |
| `load_demo.py` | Apply `sql/schema.sql`, load CSVs | yes | no |
| `cohort.py` | Find cases, exclude confounders, match controls (sex, age within 5 y, up to 3:1), write `cohort` | yes | no |
| `features.py` | R-peak detection, median-beat subtraction, Welch PSD, 3 to 12 Hz band power per lead | no | only via `record_features(pn_dir=...)` |
| `tabular.py` | Machine-measurement features: `derive_features` (heart rate, PR, P duration, QRS, QT, Bazett QTc in ms, axes; implausible values become NaN), `flag_reports` (automated report text flags for exclusion and sensitivity checks only), `assemble` (X, y, patient groups; raises on a repeated subject_id), `load_tabular` | yes (`load_tabular` only) | no |
| `summary.py` | Reporting tables: `table1` (median [IQR] or n (%) for cases vs controls, with standardized mean difference and missing counts) and `flow_table` (CONSORT-style counts and rows removed per step) | no | no |
| `run_batch.py` | Resumable batch of waveform features for the cohort: chunked writes, parallel fetches, retries, failed records logged to `data/batch_failures.csv`, `--dry-run` | yes | yes |
| `run_demo.py` | Read cohort or any ECGs, stream WFDB records, write `tremor_features` | yes | yes |

Planned: `train.py`, `evaluate.py`.

## Key design decisions
- **MySQL driver, not an ORM.** Plain `mysql-connector-python` with parameterized SQL, as the team requested.
- **Greedy matching in Python, candidate selection in SQL.** Easy to read and test; 100-patient demo is small.
- **Residual-after-template tremor feature.** The heartbeat dominates 3 to 12 Hz energy, so subtract the
  median beat per lead, then measure what remains. Shared R-peaks come from the highest-amplitude lead.
- **One ECG per patient (earliest).** Prevents leakage across train/test and keeps controls independent.
- **Idempotent loads.** `INSERT IGNORE` plus primary keys; rerunning does not duplicate rows.

## Known limitations
- Greedy matching is order dependent (seeded shuffle for reproducibility).
- R-peak detector is simple; poor-quality ECGs may produce a fallback (mean removal only).
- The demo cannot validate clinical signal; it only exercises code.
- Live MySQL and PhysioNet paths have not been integration tested by the author.
- `UNIT_MS` in `tabular.py` is 1.0 and has not been verified against the MIMIC-IV-ECG documentation; if the interval columns are sample indices at 500 Hz it must be 2.0. `load_tabular` has not been tested against a database.

## Full-data extension points
1. Add `machine_measurements` and `ecg_diagnosis` tables to `sql/schema.sql`.
2. Loader that splits Ext-ICD diagnosis lists into one code per row.
3. Point `CASE_SQL` and `EXCLUDE_SQL` in `cohort.py` at `ecg_diagnosis` and restrict to ED/hospital ECGs.
4. Add pacemaker and missing-lead exclusions.
5. Parallelize feature extraction (per-record, pure function, safe to multiprocess).
