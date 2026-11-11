# Completion Plan

The steps to finish the project, matched to the proposal's eight-week timeline, and the blockers that could stall
them. Weeks 1 and 2 are access and setup, weeks 3 and 4 cohort and features, weeks 5 and 6 analysis and models,
weeks 7 and 8 figures and report. The interim tasks (`docs/assignments/README.md`) let weeks 3 to 8 start on
synthetic data before access arrives, so access delays only the real-data steps.

```mermaid
flowchart TD
    S1["PhysioNet training - done"] --> S3["Credentialed access approved"]
    S2["GitHub and demo database - done"] --> S4["Interim modules on synthetic data"]
    S4 --> S4a["Tabular features"]
    S4 --> S4b["Statistics"]
    S4 --> S4c["Waveform summary"]
    S4 --> S4d["Modeling"]
    S4 --> S4e["Plots"]
    S3 --> S5["Credentialed data loaded"]
    S5 --> S6["Cohort build"]
    S6 --> S7["Waveform features on cohort ECGs"]
    S4a --> S8["Build the real analysis table"]
    S4c --> S8
    S6 --> S8
    S7 --> S8
    S8 --> S9["Statistics on real data"]
    S8 --> S10["Models on real data"]
    S4b --> S9
    S4d --> S10
    S9 --> S11["Figures"]
    S10 --> S11
    S4e --> S11
    S11 --> S12["Final report"]
    S12 --> S13["Final presentation"]

    B1{"PhysioNet approval pending"} -.-> S3
    B1 -.-> M1["Keep building on synthetic data"]
    B2{"Cohort too small"} -.-> S10
    B2 -.-> M2["Reduce scope: logistic regression, fewer features"]
    B3{"UNIT_MS unverified"} -.-> S8
    B3 -.-> M3["Verify from MIMIC-IV-ECG documentation"]
    B4{"Shared database isolation"} -.-> S5
    B4 -.-> M4["Request table-level grants for prod tables"]
    B5{"Pacemaker ECGs"} -.-> S6
    B5 -.-> M5["Exclude with flag_pacemaker and report the count"]
    B6{"Missing or noisy leads"} -.-> S7
    B6 -.-> M6["No tremor features below MIN_LEADS, report tremor_n_leads"]
    B7{"Waveform download at scale"} -.-> S7
    B7 -.-> M7["Download only cohort WFDB records to the server"]
    B8{"Class imbalance"} -.-> S10
    B8 -.-> M8["Stratified grouped splits, read precision with the ratio"]
```

Solid arrows are the order of the steps; dotted arrows run from a blocker to the step it blocks and to what we do
about it.

**PhysioNet approval pending.** Credentialed access to MIMIC-IV and MIMIC-IV-ECG is not yet approved. We notice it
because the real-data steps cannot start. We keep building and testing every module on the synthetic analysis table,
so the code is ready the day access arrives; only the real-data steps move.

**Cohort too small.** After matching, there may be too few Parkinson's cases for a reliable model. We notice it in
the cohort step counts and in wide or unstable cross-validated AUCs. We reduce modeling scope (logistic regression
only, fewer features) rather than overfit a small cohort, and we report the uncertainty.

**Interval unit (`UNIT_MS`) unverified.** It is not yet confirmed whether the machine-measurement interval columns
are milliseconds or sample numbers at 500 Hz. We would notice implausible PR, QRS or QT values (about half or double
the normal range). We verify `UNIT_MS` from the MIMIC-IV-ECG documentation before trusting any interval feature.

**Shared database isolation.** The course gives one shared database, so the `prod_*` tables may be readable by
accounts that are not credentialed. We check the grants before loading (`python -m tremor.dbinfo`, run by a human).
We ask the instructor or admin for table-level grants on the `prod_*` tables before loading credentialed data.

**Pacemaker ECGs.** Paced rhythms change the waveform and intervals and would distort both feature sets. We see
them through the `flag_pacemaker` report flag. We exclude those ECGs with `flag_pacemaker` and report the count in
the cohort flow figure.

**Missing or noisy leads.** Some ECGs have flat, missing or very noisy leads. We see it in the per-lead quality
results and in `tremor_n_leads`. ECGs with fewer usable leads than `MIN_LEADS` get no tremor features, and we report
`tremor_n_leads` so readers can judge coverage.

**Waveform download at scale.** Streaming thousands of WFDB records from PhysioNet one at a time is slow and fragile.
We would notice long run times and failed downloads. We download only the cohort's WFDB records to the server (a
file list from the cohort table) and run feature extraction against the local copy.

**Class imbalance.** Matching gives about one case to three controls, so accuracy and precision can mislead. We see
it in the label counts. Stratified grouped splits keep the 1 to 3 ratio in training and test sets, AUC stays the
main metric, and precision is read with that ratio in mind.
