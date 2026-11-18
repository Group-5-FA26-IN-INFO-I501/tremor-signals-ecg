# AGENTS.md (read this first, humans and coding agents)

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

## Coding agents
These rules apply to every coding agent and chat tool, whichever model or vendor runs it. This file is the
only place agent rules live. Tool-specific files (for example `CLAUDE.md`) only point here; do not add rules to them.
- Do not read `data/`, `.env` or any `*mysql-password*` file. Add them to your tool's ignore or deny list.
- Do not run any module that downloads data, reads files under `data/` or connects to the database (for example
  `download`, `load_demo`, `load_full`, `bootstrap`, `init_db`, `cohort`, `run_demo`, `dbinfo`). A human runs those
  and shares only aggregate, non-identifying results. `pytest` is fine; tests need no data or database.
- Run `pytest` and read the diff yourself. Do not trust an agent's report that tests pass or files changed.
- Keep personal agent setup (model choice, local configs, scratch tools) out of the repo, for example in
  `.git/info/exclude` or a `*.local.*` file.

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
| Database login, `query()`, troubleshooting | `docs/DB_CONNECTION.md`, `notebooks/01_connect.ipynb` |
| Server setup and data loading | `docs/BOOTSTRAP.md`, `notebooks/00_setup.ipynb` |
| PR checks and branch protection | `docs/PR_REVIEW.md` |
| Interim tasks (pick one, claim it on GitHub Issues) | `docs/assignments/README.md` |
| The analysis table and its synthetic version | `docs/ANALYSIS_TABLE.md`, `src/tremor/analysis_table.py`, `src/tremor/synthetic.py` |
| Git branches, commits, pull requests | `docs/GIT_STRATEGY.md` |
| Steps to finish and blockers | `docs/COMPLETION_PLAN.md` |
| Working before credentialed data | `docs/OFFLINE_DEVELOPMENT.md` |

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
python tools/llm_bundle.py docs/briefs/002-stats.md   # one-file prompt for any chat LLM
```

## Conventions for code changes
- Get connections from `tremor.db` (`get_conn`, `query`). Never write your own `connect(...)` with a password.
- Write table names in SQL as `{placeholders}` (`{ecg_records}`) and pass SQL through `render()`/`query()`. Real names carry a `demo_`/`prod_` prefix in the shared database; use `tbl("cohort", env)` in Python. Never write a bare table name.
- Keep SQL in `sql/` or as named constants at the top of a module, parameterized (`%s`), never f-string values.
- Pure functions for signal and matching code so they can be tested with synthetic signals.
- Add or update a test in `tests/` for every behavior change. Tests must not need network or a database.
- Small PRs, one concern each. Update the relevant doc in `docs/` in the same PR.
- Analysis code (statistics, models, figures) takes the analysis table as input and is tested on
  `tremor.synthetic.make_analysis_table()`.
- Acceptance tests in `tests/` define done for each brief. Never edit a test to make it pass; change the code.

## Status
Waiting for PhysioNet credentialed access. Demo data is loaded in the shared database (`demo_` tables). Interim work
runs on the synthetic analysis table; see `docs/assignments/README.md`.
