# Interim Tasks (while we wait for PhysioNet approval)

> **Phase 2 has started: the credentialed data is approved.** All new work is on the GitHub Issues tab as
> Phase 2 issues (M01 to M09, D01 to D06, R01 to R04, W01 to W04). Pick any open issue whose blockers are closed and
> assign yourself. `PHASE2.md` explains how to pick an issue, how to open a pull request, the tools, and the
> real-data rules. The task cards below are the interim tasks; Phase 2 issues M01 to M05 and W01 replace them.

We have all finished our training and are waiting for PhysioNet to approve access to the credentialed dataset. We do
not need to wait to build the analysis. Every coding task below runs on a **fake (synthetic) analysis table** with
exactly the same columns as the real one, so the code we write now will run on the real data unchanged.

**Nobody is assigned a task. You pick one.** Start with `HOW_TO_WORK_WITH_AN_LLM.md`, then choose a task below.

## How to pick a task
1. Open the repository on GitHub and go to **Issues**. There is one issue per task, titled like the cards below.
2. Pick an issue with no assignee. On the right, under **Assignees**, click **assign yourself**. That is your claim:
   everyone can see who took what, and you do not need a pull request to claim it.
3. Open the matching task card in this folder and follow it. Use your own initials in the branch name.
4. In your pull request description write `Closes #<issue number>`. The issue closes by itself when the pull request
   is merged.
5. If you can no longer do a task, unassign yourself and say so in the team channel, so someone else can take it.

Take one task at a time. When your pull request is open, you can claim another. If two people want the same task,
the first assignee keeps it; the other picks a different one or offers to pair.

## Tasks

| Task | Card | Brief | You create | Done when | Target |
|---|---|---|---|---|---|
| 001 ECG features and report flags | `task-001-tabular.md` | `docs/briefs/001-tabular.md` | `src/tremor/tabular.py` | `tests/test_tabular.py`: 10 passed | Nov 17 |
| 002 Case versus control statistics | `task-002-stats.md` | `docs/briefs/002-stats.md` | `src/tremor/stats.py` | `tests/test_stats.py`: 12 passed | Nov 24 |
| 003 Tremor summary per ECG | `task-003-waveform-summary.md` | `docs/briefs/003-waveform-summary.md` | `src/tremor/waveform_summary.py` | `tests/test_waveform_summary.py`: 9 passed | Nov 17 |
| 004 Models and evaluation | `task-004-modeling.md` | `docs/briefs/004-modeling.md` | `src/tremor/modeling.py` | `tests/test_modeling.py`: 10 passed | Nov 24 |
| 005 Figure functions | `task-005-plots.md` | `docs/briefs/005-plots.md` | `src/tremor/plots.py` | `tests/test_plots.py`: 10 passed | Nov 17 |
| 006 Report scaffold, literature, slides | `task-006-report-and-slides.md` | none (writing) | sections in the shared report | drafted | Nov 24 |

The technical lead's own work (data questions, integration, review) is in `technical-lead.md` and is not up for
claiming.

## How the pieces fit
```
   synthetic.py (fake table, available now)          real database (after approval)
                 \                                      /
                  \     build_table.py (technical lead)/
                   v                v                 v
             the ANALYSIS TABLE: one row per patient (docs/ANALYSIS_TABLE.md)
                  ^ built from                      | used by
     tabular.py (001)                          stats.py (002)
     waveform_summary.py (003)                 modeling.py (004)
                                               plots.py (005)
```
Nobody blocks anybody: every task can start today, in any order.

## Why the tests matter
Each test file was written before the code and checks the exact behavior the brief describes. "All tests pass" is
the objective definition of done, which means you can tell your work is finished without being a programmer. The
tests are skipped until your file exists, so they never break anyone else's work. Never edit a test to make it pass.

## Ground rules
- One task per branch and per pull request. Create only the file your task lists.
- No real patient data, credentials or query results in code, commits, chats or LLMs. Ever.
- Run `pytest -q` before every pull request: no "failed" allowed.
- Braxton reviews and merges every pull request.
- Synthetic numbers are fake. They prove the code works; they are never findings.
