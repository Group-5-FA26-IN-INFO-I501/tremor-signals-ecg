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
- The Ext-ICD loader infers `icd_version` from the first character: digit-first codes (`3320`) are 9,
  letter-first codes (`G20`, `I480`) are 10. V and E codes start with a letter in both vintages, so pass
  `version=9` to `explode_diagnosis_list` when such a list is known to be ICD-9.

## Full-data tables (in `sql/schema_full.sql`, filled in the prod environment by `load_full.py`)
| Table | Source | Notes |
|---|---|---|
| machine_measurements | MIMIC-IV-ECG `machine_measurements.csv` | rr_interval, qrs_onset, qrs_end, report_0..report_17, cart_id, filtering; parse intervals into numeric columns |
| ecg_diagnosis | Ext-ICD `records_w_diag_icd10.csv` | Split list columns (e.g. all_diag_all) to one row per (study_id, icd_code, icd_version, source); `icd_version` is 9 or 10 |
| ecg_context | Ext-ICD | ed_stay_id, hosp_hadm_id, ecg_taken_in_ed, ecg_taken_in_hosp, gender, age, dod |

## Synthetic example rows (made up)
```
patients:        (900001, 'M', 71, 2150, '2146 - 2148', NULL)
diagnoses_icd:   (900001, 800001, 1, 'G20', 10)
ecg_records:     (700001, 900001, '70000001', '2150-03-04 10:12:00', 'files/p9000/p900001/s700001/70000001')
```
