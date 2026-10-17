# Database connection (read this before writing any DB code)

Applies to humans and LLM assistants. Short version: **do not hard-code credentials. Use `tremor.db`.**

## The setup on the course server
- MySQL runs on the Jupyter hub host: `localhost`, port 3306. Browse it in phpMyAdmin at
  `https://ml.luddy.indianapolis.iu.edu/phpmyadmin/`.
- The group shares one database: `I501_Fall2026_rshirad_group05_db`.
- Everyone has their own MySQL account. Do not share logins.
- Your login is stored in a small text file in your hub home directory, like the one used in class
  (for example `braxphil-mysql-password`):
  ```
  DB username: your_user
  DB password: your_password
  DB databasename: I501_Fall2026_rshirad_group05_db
  ```
  Keys are not case sensitive. Optional extra lines: `DB host: ...`, `DB port: ...`, `DB socket: /path/to/mysql.sock`.
  Run `chmod 600` on it. **Never commit it, paste it into a chat, or give it to an LLM.** The repo ignores
  files with `mysql-password` in the name and the PR check rejects them.

## How `tremor.db` finds settings (first match wins, per setting)
1. Environment variables or the repo's `.env` (`MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`,
   `MYSQL_UNIX_SOCKET`, `MYSQL_DATABASE_DEMO`, `MYSQL_DATABASE_PROD`). The placeholder value `change_me` counts as unset.
2. The credentials file. Found automatically if exactly one `*mysql-password*` file is in the current folder, your
   home folder, or the repo root. Otherwise set `MYSQL_CREDENTIALS_FILE=/full/path`.
3. Defaults: `127.0.0.1:3306`, user `root`, empty password.

Database for each environment: `MYSQL_DATABASE_DEMO` / `MYSQL_DATABASE_PROD`, else the credentials file's database,
else `tremor_demo` / `tremor_prod`. On the course hub that means **both environments use the shared database**.

## Use it
In a notebook or script:
```python
from tremor.db import query, get_conn, fetch_df

query("SELECT COUNT(*) AS n FROM {patients}", env="demo")                          # DataFrame
query("SELECT COUNT(*) AS n FROM {diagnoses_icd} WHERE seq_num = %s", (1,), env="demo")   # values go in params

from tremor.db import render
with get_conn("demo") as conn:                                    # explicit connection, commits on success
    df = fetch_df(conn, render("SELECT icd_code, COUNT(*) AS n FROM {diagnoses_icd} GROUP BY icd_code", "demo"))
```
`notebooks/01_connect.ipynb` shows these. In class you used `MySQLdb.connect(...)` with values read from the file;
here the same file is read for you, with `mysql-connector-python`.

Check a connection with `python -m tremor.dbinfo`. It prints the settings source, the user, visible databases,
grants (password hashes removed) and tables. It never prints the password or rows, so its output is safe to share.

## Rules
- Parameterized SQL only: `%s` placeholders and a params tuple. Never f-strings or `+` with values.
- Write table names as `{placeholders}` (`{patients}`, `{ecg_records}`, ...) and pass the SQL through `render()`, `query()` or `run_sql_file()`. These fill in the real name, including the `demo_` / `prod_` prefix. A bare table name in SQL is a bug on the shared database. In Python, `tbl("cohort", env)` returns the real name.
- Table and column names come from constants in code, never from user input. `tbl()` and `render()` accept only the project's known tables.
- Print counts and summaries, not patient rows.
- Do not read or print the credentials file in code you share. `describe_config()` shows settings without the password.

## One shared database, two environments: table prefixes
Demo and prod use identical table names, but the hub gives the group one database. So when both environments resolve
to the same database, `tremor.db` adds a prefix to every table name:

| Logical table | Demo | Prod |
|---|---|---|
| `patients`, `admissions`, `diagnoses_icd` | `demo_patients`, ... | `prod_patients`, ... (stays empty) |
| `ecg_records`, `cohort`, `tremor_features` | `demo_ecg_records`, ... | `prod_ecg_records`, ... |
| `machine_measurements`, `ecg_context`, `ecg_diagnosis` | `demo_...` (stays empty) | `prod_...` |

If you later get a second database (set `MYSQL_DATABASE_PROD`), the prefix is dropped automatically and the same code
runs unchanged. Override with `MYSQL_TABLE_PREFIX_DEMO` / `MYSQL_TABLE_PREFIX_PROD` if needed. Connecting is refused
if both environments would end up with the same database and the same prefix.

Prefixes keep the data apart but do not restrict who can read it. Only MySQL grants do that. An admin can grant the
credentialed accounts the `prod_` tables and leave other accounts with the `demo_` tables only (an example is in
`sql/grants.sql`). See `docs/DATA_GOVERNANCE.md`.

## First-time setup on the hub (verified)
The hub runs **MariaDB 10.11**, not MySQL 8. `mysql-connector-python` and the project schema work on both.
phpMyAdmin and the notebooks are two front ends to the same server, so a table you see in one is visible in the other.

```bash
git clone https://github.com/Group-5-FA26-IN-INFO-I501/tremor-signals-ecg.git && cd tremor-signals-ecg
python3 -m venv .venv && source .venv/bin/activate        # plain "pip install" fails on the hub (externally-managed-environment)
pip install -r requirements.txt
export PYTHONPATH=src                                     # set again in every new terminal
python -m tremor.dbinfo
```
Use the shared group database even if your credentials file names your personal one (for example `braxphil_db`).
Put these two lines in a `.env` in the repo root (git-ignored); they override the file's database name:
```
MYSQL_DATABASE_DEMO=I501_Fall2026_rshirad_group05_db
MYSQL_DATABASE_PROD=I501_Fall2026_rshirad_group05_db
```
Then `python -m tremor.bootstrap --steps check init demo summary`. Plain `init` creates only the `demo_` tables; add
`--env both` when the `prod_` tables are needed.

For notebooks, the kernel must see the same packages. With the venv active, run
`pip install ipykernel && python -m ipykernel install --user --name tremor`, then choose the `tremor` kernel.

## Troubleshooting
| Symptom | Likely cause and fix |
|---|---|
| "No MySQL password found" | The credentials file is not in the current folder, home folder or repo root, or the name does not contain `mysql-password`. Set `MYSQL_CREDENTIALS_FILE`. |
| "several credentials files" | More than one `*mysql-password*` in one folder. Set `MYSQL_CREDENTIALS_FILE`. |
| Cannot connect, connection refused | MySQL may listen on a socket, not TCP. Add `DB socket: /path` to the file (ask where) or set `MYSQL_UNIX_SOCKET`. |
| Access denied | Wrong user or password, or your account has no rights on that database. Run `python -m tremor.dbinfo`. |
| "would mix" error | Both environments got the same prefix. Remove the `MYSQL_TABLE_PREFIX_*` overrides. |
| "Table ... doesn't exist" | The SQL used a bare table name. Use `{placeholders}` and `render()` / `query()`. Or the schema is not applied yet: run `python -m tremor.bootstrap --steps init`. |
| `No module named tremor.dbinfo` | `PYTHONPATH=src` is not set in this shell, or the clone is on a branch without the module. Run `export PYTHONPATH=src` and `git branch --show-current`. |
| `externally-managed-environment` on `pip install` | Use a virtual environment (`python3 -m venv .venv`), see the hub setup above. |
| Notebook says `No module named mysql` (or pandas, dotenv) | The notebook kernel is not the venv. Install the `tremor` kernel (see the hub setup above) and select it. |
| `dbinfo` shows `0 of N tables belong to this environment` | The tables are not created yet (run `init`), or N counts other tables in the database that do not start with `demo_` / `prod_`. Those are left alone. |

## Prompt starter for an LLM
"Read AGENTS.md and docs/DB_CONNECTION.md. Task: <task>. Use `tremor.db` for all database access with parameterized SQL.
Do not open or print the credentials file or any real data. Add tests that need no database."
