# Task 003: Tremor summary per ECG

| | |
|---|---|
| Claim it | Assign yourself on the GitHub issue "Task 003: Tremor summary per ECG" |
| Brief | `docs/briefs/003-waveform-summary.md` |
| Create | `src/tremor/waveform_summary.py` (nothing else) |
| Tests (do not edit) | `tests/test_waveform_summary.py` |
| Done when | `pytest -q tests/test_waveform_summary.py` shows `9 passed` |
| Branch | `<your-initials>/waveform-summary`, for example `uj/waveform-summary` |
| Target | pull request open by Tuesday, November 17 |
| Depends on | nothing; start any time |

## What you are building, in plain terms
The project already has code (`src/tremor/features.py`) that looks at each of the 12 ECG leads, removes the
repeating heartbeat, and measures how much leftover signal sits in the 3 to 12 Hz range where Parkinson's tremor
lives. This task combines those 12 per-lead numbers into one set of numbers per ECG (medians across the eight leads
that carry independent information), and records how many leads were usable.

You do not need the credentialed data: the tests use made-up lead values and a synthetic heartbeat. Read
`docs/assignments/HOW_TO_WORK_WITH_AN_LLM.md` once before you start, and `docs/ANALYSIS_TABLE.md` for the columns.

## Steps
1. Get ready (replace `xx` with your initials):
   ```bash
   cd ~/tremor-signals-ecg
   source .venv/bin/activate
   export PYTHONPATH=src:tools
   git checkout main
   git pull
   git checkout -b xx/waveform-summary
   pytest -q tests/test_waveform_summary.py     # expect: 1 skipped
   ```
2. Bundle and LLM:
   ```bash
   python tools/llm_bundle.py docs/briefs/003-waveform-summary.md
   ```
   Attach `~/llm_bundles/003-waveform-summary.txt` with the prompt from how-to Step 4, file name
   `src/tremor/waveform_summary.py`.
3. Save as `src/tremor/waveform_summary.py`. Run the tests until they show `9 passed`. Do not change `features.py`.
4. Checks (how-to Step 7), then upload:
   ```bash
   git add src/tremor/waveform_summary.py
   git commit -m "Add per-ECG tremor summary across independent leads"
   git push -u origin xx/waveform-summary
   ```
   Pull request title: **"Add per-ECG tremor summary across independent leads"**, with `Closes #<issue number>` in
   the description.

## Things to understand for the report
- Why only eight of the twelve leads are used (III, aVR, aVL and aVF are calculated from I and II).
- Why a median instead of a mean (one noisy lead should not dominate).
- Why an ECG with fewer than six usable leads gets no tremor features.

## Not part of this task
Running `features.py` on real waveforms, database work, the statistics tables and the figures are other tasks. If
something you need seems missing, ask in the team channel instead of adding files.
