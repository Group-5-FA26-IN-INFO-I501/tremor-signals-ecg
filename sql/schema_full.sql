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

-- Ext-ICD diagnosis lists split to one code per row (credentialed; the demo copy stays empty).
-- Also declared in the other schema file; both files are applied to both environments, so keep
-- the definitions identical (CREATE TABLE IF NOT EXISTS makes the later one a no-op).
CREATE TABLE IF NOT EXISTS {ecg_diagnosis} (
  study_id    INT NOT NULL,
  subject_id  INT NOT NULL,
  icd_code    VARCHAR(12) NOT NULL,   -- code without dots, e.g. G20 or 3320
  icd_version TINYINT NOT NULL,       -- 9 or 10
  source      VARCHAR(20) NOT NULL,   -- ed_diag_ed | ed_diag_hosp | hosp_diag_hosp
  PRIMARY KEY (study_id, icd_code, icd_version, source),
  INDEX idx_ecg_diag_code (icd_code),
  INDEX idx_ecg_diag_subject (subject_id)
);
