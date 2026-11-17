# Cohort Definition

## Cases (label 1)
- Any hospital or ED diagnosis ICD-10 `G20*` or ICD-9 `3320` (Parkinson's disease).
- One ECG per patient: the earliest ECG recorded in an ED or hospital setting.

## Controls (label 0)
- No code in G20*, G25*, 332*, or 3331 (excludes Parkinson's, other extrapyramidal disorders, essential tremor).
- Matched to each case on sex exactly and age within 5 years; up to 3 controls per case, without replacement.
- Same ECG setting (ED or hospital) as the case in full mode.

## Missing sex or age (cases and controls)
- ECGs with no recorded sex or no recorded age are dropped before matching (team decision, Nov 2026). They cannot
  be matched on sex or on the age window. `cohort.py` prints how many it drops of each, for the cohort flow in the report.

## Exclusions (full mode, not yet implemented)
- Pacemaker or paced rhythm codes and machine-report flags.
- Missing or flat leads, or recordings shorter than 10 s.
- ECGs recorded after death date or with inconsistent timestamps.

## Optional secondary analysis
Essential tremor (ICD-10 G25.0) as a third group or as an additional comparison against Parkinson's.

## Design notes and caveats
- Timing of diagnosis vs ECG matters. Decide whether ECG must precede, follow, or be near diagnosis, and document it.
- Medication and comorbidity confounding (age, cardiac disease) can drive differences. Report a covariate table.
- Greedy matching is order dependent; seed is fixed (`seed=0`) for reproducibility.
- Demo data will likely produce an empty cohort. That is expected.

## Logging requirement
`cohort.py` should print counts at each step (candidates, cases, excluded, matched controls) so the team can
write the CONSORT-style flow in the report.
