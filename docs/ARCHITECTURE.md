# Software Architecture

## Goals
- Reproducible path from raw PhysioNet files to a labeled feature table and model results.
- Each credentialed team member runs everything on their own machine and their own MySQL copy.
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
One MySQL server, two databases with identical tables: `tremor_demo` (open demo data, whole team) and
`tremor_prod` (full data including credentialed Ext-ICD tables, credentialed members only). `db.get_conn(env)`
chooses the database; every script takes `--env demo|prod`. Prod cohort queries read `ecg_diagnosis` and
`ecg_context`; demo cohort queries read `diagnoses_icd` and `patients`.

## Modules (`src/tremor/`)
| Module | Responsibility | Touches DB | Touches network |
|---|---|---|---|
| `db.py` | Connection from `.env`, `run_sql_file`, `fetch_df`, `insert_df` (INSERT IGNORE, chunked) | yes | no |
| `download.py` | Download demo files, SHA256 check against `SHA256SUMS.txt` | no | yes |
| `init_db.py` | Create `tremor_demo` and `tremor_prod`, apply identical schema | yes | no |
| `load_full.py` | Load record_list, machine_measurements, Ext-ICD (context + exploded diagnoses) into prod | yes | no |
| `load_demo.py` | Apply `sql/schema.sql`, load CSVs | yes | no |
| `cohort.py` | Find cases, exclude confounders, match controls (sex, age within 5 y, up to 3:1), write `cohort` | yes | no |
| `features.py` | R-peak detection, median-beat subtraction, Welch PSD, 3 to 12 Hz band power per lead | no | only via `record_features(pn_dir=...)` |
| `run_demo.py` | Read cohort or any ECGs, stream WFDB records, write `tremor_features` | yes | yes |

Planned: `train.py`, `evaluate.py`, `tabular.py` (machine measurements features).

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

## Full-data extension points
1. Add `machine_measurements` and `ecg_diagnosis` tables to `sql/schema.sql`.
2. Loader that splits Ext-ICD diagnosis lists into one code per row.
3. Point `CASE_SQL` and `EXCLUDE_SQL` in `cohort.py` at `ecg_diagnosis` and restrict to ED/hospital ECGs.
4. Add pacemaker and missing-lead exclusions.
5. Parallelize feature extraction (per-record, pure function, safe to multiprocess).
