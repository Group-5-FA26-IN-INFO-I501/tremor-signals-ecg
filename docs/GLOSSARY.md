# Glossary (plain language)

| Term | Meaning |
|---|---|
| ECG / EKG | Recording of the heart's electrical activity, here 10 seconds from 12 leads (viewing angles) |
| Lead | One electrical viewpoint of the heart (I, II, III, aVR, aVL, aVF, V1 to V6) |
| Waveform | The raw signal over time, sampled 500 times per second here |
| WFDB | PhysioNet file format for waveforms (.hea header plus .dat samples) |
| Machine measurements | Numbers the ECG cart computes automatically (intervals, durations, text report) |
| R peak | The tall spike of each heartbeat |
| Tremor band | 3 to 12 Hz, the frequency range where shaking tremor shows up |
| Power spectral density (PSD) | How much signal energy sits at each frequency; Welch's method estimates it |
| Parkinson's disease | Neurodegenerative disorder; ICD-10 G20, ICD-9 332.0 |
| Essential tremor | Common tremor disorder, different from Parkinson's; ICD-10 G25.0 |
| ICD-9 / ICD-10 | Diagnosis code systems used in billing and records |
| Cohort | The group of patients selected for the study |
| Case / control | Patient with the condition / comparison patient without it |
| Matching | Picking controls similar to cases (same sex, similar age) |
| Binary classification | Predicting one of two labels (Parkinson's or not) |
| AUROC | How well a model ranks cases above controls; 0.5 is chance, 1.0 is perfect |
| Sensitivity / specificity | Share of true cases caught / share of true controls correctly cleared |
| Data leakage | Information from test data accidentally influencing training, inflating results |
| DUA | Data Use Agreement you sign for credentialed data |
| De-identified | Personal identifiers removed; dates are shifted in MIMIC |
| MIMIC-IV | Public critical care/hospital database from Beth Israel Deaconess Medical Center |
| Analysis table | The one table every analysis step uses: one row per patient, fixed column names (`docs/ANALYSIS_TABLE.md`) |
| Synthetic data | Made-up data with the same columns as the real data, safe to share; results from it are never findings |
| Brief | A precise description of one coding task: file to create, function names, inputs, outputs (`docs/briefs/`) |
| Task card | The step-by-step instructions for one task, for the person doing it (`docs/assignments/`) |
| Acceptance test | A test written before the code that defines when a task is done; never edited to make it pass |
| Skipped test | A test that waits because the file it checks does not exist yet; normal, not a failure |
| Bundle | One text file with the brief, rules and tests, made by `tools/llm_bundle.py`, to attach to a chat LLM |
| Branch | Your own copy of the code for one task, so `main` stays working while you change things |
| Pull request (PR) | A request to merge your branch into `main`; GitHub runs checks and Braxton reviews it |
| Draft PR | A pull request marked as work in progress; it cannot be merged until marked ready |
| Issue / assignee | A GitHub task entry; assigning yourself is how you claim a task |
