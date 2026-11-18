# Data Governance and LLM Use

## Summary
- Open data (MIMIC-IV Clinical Demo, MIMIC-IV-ECG Demo, MIMIC-IV-ECG waveforms) may be used freely under its license.
- Credentialed data (MIMIC-IV, MIMIC-IV-ECG-Ext-ICD) requires each person to be credentialed, complete CITI
  training, and sign the DUA. Do not share it with teammates who have not done this.
- PhysioNet's credentialed data use terms prohibit sending the data to online AI services. Treat any
  hosted LLM (chat tools, coding assistants, IDE plugins) as an online AI service.

## What you MAY give an LLM
- Source code, SQL, schema, column names, this documentation.
- Error messages after you remove any patient IDs, dates, or values.
- Synthetic or made-up example rows.
- Aggregate, non-identifying results only if your instructor and the DUA allow it; when in doubt, do not.

## What you MUST NOT give an LLM
- Any row from credentialed tables, including subject_id, hadm_id, study_id, timestamps.
- Waveform samples or plots of real patient ECGs from credentialed sources.
- Query output, notebook output, or screenshots containing the above.

## Practical habits
- Keep real data and `.env` out of the repo and out of your LLM's working directory when possible.
- Run LLM-generated code first on synthetic data (see `tests/`), then on real data locally yourself.
- Do not let an agent with file access read `data/`. Add it to the tool's ignore list.
- Load data only into the group's MySQL database or your own. No database dumps, no zipped data in chat or email.
- Your MySQL credentials file is a secret: `chmod 600`, never commit it, never give it to an LLM.
- If unsure whether something is allowed, ask the technical lead before sharing.

## Reporting
Final report and slides may include aggregate statistics and model metrics. Do not include individual-level
records or small cell counts that could identify a person.

## Shared MySQL server
`tremor_demo` and `tremor_prod` may live on one server, but `tremor_prod` holds credentialed data. Only MySQL
users belonging to credentialed members (who signed the DUA) may have privileges on it (`sql/grants.sql`).
Do not expose the server publicly, and do not make backups or exports of `tremor_prod` available to others.

On the course hub the group shares one database, `I501_Fall2026_rshirad_group05_db`. Demo and prod tables sit side by side
(`demo_*`, `prod_*`). The prefix separates them but does not restrict access: anyone whose login has rights on the
database can read every table in it. Do not load credentialed tables until either every person with access (group
members, and any instructor, TA or admin account with rights on the database) is credentialed and has signed the DUA,
or an admin has restricted the `prod_*` tables to credentialed accounts with table-level grants (example in `sql/grants.sql`).

## Real data and LLMs
PhysioNet's guidance on using MIMIC with LLMs and online services (September 2025,
https://physionet.org/news/post/llm-responsible-use/) states that the Credentialed Data Use Agreement prohibits
sharing access to the data with third parties, including through APIs and online platforms. A service may only be
used if it has zero data retention, does not train on the data, and has no human review; locally deployed models
are strongly recommended. Team rule: chat LLMs and coding agents only ever see briefs, code, and synthetic data.
Never give them real-data tables, numbers, figures, screenshots, or error messages from real-data runs. All shared
tables suppress counts from 1 to 10 as "<11". See `docs/assignments/PHASE2.md`.
