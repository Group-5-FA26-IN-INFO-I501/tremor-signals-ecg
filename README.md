# Hidden Tremor Signals in Routine ECGs

Binary classification: Parkinson's disease (ICD-10 G20, ICD-9 332.0) vs matched controls,
using (a) tabular ECG measurements and (b) tremor-band (3 to 12 Hz) features from the waveform.

This scaffold runs on the **open demo data** so the code can be built before PhysioNet
credentialing finishes. Results from the demo are for testing code only.

## Setup
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # edit MySQL credentials
mysql -u root -p < sql/grants.sql   # creates tremor_demo, tremor_prod and users (edit passwords first)
export PYTHONPATH=src
```

## Two databases, one server
| Database | Holds | Who may access |
|---|---|---|
| `tremor_demo` | open demo data (clinical demo v2.2, ECG demo) | whole team |
| `tremor_prod` | full MIMIC-IV-ECG + credentialed Ext-ICD tables | **credentialed members only** |

Both have identical tables (`sql/schema.sql` + `sql/schema_full.sql`), so the same code runs on either:
pass `--env demo|prod` or set `TREMOR_ENV`. `sql/grants.sql` shows separate MySQL users so only
credentialed people can touch `tremor_prod`.

## Run
```bash
python -m tremor.init_db --env both          # create both databases + identical tables
python -m tremor.bootstrap                   # one command: check, init, demo load, cohort, summary (see docs/BOOTSTRAP.md)
python -m tremor.download                    # demo files with SHA256 check
python -m tremor.load_demo                   # demo CSVs -> tremor_demo
python -m tremor.cohort --env demo           # may be empty on the 100-patient demo
python -m tremor.run_demo --env demo --limit 20 --all-ecgs

# Full data (credentialed members; download files into data/mimic-iv-ecg/ and data/ecg-ext-icd/ first)
python -m tremor.load_full --confirm-credentialed     # -> tremor_prod
python -m tremor.cohort --env prod
python -m tremor.run_demo --env prod --limit 200

pytest                                       # offline unit tests
```

## Layout
- `sql/schema.sql` tables (patients, admissions, diagnoses_icd, ecg_records, cohort, tremor_features)
- `src/tremor/db.py` mysql-connector helper; `bootstrap.py`; `download.py`; `load_demo.py`; `cohort.py`; `features.py`; `run_demo.py`
- `tests/` signal and matching tests using synthetic signals (no data needed)

## Data rules
Demo data is open. The credentialed tables (MIMIC-IV-ECG-Ext-ICD, MIMIC-IV) must stay on each
credentialed member's own machine/MySQL. Do not commit data (`data/` and `*.csv` are git-ignored),
share it in team channels, or paste it into online AI tools.

## Next (full data)
Add `machine_measurements` and `ecg_diagnosis` tables (split the Ext-ICD diagnosis lists, one code per row),
point `cohort.py` at `ecg_diagnosis`, then train logistic regression / gradient boosting with
patient-level held-out evaluation, comparing tabular-only vs tabular + waveform features.
