-- Run once as a MySQL admin. Replace names and passwords.
-- Demo database: whole team. Prod database (credentialed data): ONLY credentialed members.
-- PhysioNet's DUA does not allow giving credentialed data to people who are not credentialed
-- themselves, so never grant tremor_prod to anyone who has not completed credentialing.

CREATE DATABASE IF NOT EXISTS tremor_demo;
CREATE DATABASE IF NOT EXISTS tremor_prod;

CREATE USER IF NOT EXISTS 'tremor_team'@'%' IDENTIFIED BY 'change_me_team';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX ON tremor_demo.* TO 'tremor_team'@'%';

CREATE USER IF NOT EXISTS 'tremor_cred'@'%' IDENTIFIED BY 'change_me_cred';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX ON tremor_demo.* TO 'tremor_cred'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX ON tremor_prod.* TO 'tremor_cred'@'%';

FLUSH PRIVILEGES;

-- ---------------------------------------------------------------------------------------------
-- Shared single database (course hub): demo and prod tables live side by side with prefixes
-- demo_ and prod_. Only an admin can run this. Give every group member the demo_ tables and only
-- credentialed members the prod_ tables. Replace <db>, <member> and <cred_member>.
--
-- GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX ON <db>.demo_patients TO '<member>'@'%';
-- ... repeat for demo_admissions, demo_diagnoses_icd, demo_ecg_records, demo_cohort,
--     demo_tremor_features, demo_machine_measurements, demo_ecg_context, demo_ecg_diagnosis
-- GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX ON <db>.prod_ecg_records TO '<cred_member>'@'%';
-- ... repeat for prod_patients, prod_admissions, prod_diagnoses_icd, prod_cohort,
--     prod_tremor_features, prod_machine_measurements, prod_ecg_context, prod_ecg_diagnosis
-- (MySQL has no wildcard for table names, so list them.) The account that creates the tables owns
-- them, so check that other accounts without a grant cannot read them.

