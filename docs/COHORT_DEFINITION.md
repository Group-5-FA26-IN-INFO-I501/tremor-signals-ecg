# Cohort Definition

The cohort has one ECG per patient. Cases have Parkinson's disease. Controls are matched
patients without a Parkinson's or essential tremor code.

## Diagnosis source
Diagnosis codes come from the ECG-linked ED and hospital stays in MIMIC-IV-ECG-Ext-ICD
(`ecg_diagnosis`). Only ICD-10 codes are used.

## Cases (label 1)
- A case is a patient with at least one eligible ECG whose `study_id` has an ICD-10 `G20` code.
- The code must be linked to that ECG's stay, so the diagnosis and the ECG come from the same
  ED or hospital encounter.
- The index ECG is the earliest eligible ECG with a linked `G20` code. If two ECGs share the
  earliest time, the lower `study_id` wins.

## Controls (label 0)
- A control candidate has no `G20` or `G25` code on any ECG in `ecg_diagnosis`, and no ECG in
  the case study list.
- The index ECG is the candidate's earliest eligible ECG, with ties broken by the lower
  `study_id`.
- Controls are matched to each case on sex exactly and age within 5 years.
- Each case gets up to 3 controls, without replacement. Cases are matched in ascending
  `subject_id` order, after the control pool is sorted by `subject_id`, with seed 0. A rerun
  gives the same cohort.
- A case with no control is dropped because it cannot be compared. The remaining match groups
  are renumbered 0, 1, 2, and so on.

## Eligible ECGs
An ECG enters the cohort only when all of these hold:
- It was taken in the ED or hospital (`ecg_taken_in_ed_or_hosp = 1`).
- Sex is recorded as `M` or `F`.
- Age and ECG time are present.
- The ECG date is on or before the date of death, when a death date is known.
- The study is not paced and has machine measurements.

Each patient contributes exactly one ECG. When two ECGs share the earliest time, the lower
`study_id` is used.

## Exclusions
- Paced ECGs, found from the machine report flags, are removed before matching.
- ECGs with no row in `machine_measurements` are removed.
- Patients with a `G20` or `G25` code never enter the control pool.
- Patients with a case-linked ECG are never controls, even when that ECG is not eligible.
- The cohort is checked before writing: unique patients, exactly one case per match group, 1 to
  3 controls per case, the same sex as the case, and age within 5 years. A failed check raises
  an error instead of writing a partial cohort.

## Optional secondary analysis
Essential tremor (ICD-10 G25.0) as a third group or as an additional comparison against Parkinson's.

## Design notes and caveats
- Timing of diagnosis vs ECG matters. The diagnosis is tied to the ECG's own stay, so the code
  and the ECG come from the same encounter.
- Medication and comorbidity confounding (age, cardiac disease) can drive differences. Report a
  covariate table.
- Greedy matching depends on order. Sorting the cases and the pool by `subject_id` and fixing
  seed 0 makes the result reproducible.
- Demo data will likely produce an empty cohort. That is expected.

## Logging requirement
`cohort.py` prints aggregate counts only at each step of the flow: all ECGs, ED or hospital
ECGs, eligible ECGs, patients with an index ECG, and the matched cohort. Counts from 1 to 10
are shown as `<11` in reports, and the flow is written to a CSV when `--steps-out` is used.
