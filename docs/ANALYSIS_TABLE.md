# The Analysis Table

Every analysis step in this project (statistics, models, figures) works on one table: **one row per patient**,
with fixed column names. The names live in `src/tremor/analysis_table.py`; code imports them from there instead of
typing them again.

Before credentialed access, `src/tremor/synthetic.py` makes a FAKE table with exactly these columns
(`make_analysis_table()`), so everyone can build and test code now. When the real data arrives, the integration step
builds the same table from the database and the finished code runs on it unchanged.

## Columns

| Group | Column | Meaning | Units / values |
|---|---|---|---|
| IDs | `subject_id` | Patient identifier | integer |
| | `study_id` | The one ECG used for this patient | integer |
| | `match_group` | A Parkinson's case and its matched controls share this number | integer |
| | `label` | 1 = Parkinson's case, 0 = matched control | 0 or 1 |
| Demographics | `age` | Age at the ECG | years |
| | `sex_male` | 1 = male, 0 = female | 0 or 1 |
| ECG features | `heart_rate_bpm` | Heart rate from the RR interval | beats per minute |
| | `pr_ms` | PR interval | milliseconds |
| | `p_duration_ms` | P wave duration | milliseconds |
| | `qrs_ms` | QRS duration | milliseconds |
| | `qt_ms` | QT interval | milliseconds |
| | `qtc_bazett_ms` | QT corrected for heart rate (Bazett: QT / sqrt(RR in seconds)) | milliseconds |
| | `p_axis`, `qrs_axis`, `t_axis` | Electrical axes | degrees, -180 to 180 |
| Report flags | `flag_pacemaker`, `flag_atrial_fibrillation`, `flag_bundle_branch_block`, `flag_prolonged_qt`, `flag_ventricular_hypertrophy` | Phrases found in the machine's automated report text | True / False |
| Tremor features | `tremor_band_power_median` | Median 3 to 12 Hz residual power across the 8 independent leads | signal units squared |
| | `tremor_rel_power_median` | Median share of residual power in the 3 to 12 Hz band | 0 to 1 |
| | `tremor_rel_power_max` | Largest share across the 8 independent leads | 0 to 1 |
| | `tremor_peak_freq_median` | Median frequency of the strongest 3 to 12 Hz peak | Hz |
| Quality | `tremor_n_leads` | How many of the 8 independent leads were usable | 0 to 8 |

Missing values are NaN. Implausible machine values become NaN rather than errors (see `docs/briefs/001-tabular.md`).
Tremor features are NaN when fewer than 6 leads were usable.

## Feature sets for the models

| Name | Columns |
|---|---|
| `standard` | `age`, `sex_male`, and the nine ECG features |
| `standard_plus_tremor` | `standard` plus the four tremor features |

The report flags are not model inputs. They are used for exclusions (pacemaker ECGs) and compared between groups.

## Leads
`LEAD_ORDER` is the standard display order (I, II, III, aVR, aVL, aVF, V1 to V6). Tremor summaries use only
`INDEPENDENT_LEADS` (I, II, V1 to V6), because III, aVR, aVL and aVF are calculated from I and II.

## Who builds which part
| Part | Module | Brief |
|---|---|---|
| ECG features, report flags, joining to the cohort | `tabular.py` | `docs/briefs/001-tabular.md` |
| Tremor summaries | `waveform_summary.py` | `docs/briefs/003-waveform-summary.md` |
| Statistics on the table | `stats.py` | `docs/briefs/002-stats.md` |
| Models on the table | `modeling.py` | `docs/briefs/004-modeling.md` |
| Figures from the table | `plots.py` | `docs/briefs/005-plots.md` |
| Building the real table from the database | integration (technical lead) | after access is approved |
