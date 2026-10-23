# Tasks and Ownership

Owner names are placeholders. Update status as work moves.

| # | Task | Suggested role | Status | Depends on |
|---|---|---|---|---|
| 1 | Complete PhysioNet credentialing + CITI training | everyone | open | none |
| 2 | Set up local MySQL and run demo pipeline end to end | technical lead | open | none |
| 3 | Verify `record_list.csv` columns and fix loader if needed | technical lead | open | 2 |
| 4 | Literature review: ECG and Parkinson's, tremor frequency, autonomic findings | clinical members | open | none |
| 5 | Confirm ICD code lists and exclusion rules (clinical review) | pharmacy, dentistry, biology | open | 4 |
| 6 | Run `python -m tremor.bootstrap`, download the credentialed files, then `--prod --confirm-credentialed` (see `docs/BOOTSTRAP.md`); check Ext-ICD list-cell format against `parse_code_list` | technical lead | blocked by 1 | 1 |
| 7 | Add pacemaker and missing-lead exclusions to cohort | technical member | open | 5, 6 |
| 8 | Tabular feature builder (`tabular.py`); `tabular.py` written and unit tested (brief `docs/briefs/001-tabular.md`); still to do: verify `UNIT_MS`, run `load_tabular` against prod | technical member | in progress | 6 |
| 9 | Train/evaluate models (`train.py`, `evaluate.py`) | technical lead | open | 7, 8 |
| 10 | Table 1 (cohort characteristics) and CONSORT-style flow; `summary.py` (`table1`, `flow_table`) written and unit tested; still to do: feed it the real cohort and the step counts from `cohort.py` | health science | in progress | 7 |
| 11 | Results interpretation, limitations, ethics section | all | open | 9 |
| 12 | Final slides and report assembly | all | open | 11 |
| 13 | Shared database: demo and prod are separated by table prefix (done in code). Confirm with the instructor or admin who can read the `prod_*` tables and ask for table-level grants for credentialed accounts before loading credentialed data | technical lead | open | none |

## Definition of done (any task)
Code merged with tests, docs updated, no data in the repo, reviewer approved.
