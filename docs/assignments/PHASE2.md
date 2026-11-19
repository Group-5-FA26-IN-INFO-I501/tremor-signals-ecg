# Phase 2: Build the Real Dataset and Run the Analysis

The credentialed data is here. All Phase 2 work is on the repository's **Issues** tab. Nobody is pre-assigned:
pick any open issue whose blockers are closed, assign yourself, and follow it. Each issue says exactly what to do,
which tools to use, which files to touch, the checks to run with their expected output, and how to open the pull
request.

## The three milestones

| Milestone | Target | What happens |
|---|---|---|
| Phase 2A: Build and refine the dataset | Sun Nov 22 | Modules M01 to M09 (from the briefs, synthetic data only) and data pipeline D01 to D06 (real data). |
| Phase 2B: Analysis on real data | Sun Nov 29 (Thanksgiving Thu Nov 26) | Analysis runs R01 to R04: run finished code on the real table and write up the results. |
| Phase 2C: Write-up | Sat Dec 5 | Writing W01 to W04: report, slides, rehearsal, runbook. W01 can start now. |

Dates are targets; Braxton adjusts the milestones if something slips.

## How to pick an issue

1. Open the **Issues** tab. Filter by label: `level: starter` is a good first pick; `type: module` issues need no
   real data at all.
2. Open the issue and read **Before you start**. Every issue listed under "Blocked by" must be closed.
3. Assign yourself (right sidebar, Assignees) and comment "Taking this". One person per issue. If someone is already
   assigned, pick another one.
4. Follow the issue top to bottom. If you stop partway, unassign yourself and comment how far you got.

## Labels

| Label | Meaning |
|---|---|
| `type: module` | Build a module from a brief; acceptance tests already written; synthetic data only. An LLM can write most of it. |
| `type: data-pipeline` | Load, refine or assemble the real dataset. Code is offline-tested; the real-data run is on the JupyterHub. |
| `type: analysis-run` | Run finished code on the real table, check the outputs, write up results. No code changes, no pull request. |
| `type: writing` | Report, slides, runbook. |
| `level: starter` / `intermediate` / `advanced` | How much Python, statistics or database judgment it needs. |
| `real-data` | Touches credentialed data: the real-data rules below apply. |

## Every issue has the same sections

What and why; Before you start (blockers, claiming, branch); Real-data rules (when they apply); Tools; Files (what
to create or change, what not to touch); Steps; Checks (each command with its expected output); Expected results;
Done when; Open a pull request (or Closing this issue); Instructions for a coding agent.

## Pull requests: how every change reaches `main`

Every issue that changes code ends with an **Open a pull request** section. People and coding agents follow it
word for word:

1. Work on your own branch: `<initials>/<issue number>-<short name>` (agents use `agent/` instead of initials).
2. Stage only the files the issue lists and check `git status`.
3. Commit with the message the issue gives. No AI attribution lines (no Co-Authored-By, no "Generated with").
4. Write the description to a file outside the repository, starting with `Closes #<issue number>`, with the last
   line of each check and the data-safety boxes.
5. `gh pr create --draft --base main --title "..." --body-file ~/pr_<number>.md` (or the GitHub page: **Create
   draft pull request**).
6. When the **pr-check** status is green, mark it **Ready for review**.
7. **Never merge your own pull request.** Braxton reviews every one and merges it (Squash and merge). The issue
   closes itself when the pull request is merged.

The checks never print data, so their output is safe to paste. `tools/check_outputs.py` checks output files
(columns, ranges, intervals, suppression) and prints only file and column names.

## Running on real data (after issue D06 is merged)
Every analysis runs through one command on the JupyterHub, with your own MySQL login:
```bash
cd ~/tremor-signals-ecg && source .venv/bin/activate && export PYTHONPATH=src:tools
git checkout main && git pull
python -m tremor.run_analysis --env prod --part stats        # or quality, effects, models, checks, figures, all
python tools/check_outputs.py --root reports/real --part stats
```
Results go to `reports/real/` in your own copy on the server. `reports/` is ignored by git and blocked by the
pull request check.

## Tools (use exactly these)

| Tool | Use it for |
|---|---|
| **pandas** | Loading, filtering, joining and summarizing tables; group-by counts; writing CSV files |
| **numpy** | Array math, missing values (NaN), random resampling for bootstrap intervals |
| **scipy** (`scipy.stats`, `scipy.signal`) | Statistical tests (Mann-Whitney U, chi-square, Fisher's exact, Benjamini-Hochberg); filtering and spectra |
| **matplotlib** | Every figure, built with `matplotlib.figure.Figure` (not `pyplot`) |
| **scikit-learn** | The two models, grouped splits, AUC, ROC and calibration curves, permutation importance |
| **MySQL** via `tremor.db` | All database access (`query`, `get_conn`), with `{table}` placeholders |

No other libraries without asking Braxton first.

## Real-data rules (read these twice)
1. **Never give real-data output to a chat LLM or online agent.** That includes tables, numbers, figures,
   screenshots, and error messages from real-data runs (errors can contain data values). PhysioNet's data use
   agreement prohibits sharing credentialed data with third-party services unless they have verified zero
   retention, no training and no human review; a locally run model (such as the team's Qwen) is the recommended
   option. Chat LLMs and coding agents only ever see briefs, code, and synthetic data.
2. **To get help interpreting a result**, run the synthetic version of the same output (for example
   `python -m tremor.stats --synthetic`), which has exactly the same shape, and ask your LLM about that one.
3. **If a real-data run fails**, do not paste the error anywhere. Run the same module with `--synthetic`. If that
   works, comment on the issue with only the command you ran, and tag Braxton.
4. **Small counts are suppressed.** Every table `run_analysis` writes replaces counts from 1 to 10 with "<11".
   Never type an unsuppressed small count into an issue, the report, or the slides.
5. **Aggregate results only** in issues, the report and slides: counts, medians, percentages, AUCs, intervals.
   Never a row, an ID, a date, or a single patient's ECG.
6. Synthetic and demo numbers are never findings.

## Definition of done for Phase 2
Every issue is closed: modules merged with their acceptance tests passing; the real analysis table built;
`run_analysis --part all` passes `check_outputs --part all` on the real data; the report has results, figures and
tables built from it; the slides are rehearsed; and `v1.0` is tagged.

The interim task cards in this folder (`task-001` to `task-006`, `technical-lead.md`) and `README.md` stay as
history. Phase 2 issues M01 to M05 replace interim tasks 001 to 005, and W01 replaces task 006.
