# Hidden Tremor Signals in Routine ECGs

Binary classification: Parkinson's disease (ICD-10 G20, ICD-9 332.0) vs matched controls,
using (a) tabular ECG measurements and (b) tremor-band (3 to 12 Hz) features from the waveform.

Phase 2 is complete on the credentialed data: the real analysis table is built and validated, and
`python3 -m tremor.run_analysis --env prod --part all` produces every analysis table, result and figure.
`docs/RUNBOOK.md` gives the exact order from an empty server to those outputs. The open demo data still
works for testing code without credentials; demo results are never findings.

## Setup
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=src
# Database login: on the course Jupyter hub, keep your class credentials file (e.g. braxphil-mysql-password)
# in your home folder and it is found automatically. Elsewhere: cp .env.example .env and fill it in.
# On the hub, also set the shared group database in .env (two lines, see docs/DB_CONNECTION.md).
# Details: docs/DB_CONNECTION.md. Check it with:  python3 -m tremor.dbinfo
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
The exact order, with the expected output line and duration of each step, is in `docs/RUNBOOK.md`.
Short version (credentialed members, on the JupyterHub):
```bash
export PYTHONPATH=src
python3 -m tremor.bootstrap --steps check init summary --env both  # check login, create tables
python3 -m tremor.bootstrap --steps prod summary --env prod --confirm-credentialed  # load prod tables
python3 -m tremor.cohort --env prod                                # matched cohort
# download the cohort waveforms (RUNBOOK step 4), then:
python3 -m tremor.run_demo --env prod --local-dir data/mimic-iv-ecg --limit 100000
python3 -m tremor.build_table --env prod                           # one row per patient
python3 -m tremor.run_analysis --env prod --part all               # all analysis outputs
python3 tools/check_outputs.py --root reports/real --part all      # output contract check

# Open demo data (no credentials)
python3 -m tremor.bootstrap
python3 -m tremor.run_demo --env demo --limit 20 --all-ecgs

pytest                                       # offline unit tests
```

## Layout
- `sql/schema.sql` tables (patients, admissions, diagnoses_icd, ecg_records, cohort, tremor_features)
- `src/tremor/` pipeline and analysis modules: database (`db.py`, `bootstrap.py`, `dbinfo.py`), loading (`download.py`, `load_demo.py`, `load_full.py`), cohort (`cohort.py`), waveforms (`features.py`, `run_demo.py`, `waveform_summary.py`), analysis table (`tabular.py`, `build_table.py`, `analysis_table.py`), analysis (`quality.py`, `stats.py`, `effect_sizes.py`, `distribution.py`, `modeling.py`, `model_checks.py`, `plots.py`, `run_analysis.py`), and `synthetic.py` for offline tests
- `docs/RUNBOOK.md` exact run order from an empty server to the final outputs; `docs/assignments/` interim tasks (history); `docs/briefs/` coding briefs
- `tests/` signal and matching tests using synthetic signals (no data needed)

## Data rules
Demo data is open. The credentialed tables (MIMIC-IV-ECG-Ext-ICD, MIMIC-IV) may only be readable by
credentialed members (see docs/DATA_GOVERNANCE.md). Do not commit data (`data/` and `*.csv` are git-ignored),
share it in team channels, or paste it into online AI tools.

## Reproducing the results
Follow `docs/RUNBOOK.md` from an empty server. `run_analysis --part all` writes the tables, model results and
figures under `reports/real/` (git-ignored), and `tools/check_outputs.py --part all` checks their shape without
printing any values. Phase 2 status is in `docs/assignments/PHASE2.md`; open work stays on the GitHub Issues tab.
