-- Schema (table names in braces are placeholders filled in by tremor.db.run_sql_file). Demo schema: MIMIC-IV Clinical Demo v2.2 (subset of columns) + MIMIC-IV-ECG Demo v0.1.
-- For the full project, add machine_measurements and ecg_diagnosis (from the credentialed
-- MIMIC-IV-ECG-Ext-ICD table, with its diagnosis list split one code per row).

CREATE TABLE IF NOT EXISTS {patients} (
  subject_id        INT PRIMARY KEY,
  gender            CHAR(1),
  anchor_age        INT,
  anchor_year       INT,
  anchor_year_group VARCHAR(20),
  dod               DATE NULL
);

CREATE TABLE IF NOT EXISTS {admissions} (
  hadm_id        INT PRIMARY KEY,
  subject_id     INT NOT NULL,
  admittime      DATETIME,
  dischtime      DATETIME,
  admission_type VARCHAR(60),
  INDEX idx_adm_subject (subject_id)
);

CREATE TABLE IF NOT EXISTS {diagnoses_icd} (
  subject_id  INT NOT NULL,
  hadm_id     INT NOT NULL,
  seq_num     INT NOT NULL,
  icd_code    VARCHAR(10) NOT NULL,
  icd_version TINYINT NOT NULL,
  PRIMARY KEY (hadm_id, seq_num),
  INDEX idx_dx_code (icd_version, icd_code),
  INDEX idx_dx_subject (subject_id)
);

CREATE TABLE IF NOT EXISTS {ecg_records} (
  study_id   INT PRIMARY KEY,
  subject_id INT NOT NULL,
  file_name  VARCHAR(40),
  ecg_time   DATETIME,
  path       VARCHAR(120),   -- relative path to WFDB record, no extension
  INDEX idx_ecg_subject (subject_id)
);

-- Output of cohort.py
CREATE TABLE IF NOT EXISTS {cohort} (
  subject_id INT PRIMARY KEY,
  study_id   INT NOT NULL,
  label      TINYINT NOT NULL,        -- 1 = Parkinson's, 0 = matched control
  match_group INT NOT NULL
);

-- Output of run_demo.py
CREATE TABLE IF NOT EXISTS {tremor_features} (
  study_id INT NOT NULL,
  lead     VARCHAR(4) NOT NULL,
  band_power DOUBLE,
  rel_band_power DOUBLE,
  peak_freq_hz DOUBLE,
  PRIMARY KEY (study_id, lead)
);
