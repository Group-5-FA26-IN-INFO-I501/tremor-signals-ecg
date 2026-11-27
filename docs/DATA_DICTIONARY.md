# Data Dictionary

Only schemas and synthetic examples live here. Never add real patient rows.

## Demo tables (implemented in `sql/schema.sql`)
| Table | Column | Meaning |
|---|---|---|
| patients | subject_id | De-identified patient ID, key across all MIMIC tables |
| | gender | M or F |
| | anchor_age | Age in the anchor year (shifted, de-identified) |
| | anchor_year, anchor_year_group | Shifted year and 3-year band |
| | dod | Date of death if known |
| admissions | hadm_id, subject_id | Hospital stay ID and patient |
| | admittime, dischtime, admission_type | Stay timing and type |
| diagnoses_icd | subject_id, hadm_id, seq_num | Patient, stay, diagnosis order |
| | icd_code, icd_version | Code without dot, and 9 or 10 |
| ecg_records | study_id | Unique ECG study ID (primary key) |
| | subject_id, file_name, ecg_time | Patient, record name, timestamp (shifted) |
| | path | Relative WFDB path without extension |
| cohort | subject_id, study_id | One ECG per patient |
| | label | 1 Parkinson's, 0 control |
| | match_group | Case plus its matched controls share a group |
| tremor_features | study_id, lead | ECG and lead name (I, II, V1, ...) |
| | band_power | Residual Welch power, 3 to 12 Hz |
| | rel_band_power | band_power divided by 0.5 to 40 Hz power |
| | peak_freq_hz | Frequency of max power inside the band |

## Code format notes
- ICD codes are stored without dots: ICD-10 `G20` or `G20A1`, ICD-9 `3320` (332.0).
- ICD-9 3331 is essential tremor; ICD-10 G25.x covers other extrapyramidal disorders including G25.0.

## Full-data tables (in `sql/schema_full.sql`, filled in the prod environment by `load_full.py`)
| Table | Source | Notes |
|---|---|---|
| machine_measurements | MIMIC-IV-ECG `machine_measurements.csv` | rr_interval, qrs_onset, qrs_end, report_0..report_17, cart_id, filtering; parse intervals into numeric columns |
| ecg_diagnosis | Ext-ICD `records_w_diag_icd10.csv` | Split list columns (e.g. all_diag_all) to one row per (study_id, icd_code, source) |
| ecg_context | Ext-ICD | ed_stay_id, hosp_hadm_id, ecg_taken_in_ed, ecg_taken_in_hosp, gender, age, dod |

### Machine measurement units
From the MIMIC-IV-ECG `machine_measurements_data_dictionary.csv`: `rr_interval`, `p_onset`, `p_end`, `qrs_onset`,
`qrs_end` and `t_end` are in milliseconds; `p_axis`, `qrs_axis` and `t_axis` are in degrees. `tabular.UNIT_MS` is
therefore 1.0.

### Report flags

The five report flags (`flag_pacemaker`, `flag_atrial_fibrillation`, `flag_bundle_branch_block`,
`flag_prolonged_qt`, `flag_ventricular_hypertrophy`) are automated phrase matches on the machine report text
in `report_0` to `report_17`, used for the pacemaker exclusion and for group comparison, not as diagnoses.
The include and exclude phrases in `tabular.REPORT_FLAGS` were validated against the distinct prod report
statements that mention the device and condition keywords. The decisions worth recording:

- `pacemaker`: `wandering atrial pacemaker` is a rhythm, not a device, and is excluded so it does not drop a
  patient from the cohort. Device statements (for example `ventricular-paced rhythm`) are matched by `paced`.
- `atrial_fibrillation`: `atrial flutter` is not counted as fibrillation. Atrial flutter appears at moderate
  frequency in the vocabulary, and because a tremor artifact can mimic flutter, a flutter-excluded sensitivity
  analysis is a candidate for future work (not implemented in the current five-flag schema).
- `prolonged_qt`: `long qtc interval` is counted; `short qt interval` is not.
- `ventricular_hypertrophy`: explicit `ventricular hypertrophy`, `lvh`, `rvh` and `biventricular hypertrophy`
  are counted; ambiguous `... may be due to hypertrophy and/or ischemia` st-t descriptors are not.

## Synthetic example rows (made up)
```
patients:        (900001, 'M', 71, 2150, '2146 - 2148', NULL)
diagnoses_icd:   (900001, 800001, 1, 'G20', 10)
ecg_records:     (700001, 900001, '70000001', '2150-03-04 10:12:00', 'files/p9000/p900001/s700001/70000001')
```
