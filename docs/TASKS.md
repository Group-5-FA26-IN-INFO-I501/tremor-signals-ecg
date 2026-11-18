# Tasks and Ownership

From Phase 2 on, GitHub issues are the task tracker (milestones Phase 2A to 2C, labels by type and level; see
`docs/assignments/PHASE2.md`). This file keeps the history.

Owner names are placeholders. Update status as work moves. Tasks 14 to 19 are claimed by assigning yourself on their
GitHub issue (see `docs/assignments/README.md`); the issue assignee is the owner.

| # | Task | Suggested role | Status | Depends on |
|---|---|---|---|---|
| 1 | Complete PhysioNet credentialing + CITI training | everyone | open | none |
| 2 | Set up local MySQL and run demo pipeline end to end | technical lead | open | none |
| 3 | Verify `record_list.csv` columns and fix loader if needed | technical lead | open | 2 |
| 4 | Literature review: ECG and Parkinson's, tremor frequency, autonomic findings; background references are collected under row 19 (#19) | clinical members | open | none |
| 5 | Confirm ICD code lists and exclusion rules (clinical review) | pharmacy, dentistry, biology | open | 4 |
| 6 | Run `python -m tremor.bootstrap`, download the credentialed files, then `--prod --confirm-credentialed` (see `docs/BOOTSTRAP.md`); check Ext-ICD list-cell format against `parse_code_list` | technical lead | blocked by 1 | 1 |
| 7 | Add pacemaker and missing-lead exclusions to cohort | technical member | open | 5, 6 |
| 8 | Tabular feature builder (`tabular.py`); `tabular.py` written and unit tested (brief `docs/briefs/001-tabular.md`); still to do: verify `UNIT_MS`, run `load_tabular` against prod | technical member | superseded by briefs 001 to 005 | 6 |
| 9 | Train/evaluate models (`train.py`, `evaluate.py`) | technical lead | superseded by briefs 001 to 005 | 7, 8 |
| 10 | Table 1 (cohort characteristics) and CONSORT-style flow on real data; the code is rows 15 (`stats.py`) and 18 (`plots.py`), this row fills in the real counts | health science | open | 7, 15, 18 |
| 11 | Results interpretation, limitations, ethics section | all | open | 9 |
| 12 | Final slides and report assembly, starting from the scaffold and outline in row 19 | all | open | 11, 19 |
| 13 | Shared database: demo and prod are separated by table prefix (done in code). Confirm with the instructor or admin who can read the `prod_*` tables and ask for table-level grants for credentialed accounts before loading credentialed data | technical lead | open | none |
| 14 | Tabular features and report flags (`docs/briefs/001-tabular.md`, task card 001) | anyone: claim the GitHub issue | open | none |
| 15 | Case versus control statistics (`docs/briefs/002-stats.md`, task card 002) | anyone: claim the GitHub issue | open | none |
| 16 | Tremor summary per ECG (`docs/briefs/003-waveform-summary.md`, task card 003) | anyone: claim the GitHub issue | open | none |
| 17 | Models and evaluation (`docs/briefs/004-modeling.md`, task card 004) | anyone: claim the GitHub issue | open | none |
| 18 | Figure functions (`docs/briefs/005-plots.md`, task card 005) | anyone: claim the GitHub issue | open | none |
| 19 | Report scaffold, literature, slide outline (task card 006) | anyone: claim the GitHub issue | open | none |
| 20 | Integration: build the real analysis table (`build_table.py`) | Braxton Phillips | open | 14, 16, access |

## Definition of done (any task)
Code merged with tests, docs updated, no data in the repo, reviewer approved.
