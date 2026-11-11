# Task 002: Case versus control statistics

| | |
|---|---|
| Claim it | Assign yourself on the GitHub issue "Task 002: Case versus control statistics" |
| Brief | `docs/briefs/002-stats.md` |
| Create | `src/tremor/stats.py` (nothing else) |
| Tests (do not edit) | `tests/test_stats.py` |
| Done when | `pytest -q tests/test_stats.py` shows `12 passed` |
| Try it | `python -m tremor.stats --synthetic` writes four CSV files to `reports/tables/` |
| Branch | `<your-initials>/stats`, for example `jm/stats` |
| Target | pull request open by Tuesday, November 24 |
| Depends on | nothing; it runs on the synthetic table, so it does not wait for Task 001 |

## What you are building, in plain terms
This task produces the tables that compare Parkinson's patients with their matched controls: medians, percentages,
and the statistical tests (Mann-Whitney U, chi-square or Fisher) with a correction for testing many variables at
once. These tables become the "Table 1" and comparison tables of the final report.

It runs on the fake analysis table in `src/tremor/synthetic.py`. Read `docs/assignments/HOW_TO_WORK_WITH_AN_LLM.md`
once before you start, and `docs/ANALYSIS_TABLE.md` for the columns.

## Steps
1. Get ready (replace `xx` with your initials):
   ```bash
   cd ~/tremor-signals-ecg
   source .venv/bin/activate
   export PYTHONPATH=src:tools
   git checkout main
   git pull
   git checkout -b xx/stats
   pytest -q tests/test_stats.py          # expect: 1 skipped
   ```
2. Bundle and LLM:
   ```bash
   python tools/llm_bundle.py docs/briefs/002-stats.md
   ```
   Attach `~/llm_bundles/002-stats.txt`, prompt from how-to Step 4, file name `src/tremor/stats.py`.
3. Save as `src/tremor/stats.py`. Run `pytest -q tests/test_stats.py` until it shows `12 passed`.
4. Try it: `python -m tremor.stats --synthetic`. It should print four "wrote reports/tables/..." lines. Open
   `reports/tables/compare_continuous.csv` in JupyterLab to see what the table looks like. These numbers are FAKE;
   the files are ignored by git and never uploaded.
5. Checks (how-to Step 7), then upload:
   ```bash
   git add src/tremor/stats.py
   git commit -m "Add case versus control statistics module"
   git push -u origin xx/stats
   ```
   Pull request title: **"Add case versus control statistics module"**, with `Closes #<issue number>` in the
   description.

## Things to understand for the report
- Why Mann-Whitney U (no assumption of a bell-shaped distribution) instead of a t-test.
- When Fisher's exact test replaces chi-square (small expected counts).
- What the Benjamini-Hochberg adjustment does and why it matters when comparing about twenty variables.
- What the rank-biserial effect size and the odds ratio mean in words.

## Not part of this task
Database work, the cohort, the models and the figures are other tasks. If something you need seems missing, ask in
the team channel instead of adding files.
