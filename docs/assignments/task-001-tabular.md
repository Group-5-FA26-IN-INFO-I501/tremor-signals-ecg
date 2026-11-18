# Task 001: ECG features and report flags

| | |
|---|---|
| Claim it | Assign yourself on the GitHub issue "Task 001: ECG features and report flags" |
| Brief | `docs/briefs/001-tabular.md` |
| Create | `src/tremor/tabular.py` (nothing else) |
| Tests (do not edit) | `tests/test_tabular.py` |
| Done when | `pytest -q tests/test_tabular.py` shows `10 passed` |
| Branch | `<your-initials>/tabular`, for example `jm/tabular` |
| Target | pull request open by Tuesday, November 17 |
| Depends on | nothing; start any time |

## What you are building, in plain terms
Every ECG in MIMIC comes with numbers the ECG machine measured (timings of the heartbeat waves and the electrical
axes) and a short automated text report. This task turns those raw numbers into clean, standard ECG measurements
(heart rate, PR, QRS, QT, QTc) and turns the report text into yes/no flags such as "pacemaker".

You do not need the credentialed data: the tests use small made-up rows. When the real data arrives, the same code
runs on it unchanged. Read `docs/assignments/HOW_TO_WORK_WITH_AN_LLM.md` once before you start, and
`docs/ANALYSIS_TABLE.md` to see the table your code feeds.

## Steps
1. Get ready (replace `xx` with your initials):
   ```bash
   cd ~/tremor-signals-ecg
   source .venv/bin/activate
   export PYTHONPATH=src:tools
   git checkout main
   git pull
   git checkout -b xx/tabular
   pytest -q tests/test_tabular.py        # expect: 1 skipped
   ```
2. Make the bundle and give it to your LLM:
   ```bash
   python tools/llm_bundle.py docs/briefs/001-tabular.md
   ```
   Attach `~/llm_bundles/001-tabular.txt` to your LLM with the prompt from Step 4 of the how-to guide, using the
   file name `src/tremor/tabular.py`.
3. Save the reply as `src/tremor/tabular.py` (exact folder and name).
4. Run `pytest -q tests/test_tabular.py`. Repeat the fix loop (how-to Step 6) until it shows `10 passed`.
5. Run the checks (how-to Step 7), with `src/tremor/tabular.py` in the em dash check.
6. Upload:
   ```bash
   git add src/tremor/tabular.py
   git commit -m "Add tabular ECG features and report flags"
   git push -u origin xx/tabular
   ```
   Open the link it prints and create the pull request titled **"Add tabular ECG features and report flags"**.
   Write `Closes #<issue number>` in the description so the issue closes when it merges.

## Things to understand for the report
Ask your LLM to explain them using your file:
- Why impossible values (for example a QRS of 400 ms, or a placeholder 29999) become missing instead of errors.
- What Bazett's QTc correction does and why QT is corrected for heart rate.
- Why the report flags are "automated reads" and not diagnoses.
- The open question in `UNIT_MS`: whether MIMIC stores the timings in milliseconds or in samples. The technical
  lead is checking this. Your code only needs that one constant changed if the answer is "samples".

## Not part of this task
Database loading, the cohort, the models and the figures are other tasks. If something you need seems missing,
ask in the team channel instead of adding files.
