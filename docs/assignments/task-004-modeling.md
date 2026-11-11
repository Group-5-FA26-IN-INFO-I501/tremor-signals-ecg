# Task 004: Models and evaluation

| | |
|---|---|
| Claim it | Assign yourself on the GitHub issue "Task 004: Models and evaluation" |
| Brief | `docs/briefs/004-modeling.md` |
| Create | `src/tremor/modeling.py` (nothing else) |
| Tests (do not edit) | `tests/test_modeling.py` |
| Done when | `pytest -q tests/test_modeling.py` shows `10 passed` |
| Try it | `python -m tremor.modeling --synthetic` prints a 4-row results table and writes 3 CSV files to `reports/results/` |
| Branch | `<your-initials>/modeling`, for example `uj/modeling` |
| Target | pull request open by Tuesday, November 24 |
| Depends on | nothing; it runs on the synthetic table, so it does not wait for Task 003 |

## What you are building, in plain terms
This is the heart of the project. It trains two models (logistic regression and gradient boosting) to tell
Parkinson's cases from matched controls, once with the standard ECG measurements only and once with the tremor
features added, and measures how well each one does on patients it has never seen. The comparison answers our main
research question.

It runs on the fake analysis table in `src/tremor/synthetic.py`, which has a built-in tremor difference so you can
see the comparison work. Read `docs/assignments/HOW_TO_WORK_WITH_AN_LLM.md` once before you start, and
`docs/ANALYSIS_TABLE.md` and `docs/MODELING_PLAN.md` for the bigger picture.

## Steps
1. Get ready (replace `xx` with your initials):
   ```bash
   cd ~/tremor-signals-ecg
   source .venv/bin/activate
   export PYTHONPATH=src:tools
   git checkout main
   git pull
   git checkout -b xx/modeling
   pytest -q tests/test_modeling.py           # expect: 1 skipped
   ```
2. Bundle and LLM:
   ```bash
   python tools/llm_bundle.py docs/briefs/004-modeling.md
   ```
   Attach `~/llm_bundles/004-modeling.txt`, prompt from how-to Step 4, file name `src/tremor/modeling.py`.
3. Save as `src/tremor/modeling.py`. Run the tests until they show `10 passed`. The tests take a few seconds
   because they train real (small) models.
4. Try it: `python -m tremor.modeling --synthetic`. You should see four rows (two feature sets times two models).
   On this fake data, `standard_plus_tremor` should have a clearly higher `test_auc` than `standard`, because the
   synthetic data was built that way. That proves the pipeline works; it says nothing about real patients.
5. Checks (how-to Step 7), then upload:
   ```bash
   git add src/tremor/modeling.py
   git commit -m "Add model training and evaluation with grouped splits"
   git push -u origin xx/modeling
   ```
   Pull request title: **"Add model training and evaluation with grouped splits"**, with `Closes #<issue number>`
   in the description.

## Things to understand for the report
Ask your LLM to explain them using your file:
- Why every split is grouped by `match_group`: a patient (and their matched set) must never be in both training
  and test data, or the results look better than they really are (leakage).
- What AUC, sensitivity, specificity and precision mean, and why AUC is the main number.
- Why the imputer and scaler are inside the pipeline (they must learn only from training data).
- What a calibration curve shows.

## Not part of this task
Database work, the statistics tables and the figures are other tasks. If something you need seems missing, ask in
the team channel instead of adding files.
