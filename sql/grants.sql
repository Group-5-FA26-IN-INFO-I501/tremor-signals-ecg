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
