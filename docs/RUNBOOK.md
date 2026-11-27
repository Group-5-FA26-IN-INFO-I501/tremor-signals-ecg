# Runbook: From an Empty Server to the Final Outputs

This page gives the exact run order for a credentialed team member: from a fresh clone on the JupyterHub
to every table, result and figure built from the real analysis table. Coding agents never run these steps
(see `AGENTS.md`); a person with the DUA signed runs them and shares only aggregate results.

Commands use `python3` inside the project virtual environment. Run them from the repository root with
`PYTHONPATH=src` set. Every step is safe to rerun unless the step says otherwise.

The docs give no measured run times for these steps, so every duration below is an estimate on the course
JupyterHub, marked `[approx]`. The waveform download depends most on the network. The full run takes about
2 to 4 hours `[approx]`, dominated by the load and the download.

## Before you start

You need:

- Credentialed access to the Ext-ICD data and a signed DUA (`docs/DATA_GOVERNANCE.md`).
- A MySQL account with rights on the shared group database, and your credentials file in your home folder
  (or a filled `.env`). See `docs/DB_CONNECTION.md`.
- `git`, Python 3.11 or newer, and `wget` on the server.
- The credentialed input files in `data/` (never committed):
  - `data/mimic-iv-ecg/record_list.csv`
  - `data/mimic-iv-ecg/machine_measurements.csv`
  - `data/ecg-ext-icd/records_w_diag_icd10.csv`

Download them with your own PhysioNet account as described in `docs/BOOTSTRAP.md` step 3.

Set up the clone and virtual environment, once:

```bash
git clone https://github.com/Group-5-FA26-IN-INFO-I501/tremor-signals-ecg.git
cd tremor-signals-ecg
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
export PYTHONPATH=src
```

On the hub, put the shared group database in a `.env` file in the repository root (git-ignored):

```
MYSQL_DATABASE_DEMO=I501_Fall2026_rshirad_group05_db
MYSQL_DATABASE_PROD=I501_Fall2026_rshirad_group05_db
```

Check the login before changing anything:

```bash
python3 -m tremor.dbinfo
```

Expected: the line `connected as <your_user>, MySQL <version>`, then the databases you can see and the
table counts for each environment. It never prints the password or any patient data, so its output is safe
to share. Duration: a few seconds `[approx]`.

## Run order at a glance

| # | Step | Command | Expected result line | Duration |
|---|---|---|---|---|
| 1 | Bootstrap | `python3 -m tremor.bootstrap --steps check init summary --env both` | `bootstrap finished` | under 1 minute `[approx]` |
| 2 | Load the prod tables | `python3 -m tremor.bootstrap --steps prod summary --env prod --confirm-credentialed` | `ecg_context <N> rows, ecg_diagnosis <N> rows` | 30 to 60 minutes `[approx]` |
| 3 | Build the cohort | `python3 -m tremor.cohort --env prod` | `[prod] matched cohort: <N>` | 2 to 5 minutes `[approx]` |
| 4 | Write the waveform lists | `python3 - <<'PY' ... PY` (see step 4) | `<N> waveform paths written` | under 1 minute `[approx]` |
| 5 | Download the waveforms | `wget ...` (see step 5) | `find data/mimic-iv-ecg/files -name '*.hea' \| wc -l` prints `<N>` | 30 to 90 minutes `[approx]` |
| 6 | Compute tremor features | `python3 -m tremor.run_demo --env prod --local-dir data/mimic-iv-ecg --limit 100000` | `<M> feature rows written` | 5 to 15 minutes `[approx]` |
| 7 | Build the analysis table | `python3 -m tremor.build_table --env prod` | `<P> patients, <C> cases, <P> rows stored` | 1 to 3 minutes `[approx]` |
| 8 | Run the analysis | `python3 -m tremor.run_analysis --env prod --part all` | `reports/real/figures/calibration.png` (last of 22 paths) | 5 to 15 minutes `[approx]` |
| 9 | Check the outputs | `python3 tools/check_outputs.py --root reports/real --part all` | `ok: cohort, quality, stats, distribution, effects, models, checks, figures outputs look right (23 files checked under reports/real)` | a few seconds `[approx]` |

Each step is explained below with the same command and expected result.

## Step 1: Bootstrap (check, init, summary)

```bash
python3 -m tremor.bootstrap --steps check init summary --env both
```

This reads your credentials, prints the server and database names (never the password), creates every
`demo_` and `prod_` table from `sql/schema.sql` and `sql/schema_full.sql`, then prints row counts per table
and environment. Creating the database itself needs a MySQL user with CREATE privilege; on the hub the
shared database already exists, so table privileges are enough. If `init` cannot continue, ask an admin
about `sql/grants.sql` (see `docs/BOOTSTRAP.md`).

Expected result: the final line is

```
bootstrap finished
```

The summary table above it shows `0` for every table on a fresh server (`-` means the table does not
exist). Duration: under 1 minute `[approx]`.

## Step 2: Load the credentialed tables

```bash
python3 -m tremor.bootstrap --steps prod summary --env prod --confirm-credentialed
```

`--confirm-credentialed` is your statement that you are credentialed, you signed the DUA, and everyone
with access to the `prod_` tables is too. The step checks which pieces are already loaded and loads only
the missing ones, so a rerun is safe.

Expected result on the first load, ending with:

```
loading into prod: ['records', 'machine', 'context', 'diagnosis']
ecg_records <N> rows
machine_measurements <N> rows
ecg_context <N> rows, ecg_diagnosis <N> rows
bootstrap finished
```

The `ecg_records` count must match the number of rows in `record_list.csv`. `ecg_diagnosis` is one row
per study, code and source, so it is much larger than the ECG count. On a rerun the same step prints
`prod database already loaded, skipping` before the summary. Duration: 30 to 60 minutes `[approx]`.

## Step 3: Build the cohort

```bash
python3 -m tremor.cohort --env prod
```

This applies the eligibility rules (ED or hospital ECG, no pacemaker, machine measurements present, not
after the date of death), keeps one ECG per patient, and matches up to three controls per case on exact
sex and age within five years. It also writes the cohort flow counts for the figure to
`reports/real/tables/cohort_steps.csv`, with counts from 1 to 10 written as `<11`.

Expected result: five lines of the form

```
[prod] all ECGs: <N>
[prod] ED or hospital ECGs: <N>
[prod] eligible ECGs: <N>
[prod] patients with an index ECG: <N>
[prod] matched cohort: <N>
```

The last of these is `[prod] matched cohort: <N>`. Then the label counts print, with one case and one to
three controls per match group. Duration: 2 to 5 minutes `[approx]`.

## Step 4: Write the waveform path and URL lists

The cohort waveforms are open access, but the full waveform tree is far too large to download. Download
only the records in the cohort. This command reads the cohort's `path` values and writes two files under
`data/` (git-ignored). It prints a count only, never a path or a patient row.

```bash
python3 - <<'PY'
from tremor.db import query

paths = query(
    "SELECT e.path FROM {cohort} c JOIN {ecg_records} e USING (study_id)",
    env="prod",
)["path"].tolist()
with open("data/cohort_waveforms.txt", "w") as fh:
    fh.write("\n".join(paths) + "\n")
with open("data/cohort_waveform_urls.txt", "w") as fh:
    for path in paths:
        for ext in (".hea", ".dat"):
            fh.write(f"https://physionet.org/files/mimic-iv-ecg/1.0/{path}{ext}\n")
print(len(paths), "waveform paths written")
PY
```

Expected result:

```
<N> waveform paths written
```

Duration: under 1 minute `[approx]`.

## Step 5: Download the cohort waveforms

Set your PhysioNet username in a shell variable, then download the URL list from step 4:

```bash
export PHYSIONET_USER=your_physionet_username
wget -N -c -x -nH --cut-dirs=3 --directory-prefix=data/mimic-iv-ecg \
  --user "$PHYSIONET_USER" --ask-password \
  --input-file=data/cohort_waveform_urls.txt
```

`--ask-password` prompts once and keeps the password out of your shell history. The options place each
record at `data/mimic-iv-ecg/files/...`, which is the layout `run_demo --local-dir` expects. `-N -c` makes
a rerun resume and skip files that are already current.

Expected result: one `.hea` and one `.dat` per path. Check the counts:

```bash
find data/mimic-iv-ecg/files -name '*.hea' | wc -l
find data/mimic-iv-ecg/files -name '*.dat' | wc -l
```

Each prints the same `<N>` as step 4. Duration: 30 to 90 minutes `[approx]`. The files take about 120 KB
per record, so a cohort of a few thousand records is under 1 GB `[approx]`.

## Step 6: Compute the per-lead tremor features

```bash
python3 -m tremor.run_demo --env prod --local-dir data/mimic-iv-ecg --limit 100000
```

`--local-dir` points at the folder that holds the downloaded `files/` tree. `--limit` must be larger than
the number of cohort ECGs; 100000 is safely above any cohort for this project. The command writes one row
per study and lead to `prod_tremor_features`. The primary key `(study_id, lead)` makes a rerun skip rows
that are already loaded.

Expected result:

```
<M> feature rows written
```

`M` is about 12 times the number of cohort ECGs, because each ECG contributes up to 12 lead rows.
Duration: 5 to 15 minutes `[approx]`.

## Step 7: Build and store the analysis table

```bash
python3 -m tremor.build_table --env prod
```

This assembles one row per cohort patient from the tabular ECG features, report flags and tremor
summaries, validates it against `analysis_table.ALL_COLUMNS`, and replaces the stored `prod_analysis_table`.

Expected result:

```
<P> patients, <C> cases, <P> rows stored
```

`P` is the cohort size, `C` is the number of cases, and the stored row count equals the patient count
because the table has one row per patient. Duration: 1 to 3 minutes `[approx]`.

Verify that the stored table reads back and passes validation:

```bash
python3 -c "from tremor.build_table import load_analysis_table; from tremor.analysis_table import validate_analysis_table; validate_analysis_table(load_analysis_table('prod')); print('ok')"
```

Expected result:

```
ok
```

## Step 8: Run the analysis

```bash
python3 -m tremor.run_analysis --env prod --part all
```

This runs every part in order: `quality`, `stats`, `effects`, `distribution`, `models`, `checks` and
`figures`. Each part reads the stored analysis table, suppresses counts from 1 to 10, and writes its files
under `reports/real/`. The command prints only file paths, never data values.

Expected result: 22 paths, ending with

```
reports/real/figures/calibration.png
```

The 22 files are three quality outputs, four statistics tables, one effect-size table, one distribution
table, three model outputs, five check tables, and five figures. The cohort flow figure uses
`reports/real/tables/cohort_steps.csv` from step 3. Duration: 5 to 15 minutes `[approx]`.

## Step 9: Check the outputs

```bash
python3 tools/check_outputs.py --root reports/real --part all
```

This checks every expected file, its columns, value ranges, confidence intervals, figure signatures, and
that small counts are suppressed. It names files and columns only, never values, so its output is safe to
paste.

Expected result:

```
ok: cohort, quality, stats, distribution, effects, models, checks, figures outputs look right (23 files checked under reports/real)
```

The 23 files are the 22 analysis outputs plus `reports/real/tables/cohort_steps.csv` from step 3. Duration:
a few seconds `[approx]`.

## Final outputs

After step 9, the run has produced:

| Folder | Contents |
|---|---|
| `reports/real/tables/` | cohort flow, missingness, lead counts, descriptive and comparison tables, effect sizes, distribution summary |
| `reports/real/results/` | model summary, ROC and calibration points, AUC intervals and differences, permutation importance, logistic coefficients, sensitivity |
| `reports/real/figures/` | cohort flow, feature boxplots, lead heatmap, ROC curves, calibration |

Everything under `reports/` is git-ignored and stays on the server. The report and slides take their tables
and figures from these folders.

## Rules while running

- Run these steps as a credentialed person. Coding agents never connect to the database or read `data/`
  (`AGENTS.md`).
- Never commit files under `data/` or `reports/`, and never open or paste a credentials file.
- Share aggregate results only. Counts from 1 to 10 appear as `<11`; never type an unsuppressed small count
  into an issue, the report or the slides.
- If a real-data run fails, do not paste the error into a chat, an issue or an online service. Run the same
  module with `--synthetic` to see whether the code path works, then comment on the issue with the command
  you ran and tag Braxton (`docs/assignments/PHASE2.md`).
