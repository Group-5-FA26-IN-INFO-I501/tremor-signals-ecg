# Technical lead checklist (Braxton Phillips)

**Stream:** data layer, repository, integration, and review.

Tasks 001 to 006 build against the synthetic analysis table, so none of them waits on me or on PhysioNet. These items
are not up for claiming; they stay with the technical lead.
My job is to keep them unblocked, settle the open data questions, and have the integration ready so that the day
access is approved, the real analysis table can be built and fed to their finished code.

## 1. Unblock the team (this week)
- [ ] Merge the interim-plan pull request (assignments, briefs, acceptance tests, synthetic table, `llm_bundle.py`).
- [ ] Give each teammate Write access to the repository through an org team (not Admin).
- [ ] Confirm each of them completed `HOW_TO_WORK_WITH_AN_LLM.md` Step 1 and sees `pytest -q` with no failures.
- [ ] Open one GitHub issue per task card (001 to 006), titled as in each card, so teammates can assign themselves.
- [ ] Post the team message pointing to `docs/assignments/README.md`.

## 2. Settle the interval unit (blocks trusting the Task 001 features)
- [ ] From the MIMIC-IV-ECG documentation, confirm whether `p_onset`, `p_end`, `qrs_onset`, `qrs_end`, `t_end` and
      `rr_interval` in `machine_measurements` are milliseconds or sample numbers at 500 Hz.
- [ ] Record the answer and the source in `docs/DATA_DICTIONARY.md`. If they are samples, change `UNIT_MS` to 2.0 in
      `tabular.py` after Task 001 merges (one-line change, with a test update by me).

## 3. Cohort readiness (synthetic tests only until access)
- [ ] Add edge-case tests for `cohort.match_controls`: no cases, one case, a case with no eligible controls, fewer
      controls than the ratio, ties in age.
- [ ] Plan the pacemaker exclusion: after `tabular.flag_reports` merges, exclude ECGs with `flag_pacemaker` before
      matching, and record the excluded count for the cohort flow figure.
- [ ] Keep a running list of cohort step counts (for `plots.plot_cohort_flow`): all ECGs, ED or hospital ECGs,
      exclusions, one ECG per patient, matched cohort.

## 4. Integration (write once Tasks 001 and 003 are merged)
- [ ] `src/tremor/build_table.py` with `build_analysis_table(conn, env) -> DataFrame`:
      cohort rows, `tabular.load_tabular`, `derive_features`, `flag_reports`, `assemble`, then read the per-lead
      `tremor_features` rows, `waveform_summary.summarize_leads`, left-join on `study_id`, and
      `validate_analysis_table`. Test it with a fake connection or synthetic frames.
- [ ] Replace the "Only --synthetic is available" branch in `stats.main`, `modeling.main` and `plots.main` with an
      `--env prod` path that builds the real table. Outputs go to the git-ignored `reports/` folders only.
- [ ] Waveform features at scale: streaming thousands of records from PhysioNet one by one is slow. Plan to
      download only the cohort's WFDB records (a file list from the cohort table) to the server, then run
      `run_demo.py` against the local copy.

## 5. Data access and governance
- [ ] Ask the instructor or ML server admin for table-level grants so only credentialed accounts can read the
      `prod_*` tables in `I501_Fall2026_rshirad_group05_db` (see `docs/DATA_GOVERNANCE.md`, `sql/grants.sql`).
- [ ] When access arrives: list the distinct report statements that contain the flag words (statement text and
      counts only, no IDs) and adjust `REPORT_FLAGS` include and exclude phrases if needed.

## 6. Review
- [ ] Review each pull request: tests pass on GitHub, only the expected file changed, no data, no em dashes, the code
      matches the brief. Merge with Squash and merge.
- [ ] If a teammate is stuck after three LLM rounds, pair with them or tighten the brief rather than writing it for them.
