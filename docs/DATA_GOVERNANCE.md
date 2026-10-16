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
- Each person loads their own MySQL. No shared database dumps, no zipped data in chat or email.
- If unsure whether something is allowed, ask the technical lead before sharing.

## Reporting
Final report and slides may include aggregate statistics and model metrics. Do not include individual-level
records or small cell counts that could identify a person.

## Shared MySQL server
`tremor_demo` and `tremor_prod` may live on one server, but `tremor_prod` holds credentialed data. Only MySQL
users belonging to credentialed members (who signed the DUA) may have privileges on it (`sql/grants.sql`).
Do not expose the server publicly, and do not make backups or exports of `tremor_prod` available to others.
