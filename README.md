# Hidden Tremor Signals in Routine ECGs

Binary classification: Parkinson's disease (ICD-10 G20, ICD-9 332.0) vs matched controls,
using (a) tabular ECG measurements and (b) tremor-band (3 to 12 Hz) features from the waveform.

This scaffold runs on the **open demo data** so the code can be built before PhysioNet
credentialing finishes. Results from the demo are for testing code only.

## Setup
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=src
# Database login: on the course Jupyter hub, keep your class credentials file (e.g. braxphil-mysql-password)
# in your home folder and it is found automatically. Elsewhere: cp .env.example .env and fill it in.
# On the hub, also set the shared group database in .env (two lines, see docs/DB_CONNECTION.md).
# Details: docs/DB_CONNECTION.md. Check it with:  python -m tremor.dbinfo
```

## Two environments with identical tables
| Environment | Holds | Who may access |
|---|---|---|
| `demo` | open demo data (clinical demo v2.2, ECG demo) | whole team |
| `prod` | full MIMIC-IV-ECG + credentialed Ext-ICD tables | **credentialed members only** |

Both have identical tables (`sql/schema.sql` + `sql/schema_full.sql`), so the same code runs on either:
pass `--env demo|prod` or set `TREMOR_ENV`. On the course hub the group has ONE shared database
(`I501_Fall2026_rshirad_group05_db`), so tables are separated by name prefix (`demo_patients`, `prod_ecg_records`).
With two databases there is no prefix. Write SQL with `{patients}`-style placeholders. See `docs/DB_CONNECTION.md`.

## Run
```bash
python -m tremor.init_db --env both          # create the tables for both environments
python -m tremor.bootstrap                   # one command: check, init, demo load, cohort, summary (see docs/BOOTSTRAP.md)
python -m tremor.download                    # demo files with SHA256 check
python -m tremor.load_demo                   # demo CSVs -> demo environment
python -m tremor.cohort --env demo           # may be empty on the 100-patient demo
python -m tremor.run_demo --env demo --limit 20 --all-ecgs

# Full data (credentialed members; download files into data/mimic-iv-ecg/ and data/ecg-ext-icd/ first)
python -m tremor.load_full --confirm-credentialed     # -> prod environment
python -m tremor.cohort --env prod
python -m tremor.run_demo --env prod --limit 200

pytest                                       # offline unit tests
```

## Layout
- `sql/schema.sql` tables (patients, admissions, diagnoses_icd, ecg_records, cohort, tremor_features)
- `src/tremor/db.py` mysql-connector helper (reads the class credentials file or `.env`); `dbinfo.py`; `bootstrap.py`; `download.py`; `load_demo.py`; `cohort.py`; `features.py`; `run_demo.py`; `analysis_table.py`; `synthetic.py`
- `docs/assignments/` interim tasks to pick from (claimed on GitHub Issues); `docs/briefs/` precise coding briefs
- `tests/` signal and matching tests using synthetic signals (no data needed)

## Data rules
Demo data is open. The credentialed tables (MIMIC-IV-ECG-Ext-ICD, MIMIC-IV) may only be readable by
credentialed members (see docs/DATA_GOVERNANCE.md). Do not commit data (`data/` and `*.csv` are git-ignored),
share it in team channels, or paste it into online AI tools.

## Next
The full-data tables (`machine_measurements`, `ecg_diagnosis`) and their loader exist and wait for credentialed access.
Meanwhile the analysis modules (tabular features, tremor summary, statistics, models, figures) are built on a
synthetic analysis table; pick a task in `docs/assignments/README.md`. Remaining steps and blockers:
`docs/COMPLETION_PLAN.md`.
