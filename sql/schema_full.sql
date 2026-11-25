-- Tables for the full (credentialed) data. Applied to BOTH environments (demo and prod) so they
-- have identical structure; the demo copy of these tables simply stays empty. table names in braces are placeholders filled
-- in by tremor.db (a demo_/prod_ prefix is added when both environments share one database).

-- MIMIC-IV-ECG machine_measurements.csv (open). Loader keeps the columns that exist in the CSV.
CREATE TABLE IF NOT EXISTS {machine_measurements} (
  study_id    INT PRIMARY KEY,
  subject_id  INT NOT NULL,
  cart_id     INT NULL,
  ecg_time    DATETIME NULL,
  report_0 VARCHAR(255), report_1 VARCHAR(255), report_2 VARCHAR(255), report_3 VARCHAR(255),
  report_4 VARCHAR(255), report_5 VARCHAR(255), report_6 VARCHAR(255), report_7 VARCHAR(255),
  report_8 VARCHAR(255), report_9 VARCHAR(255), report_10 VARCHAR(255), report_11 VARCHAR(255),
  report_12 VARCHAR(255), report_13 VARCHAR(255), report_14 VARCHAR(255), report_15 VARCHAR(255),
  report_16 VARCHAR(255), report_17 VARCHAR(255),
  bandwidth   VARCHAR(40) NULL,
  filtering   VARCHAR(80) NULL,
  rr_interval INT NULL,
  p_onset     INT NULL,
  p_end       INT NULL,
  qrs_onset   INT NULL,
  qrs_end     INT NULL,
  t_end       INT NULL,
  p_axis      INT NULL,
  qrs_axis    INT NULL,
  t_axis      INT NULL,
  INDEX idx_mm_subject (subject_id)
);

-- MIMIC-IV-ECG-Ext-ICD records_w_diag_icd10.csv, one row per ECG (credentialed)
CREATE TABLE IF NOT EXISTS {ecg_context} (
  study_id    INT PRIMARY KEY,
  subject_id  INT NOT NULL,
  ecg_time    DATETIME NULL,
  ed_stay_id  BIGINT NULL,
  ed_hadm_id  BIGINT NULL,
  hosp_hadm_id BIGINT NULL,
  gender      CHAR(1) NULL,
  age         INT NULL,
  anchor_age  INT NULL,
  anchor_year INT NULL,
  dod         DATE NULL,
  ecg_no_within_stay INT NULL,
  ecg_taken_in_ed TINYINT NULL,
  ecg_taken_in_hosp TINYINT NULL,
  ecg_taken_in_ed_or_hosp TINYINT NULL,
  fold        INT NULL,
  strat_fold  INT NULL,
  INDEX idx_ctx_subject (subject_id)
);

-- The one-row-per-patient analysis table, built by tremor.build_table (credentialed)
CREATE TABLE IF NOT EXISTS {analysis_table} (
  subject_id INT,
  study_id INT,
  match_group INT,
  label TINYINT,
  age DOUBLE,
  sex_male DOUBLE,
  heart_rate_bpm DOUBLE,
  pr_ms DOUBLE,
  p_duration_ms DOUBLE,
  qrs_ms DOUBLE,
  qt_ms DOUBLE,
  qtc_bazett_ms DOUBLE,
  p_axis DOUBLE,
  qrs_axis DOUBLE,
  t_axis DOUBLE,
  flag_pacemaker TINYINT,
  flag_atrial_fibrillation TINYINT,
  flag_bundle_branch_block TINYINT,
  flag_prolonged_qt TINYINT,
  flag_ventricular_hypertrophy TINYINT,
  tremor_band_power_median DOUBLE,
  tremor_rel_power_median DOUBLE,
  tremor_rel_power_max DOUBLE,
  tremor_peak_freq_median DOUBLE,
  tremor_n_leads INT,
  PRIMARY KEY (study_id)
);

-- Diagnosis lists from Ext-ICD split to one code per row (credentialed)
CREATE TABLE IF NOT EXISTS {ecg_diagnosis} (
  study_id   INT NOT NULL,
  subject_id INT NOT NULL,
  icd_code   VARCHAR(12) NOT NULL,
  source     VARCHAR(20) NOT NULL,   -- ed_diag_ed | ed_diag_hosp | hosp_diag_hosp
  PRIMARY KEY (study_id, icd_code, source),
  INDEX idx_diag_code (icd_code),
  INDEX idx_diag_subject (subject_id)
);
