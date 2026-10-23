# Bootstrap: from an empty server to loaded databases

One command (or one notebook) runs the repeatable parts. A few parts stay manual on purpose.

## What is automated

```bash
export PYTHONPATH=src
python -m tremor.bootstrap                                  # check, init, demo, cohort, summary (demo database only)
python -m tremor.bootstrap --prod --confirm-credentialed    # also load the credentialed PROD data
python -m tremor.bootstrap --steps check init ecg summary   # open MIMIC-IV-ECG files only, no credentialing needed
python -m tremor.bootstrap --steps check init summary       # pick steps
python -m tremor.bootstrap --list
```

The same steps run from `notebooks/00_setup.ipynb`, one cell each. The notebook calls `tremor.bootstrap`, so there is one
implementation.

| Step | What it does | Safe to rerun |
|---|---|---|
| check | credentials found (class file or `.env`), MySQL reachable, prints server and database names (never the password) | yes |
| init | creates the tables for the demo environment (and prod with `--env both`); creates the database only if missing | yes |
| demo | downloads the open demo data, verifies checksums, loads it into the demo environment | yes, skips if loaded |
| ecg | loads the open-access `record_list.csv` and `machine_measurements.csv` into the prod tables (no confirmation needed, opt in) | yes, skips if loaded |
| prod | loads credentialed files into the prod environment; needs `--confirm-credentialed` | yes, skips pieces already loaded |
| cohort | builds the `cohort` table in each environment that has data | yes, rebuilds |
| summary | row counts per table and environment (counts only) | yes |

Each step stops with a plain message when it cannot continue, and the exit code is 1.

## What stays manual

1. **MySQL users and grants.** An admin runs `sql/grants.sql` with real passwords. The bootstrap `init` step needs
   CREATE privileges only if the database does not exist yet. For an existing database (the hub's shared group
   database), table privileges are enough, so members can run it with their own login. Day-to-day work uses the
   restricted users.
2. **Your database login.** On the hub, keep your class credentials file in your home folder (it is found automatically). Elsewhere, copy `.env.example` to `.env` and fill it in. Never commit either. See `docs/DB_CONNECTION.md`.
3. **Downloading credentialed data.** It needs your own PhysioNet login. Do it in a terminal on the server, not in a notebook:
   ```bash
   mkdir -p data/mimic-iv-ecg data/ecg-ext-icd
   wget -N -c --user <your_physionet_username> --ask-password -P data/mimic-iv-ecg \
     https://physionet.org/files/mimic-iv-ecg/1.0/record_list.csv \
     https://physionet.org/files/mimic-iv-ecg/1.0/machine_measurements.csv
   ```
   Use the Ext-ICD project's download page for `records_w_diag_icd10.csv` and put it in `data/ecg-ext-icd/`. Check the
   project pages for the current version numbers and exact file names; they can change. The `--ask-password` prompt keeps
   the password out of your shell history. Do not download the waveform tree until you need it.
4. **The credentialed confirmation.** `--confirm-credentialed` (script) or `CONFIRM_CREDENTIALED = True` (notebook) is a
   human statement: you are credentialed, you signed the DUA, and everyone with access to the prod tables is too.
5. **Checking the Ext-ICD format.** Before the first prod load, run `python -m tremor.check_diag_file` on the server. It
   reads the first rows and prints column names, category counts and the *shape* of the diagnosis cells (letters shown as
   `A`, digits as `9`), never ids or real codes, and says whether `parse_code_list` in `src/tremor/load_full.py` handled
   every cell. Do not paste rows into a chat.

## Open ECG files only (before credentialing)

MIMIC-IV-ECG itself is open access (ODbL). Only the Ext-ICD diagnosis file is credentialed, and the cohort needs it, so
this loads the ECG tables and stops short of a cohort.

```bash
mkdir -p data/mimic-iv-ecg
wget -N -c -P data/mimic-iv-ecg \
  https://physionet.org/files/mimic-iv-ecg/1.0/record_list.csv \
  https://physionet.org/files/mimic-iv-ecg/1.0/machine_measurements.csv \
  https://physionet.org/files/mimic-iv-ecg/1.0/machine_measurements_data_dictionary.csv \
  https://physionet.org/files/mimic-iv-ecg/1.0/LICENSE.txt
export PYTHONPATH=src
python -m tremor.check_ecg_files                       # header names vs our tables, no data rows printed
python -m tremor.bootstrap --steps check init ecg summary
python -m tremor.verify_ecg                            # counts and ranges only, warns if something is off
```

If a load stops partway, run the `ecg` step again: it compares each table with its CSV and adds only the missing rows.

To load just one open file (for example `record_list.csv` while the other is still downloading), use
`python -m tremor.load_full --only records`. Only the Ext-ICD pieces (`context`, `diagnosis`) need `--confirm-credentialed`.

If the load fails with "Expected 33 fields", the download is damaged (right size, wrong bytes, often from two `wget`s writing one file). Run `python -m tremor.repair_download` for a report and `python -m tremor.repair_download patch` to fix just the damaged bytes.

The waveform tree (`files/`, about 90 GB) is not needed for the tabular load.

## Typical first run

```bash
python -m tremor.bootstrap                                  # with your own login (class credentials file or .env)
# download the credentialed files (step 3 above)
python -m tremor.bootstrap --steps prod cohort summary --confirm-credentialed
```

## Notebook rules
- Notebooks print counts and group sizes only. Never display patient rows.
- Clear outputs before committing. The PR check (`tools/check_no_data.py`) rejects `.ipynb` files with saved outputs.
- Anyone whose login has rights on the shared database can read every table in it. See the shared-database section of `docs/DATA_GOVERNANCE.md` before loading credentialed data.

## Waveform features for the cohort (after the cohort exists)

Waveforms are not stored in the database. Each record is streamed from PhysioNet, reduced to per-lead features and
written to `tremor_features`. Run it on the hub, inside `tmux` or `nohup`, so the cohort labels never leave the server.

```bash
python -m tremor.run_batch --env prod --dry-run     # counts and a rough size, fetches nothing
python -m tremor.run_batch --env prod --limit 200   # small trial first
python -m tremor.run_batch --env prod --workers 4   # the whole cohort; rerun to resume
```

Records that fail after retries are listed in `data/batch_failures.csv` and tried again on the next run.
