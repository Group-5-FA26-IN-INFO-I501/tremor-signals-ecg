# Task 005: Figure functions

| | |
|---|---|
| Claim it | Assign yourself on the GitHub issue "Task 005: Figure functions" |
| Brief | `docs/briefs/005-plots.md` |
| Create | `src/tremor/plots.py` (nothing else) |
| Tests (do not edit) | `tests/test_plots.py` |
| Done when | `pytest -q tests/test_plots.py` shows `10 passed` |
| Try it | `python -m tremor.plots --synthetic` writes PNG files to `reports/figures/` |
| Branch | `<your-initials>/plots`, for example `oo/plots` |
| Target | pull request open by Tuesday, November 17 |
| Depends on | nothing; the ROC and calibration figures are skipped with a message until Task 004 merges |

## What you are building, in plain terms
The final report and presentation need five figures: a flow diagram showing how many ECGs were kept or excluded at
each step, boxplots comparing key measurements between Parkinson's patients and controls, a heatmap showing the
tremor signal across the twelve ECG leads, ROC curves comparing the models, and calibration curves. This task writes
one function per figure, so that when the real results exist, each figure is one command away.

It runs on the fake analysis table in `src/tremor/synthetic.py`. Read `docs/assignments/HOW_TO_WORK_WITH_AN_LLM.md`
once before you start, and `docs/ANALYSIS_TABLE.md` to see the table your figures are drawn from.

## Steps
1. Get ready (replace `xx` with your initials):
   ```bash
   cd ~/tremor-signals-ecg
   source .venv/bin/activate
   export PYTHONPATH=src:tools
   git checkout main
   git pull
   pip install -r requirements.txt            # adds matplotlib if your setup predates it
   git checkout -b xx/plots
   pytest -q tests/test_plots.py              # expect: 1 skipped
   ```
2. Bundle and LLM:
   ```bash
   python tools/llm_bundle.py docs/briefs/005-plots.md
   ```
   Attach `~/llm_bundles/005-plots.txt` with the prompt from how-to Step 4, file name `src/tremor/plots.py`.
3. Save as `src/tremor/plots.py`. Run the tests until they show `10 passed`.
4. Try it: `python -m tremor.plots --synthetic`. Open the PNG files in `reports/figures/` from the JupyterLab file
   browser and look at each one. Check that they are readable in black and white (the case and control boxes
   differ by hatching, not only by color). These figures show FAKE data and are ignored by git.
5. Checks (how-to Step 7), then upload:
   ```bash
   git add src/tremor/plots.py
   git commit -m "Add report figure functions"
   git push -u origin xx/plots
   ```
   Pull request title: **"Add report figure functions"**, with `Closes #<issue number>` in the description.

If you want a figure to look different (colors, sizes, labels), make the change with your LLM after the tests pass,
and keep the tests passing. Do not change the test file.

## Not part of this task
Database work, the cohort, the statistics and the models are other tasks. If something you need seems missing, ask
in the team channel instead of adding files.
