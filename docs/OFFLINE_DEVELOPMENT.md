# Working Before Credentialed Data

We can make real progress before PhysioNet approves credentialed access. This page explains what we have now, the
pattern that lets code written today run unchanged on the real data, and how to give a task to an LLM safely.

## What the open demo data has and lacks
The open demo datasets (MIMIC-IV clinical demo v2.2 and MIMIC-IV-ECG demo v0.1) cover about 100 patients. They are
enough to exercise the database loading, the cohort code and the waveform feature code end to end. They have few or
no Parkinson's cases, so any number computed on them is never a finding. A human loads them with
`python -m tremor.bootstrap` (see `docs/BOOTSTRAP.md`); coding agents do not run it.

## The main pattern: the synthetic analysis table
All analysis code (statistics, models, figures) works on one table with one row per patient, described in
`docs/ANALYSIS_TABLE.md`. `tremor.synthetic.make_analysis_table()` builds a fake version of that table with exactly
the same columns, and `make_lead_table()` builds fake per-lead tremor values. The IDs are fake, the output is seeded
so it is the same every run, and the fake cases have a built-in tremor effect so a working model can find it. Code
written and tested against the synthetic table runs on the real table once the integration step builds it.

## Acceptance tests
Each coding task has a test file written before the code. It starts with `pytest.importorskip`, so it is skipped
until the module exists and never breaks anyone else's work. When every test in it passes, the task is done. Tests
are never edited to make them pass. `tests/test_stats.py` is a good example. The older pattern, pure functions tested
with small DataFrames built inside the test, is in `tests/test_features.py` and `tests/test_load_full.py`.

## Writing a brief
Copy `docs/briefs/TEMPLATE.md`. State the exact function signatures, column names and their order, units, and edge
cases (missing, constant, all-zero and implausible values). List the acceptance test file under `context:` so the LLM
sees it, along with the modules the code imports. List exactly one file under `writes:`. Write the acceptance test
in the same pull request as the brief.

## Giving a brief to an LLM
`python tools/llm_bundle.py <brief>` packs the brief, `AGENTS.md`, the context files and the acceptance tests into one
text file in `~/llm_bundles/`, outside the repository. Attach it to any chat LLM with the prompt in
`docs/assignments/HOW_TO_WORK_WITH_AN_LLM.md` Step 4. A coding agent that can open the repository can read the brief
directly instead. Neither runs the model's code for you: you save the file and run the tests yourself.

## Ready tasks now
Briefs 001 to 005 and task 006 are listed in `docs/assignments/README.md`; claim one by assigning yourself on its
GitHub issue. The technical lead's list is in `docs/assignments/technical-lead.md`.

## Guardrail
Never paste real MIMIC rows, patient IDs, waveforms, query results, or credentials into a brief, a chat, or anything
an LLM reads (`docs/DATA_GOVERNANCE.md`). Synthetic data and the schema are safe to share.
