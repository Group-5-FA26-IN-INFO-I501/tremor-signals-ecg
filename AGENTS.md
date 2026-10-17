# AGENTS.md (read this first, humans and LLMs)

Project: **Hidden Tremor Signals in Routine ECGs**. Binary classification of Parkinson's disease
(ICD-10 G20, ICD-9 332.0) vs matched controls using tabular ECG measurements and waveform tremor
features (3 to 12 Hz). Course group project, MS Health Informatics, IU Indianapolis.

## Hard rules (do not break these)
1. **Never ask the user to paste real MIMIC data into a chat.** No rows, no patient IDs, no
   waveforms, no screenshots of query results from credentialed tables. See `docs/DATA_GOVERNANCE.md`.
   Work from the schema, column names, and the synthetic examples in `docs/DATA_DICTIONARY.md`.
2. Never commit data, `.env`, credentials (including `*mysql-password*` files), or files under `data/`. Never open, print or paste a credentials file.
3. Do not invent clinical claims. This is a research exercise, not a diagnostic tool.
4. Split train/test by **patient**, never by ECG row. One ECG per patient in the cohort.
5. No em dashes in prose or comments (team style).

## Stack
Python 3.11+, MySQL 8, `mysql-connector-python`, pandas, numpy, scipy, wfdb, scikit-learn, pytest.

## Where things are
| Need | Look at |
|---|---|
| Module layout and data flow | `docs/ARCHITECTURE.md` |
| End-to-end pipeline diagram | `docs/WORKFLOW.md` |
| Table and column meanings | `docs/DATA_DICTIONARY.md` |
| Case/control rules | `docs/COHORT_DEFINITION.md` |
| Features, models, metrics | `docs/MODELING_PLAN.md` |
| Data use rules | `docs/DATA_GOVERNANCE.md` |
| Git and review workflow | `docs/CONTRIBUTING.md` |
| Plain-language terms | `docs/GLOSSARY.md` |
| Who does what, what is open | `docs/TASKS.md` |
| Offloading coding tasks to the local model | `docs/QWEN_TASKS.md`, `docs/briefs/` |
| Database login, `query()`, troubleshooting | `docs/DB_CONNECTION.md`, `notebooks/01_connect.ipynb` |
| Server setup and data loading | `docs/BOOTSTRAP.md`, `notebooks/00_setup.ipynb` |
| PR checks, branch protection, local reviewer | `docs/PR_REVIEW.md`, `tools/pr_review/README.md` |

## Commands
```bash
export PYTHONPATH=src
pytest                                  # offline tests, no data needed
python -m tremor.dbinfo                 # connection diagnosis, safe to share
python -m tremor.bootstrap              # automated setup, see docs/BOOTSTRAP.md
python -m tremor.download               # demo data (needs internet)
python -m tremor.load_demo              # schema + CSVs into MySQL
python -m tremor.cohort                 # build cohort table
python -m tremor.run_demo --limit 20 --all-ecgs
```

## Conventions for code changes
- Get connections from `tremor.db` (`get_conn`, `query`). Never write your own `connect(...)` with a password.
- Write table names in SQL as `{placeholders}` (`{ecg_records}`) and pass SQL through `render()`/`query()`. Real names carry a `demo_`/`prod_` prefix in the shared database; use `tbl("cohort", env)` in Python. Never write a bare table name.
- Keep SQL in `sql/` or as named constants at the top of a module, parameterized (`%s`), never f-string values.
- Pure functions for signal and matching code so they can be tested with synthetic signals.
- Add or update a test in `tests/` for every behavior change. Tests must not need network or a database.
- Small PRs, one concern each. Update the relevant doc in `docs/` in the same PR.

## Status
Demo scaffold works offline-tested only. Environments: demo (open) and prod (credentialed). The course hub gives one shared database, so tables are prefixed `demo_` / `prod_` (see `docs/DB_CONNECTION.md`). The 100-patient clinical demo likely has few or no
Parkinson's cases, so demo results are not meaningful. Full-data work (Ext-ICD, machine measurements,
classifiers) is not built yet; see `docs/TASKS.md`.
