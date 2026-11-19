"""Create the project's GitHub issues: one self-contained, self-serve issue per piece of work.

    python3 tools/create_phase2_issues.py             # preview only (default): prints what it would create
    python3 tools/create_phase2_issues.py --create    # create labels, milestones and issues

Needs the GitHub CLI (`gh`) logged in with access to the repository. Safe to run again: issues whose exact title
already exists are skipped, labels and milestones are reused. Issues are created in dependency order, so
"Blocked by" lines link to real issue numbers, and each issue's own number is filled into its branch name and
pull request text after it is created.

Nobody is pre-assigned. Anyone picks an open issue whose blockers are closed, assigns themselves, and follows it.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

MILESTONES = {
    "2A": ("Phase 2A: Build and refine the dataset", "2026-11-22T23:59:59Z"),
    "2B": ("Phase 2B: Analysis on real data", "2026-11-29T23:59:59Z"),
    "2C": ("Phase 2C: Write-up", "2026-12-05T23:59:59Z"),
}
LABELS = {
    "type: module": ("FBCA04", "Build a code module from a brief, with acceptance tests"),
    "type: data-pipeline": ("1D76DB", "Load, refine, or assemble the real dataset"),
    "type: analysis-run": ("5319E7", "Run finished code on the real data and write up results"),
    "type: writing": ("0E8A16", "Report, slides, documentation"),
    "level: starter": ("C2E0C6", "Good first issue; an LLM can do most of the coding from the brief"),
    "level: intermediate": ("FEF2C0", "Some Python or statistics judgment needed"),
    "level: advanced": ("F9D0C4", "Database, data engineering, or design decisions"),
    "real-data": ("B60205", "Touches credentialed data: follow the real-data rules"),
}
LEVELS = {"starter", "intermediate", "advanced"}
TYPES = {"module", "data-pipeline", "analysis-run", "writing"}

HUB_SETUP = """   ```bash
   cd ~/tremor-signals-ecg && source .venv/bin/activate && export PYTHONPATH=src:tools
   git checkout main && git pull && pip install -r requirements.txt
   ```"""

EM_DASH_CHECK = ("python -c \"import sys; t = open(sys.argv[1], encoding='utf-8').read(); "
                 "print('em dash found' if chr(8212) in t else 'ok')\" FILE")

REAL_DATA_RULES = """## Real-data rules (this issue touches credentialed data)
- Run real-data commands yourself on the JupyterHub, with your own login. Never hand them to a chat LLM or an online agent.
- Never paste real-data output anywhere (chat LLMs, this issue, a pull request): no tables, numbers, figures, screenshots, or error messages from real-data runs. Errors can contain data values.
- What you may paste: the one-line result of `tools/check_outputs.py` (it never prints data), and aggregate counts already written as "<11" when small.
- To get help interpreting a result, run the `--synthetic` version of the same output (identical shape, fake numbers) and ask about that one.
- If a real-data run fails: rerun the same module with `--synthetic`. If that works, comment here with only the command you ran, and tag Braxton.
- Full rules: `docs/assignments/PHASE2.md` and `docs/DATA_GOVERNANCE.md` (PhysioNet prohibits sending credentialed data to third-party services; local models only).
"""


def claim_section(blocked: str, branch_slug: str | None = None) -> str:
    branch = ""
    if branch_slug:
        branch = (f"- **Branch first:** before you change any file, run `git checkout main && git pull && "
                  f"git checkout -b <initials>/<<SELF>>-{branch_slug}` (agents: `agent/<<SELF>>-{branch_slug}`).\n")
    return f"""## Before you start
- **Blocked by:** {blocked}. Start only when every issue listed there is closed.
- **Claim it:** assign yourself (right sidebar, Assignees, "assign yourself", or `gh issue edit <<SELF>> --add-assignee @me`) and comment "Taking this". One person per issue. If you stop, unassign yourself and comment how far you got.
{branch}- **New to the project?** Do the one-time setup in `docs/assignments/HOW_TO_WORK_WITH_AN_LLM.md` Step 1 first.
"""


def pr_section(slug: str, files: list[str], commit: str, pr_title: str, checks_to_paste: list[str]) -> str:
    add = " ".join(files)
    paste = "\n".join(f"   - `{c}`: <paste the last line>" for c in checks_to_paste)
    return f"""## Open a pull request (people and coding agents follow exactly these steps)
1. Be on your own branch for this issue (people: your initials, for example `jm`; agents: `agent`). Create it before you start changing files; `git branch --show-current` shows where you are:
   ```bash
   git checkout -b <initials>/<<SELF>>-{slug}      # once; later use: git checkout <initials>/<<SELF>>-{slug}
   ```
2. Stage only the files this issue lists, then confirm nothing else is staged:
   ```bash
   git add {add}
   git status        # only the files above under "Changes to be committed"
   ```
3. Commit with exactly this message (no AI attribution lines such as Co-Authored-By), check the commit for data and secrets, then push:
   ```bash
   git commit -m "{commit}"
   python tools/check_no_data.py --base origin/main     # must print: ok: N changed files, no data or secrets found
   git push -u origin <initials>/<<SELF>>-{slug}
   ```
   If the check prints anything else, remove the file it names (`git rm --cached FILE`, then `git commit --amend --no-edit`) and run it again.
4. Write the pull request description to a file OUTSIDE the repository, for example `~/pr_<<SELF>>.md`, with this text, filling in the check results:
   ```markdown
   Closes #<<SELF>>

   ## What this changes
   <one or two sentences in your own words>

   ## Checks run (last line of each)
{paste}

   ## Data safety
   - [x] No patient data, query output, or real-data results in this pull request
   - [x] No credentials, `.env`, or `*mysql-password*` files
   - [x] Any AI tool saw only briefs, code, and synthetic data
   ```
5. Open it as a **draft** linked to this issue:
   ```bash
   gh pr create --draft --base main --title "{pr_title}" --body-file ~/pr_<<SELF>>.md
   ```
   Without `gh`: open the link printed by `git push`, paste the description, and choose **Create draft pull request**.
6. Wait for the **pr-check** status on GitHub to turn green. If it fails, fix on the same branch, commit, and `git push` again.
7. When it is green, mark it ready for review (`gh pr ready`, or the **Ready for review** button). Braxton reviews it.
8. **Do not merge.** Braxton reviews and merges (Squash and merge). If he requests changes, commit them on the same branch and push; the pull request updates itself. The issue closes automatically when the pull request is merged.
"""


def agent_section(kind: str) -> str:
    if kind == "code":
        return """## Instructions for a coding agent (copy and paste)
> Read `AGENTS.md`, then GitHub issue #<<SELF>> in full. Do exactly the Steps. Create or change only the files the issue lists; never edit any test. Run every command under "Checks" and keep fixing the code until each one gives the expected result. Then follow "Open a pull request" exactly: a draft pull request whose description starts with "Closes #<<SELF>>" and includes the check results. Do not merge. Use only synthetic data and synthetic test fixtures; never connect to the real database, read files under `data/` or `reports/real/`, or print real data.
"""
    if kind == "code+real":
        return """## Instructions for a coding agent (copy and paste)
> Read `AGENTS.md`, then GitHub issue #<<SELF>> in full. Write the code and tests the Steps describe, using synthetic fixtures only; never connect to the real database, read files under `data/` or `reports/real/`, or print real data. Run the offline Checks (the pytest commands) until they pass, then follow "Open a pull request" exactly (draft, "Closes #<<SELF>>"). Do not merge. Stop there: a person runs the real-data steps on the JupyterHub after Braxton merges.
"""
    return """## Coding agents
This issue is done by a person. Do not hand its real-data steps to an LLM agent.
"""


def checks_section(checks: list[tuple[str, str]]) -> str:
    rows = "\n".join(f"| `{c}` | {e} |" for c, e in checks)
    return f"""## Checks (run all of them; each must give the expected result)
| Command | Expected |
|---|---|
{rows}
"""


def render(i: dict) -> str:
    parts = [
        f"## What and why\n{i['what']}\n",
        f"**Level:** {i['level']}  \n**Rough effort:** {i['effort']}  \n**Target date:** {i['target']}\n",
        claim_section(i["blocked_text"], i["pr"]["slug"] if i.get("pr") and i["type"] != "module" else None),
        REAL_DATA_RULES if i.get("real") else "",
        "## Tools (use exactly these)\n" + "\n".join(f"- **{t}**: {why}" for t, why in i["tools"]) + "\n",
        "## Files\n" + i["files"] + "\n",
        "## Steps\n" + i["steps"].strip() + "\n",
        checks_section(i["checks"]),
        "## Expected results\n" + i["expected"].strip() + "\n",
        "## Done when\n" + "\n".join(f"- [ ] {d}" for d in i["done"]) + "\n",
    ]
    if i.get("pr"):
        parts.append(pr_section(**i["pr"]))
    else:
        parts.append("## Closing this issue\nNo pull request: this issue produces results or writing, not code. "
                     "Close it with a comment that contains the check results above and a one-line note of where "
                     "the result was written (for example, the report section).\n")
    parts.append(agent_section(i["agent"]))
    return "\n".join(p for p in parts if p)


def module(key, title, brief, module_file, test, passed, slug, what, tools, level, effort, blocked, blocked_text,
           tryit=None, part=None, expected=""):
    checks = [
        (f"pytest -q {test}", f"**{passed} passed** (0 failed, 0 skipped)"),
        ("pytest -q", "0 failed (other modules' tests may be skipped)"),
        ("python -m compileall -q src tools", "prints nothing"),
        (EM_DASH_CHECK.replace("FILE", module_file), "`ok`"),
    ]
    if tryit:
        checks.append((tryit, "runs without errors and prints the files it wrote"))
    if part:
        checks.append((f"python tools/check_outputs.py --root reports --part {part} --synthetic",
                       f"`ok: {part} outputs look right ...`"))
    steps = f"""
1. Get ready on the JupyterHub terminal (or your laptop copy):
{HUB_SETUP}
   Then create your branch: `git checkout -b <initials>/<<SELF>>-{slug}` (agents: `agent/<<SELF>>-{slug}`).
2. Confirm the tests are waiting for you: `pytest -q {test}` prints **1 skipped**.
3. Build the module from the brief. Either:
   - **Chat LLM:** `python tools/llm_bundle.py {brief}` writes one file to `~/llm_bundles/`. Attach it to your LLM with the prompt in `docs/assignments/HOW_TO_WORK_WITH_AN_LLM.md` Step 4, then save the reply as `{module_file}`.
   - **Coding agent:** paste the agent instructions at the bottom of this issue.
4. Run `pytest -q {test}`. If anything fails, give the full output and your file back to the LLM with the fix prompt (how-to Step 6). Repeat until every test passes. Never edit the test file.
5. Run every command in **Checks** below.
6. Read your file once, and ask your LLM to explain any part you do not understand. You will describe this piece in the report.
7. Open the pull request (section below).
"""
    return {
        "key": key, "title": f"[{key}] {title}", "milestone": "2A", "type": "module", "level": level,
        "effort": effort, "target": "Sun Nov 22", "blocked": blocked, "blocked_text": blocked_text,
        "what": what, "tools": tools,
        "files": f"- Create: `{module_file}`\n- Brief (read it): `{brief}`\n"
                 f"- Acceptance tests (already written, do not edit): `{test}`\n- Do not change any other file.",
        "steps": steps, "checks": checks, "expected": expected or "All checks pass.",
        "done": [f"`pytest -q {test}` shows {passed} passed", "Every command in Checks gives its expected result",
                 "Draft pull request opened with `Closes #<<SELF>>`, checks green, marked ready",
                 "Braxton approved and merged it"],
        "pr": {"slug": slug, "files": [module_file], "commit": title, "pr_title": title,
               "checks_to_paste": [c for c, _ in checks] + ["python tools/check_no_data.py --base origin/main"]},
        "agent": "code",
    }


PANDAS = ("pandas", "tables: filtering, joining, group-by counts, reading and writing CSV")
NUMPY = ("numpy", "arrays, missing values (NaN), random resampling")
SCIPY = ("scipy (`scipy.stats`)", "statistical tests and p-value adjustment")
MPL = ("matplotlib", "figures, built with `matplotlib.figure.Figure` only (never `pyplot`)")
SKLEARN = ("scikit-learn", "models, grouped splits, AUC, ROC and calibration curves")
DB = ("MySQL via `tremor.db`", "all database access (`query`, `get_conn`, `render` with `{table}` placeholders); parameterized SQL only")
CHECKER = ("`tools/check_outputs.py`", "checks the output files against their expected shape without printing data")

ISSUES: list[dict] = [
    # ---------------- modules (from briefs; synthetic data only) ----------------
    module("M01", "Add tabular ECG features and report flags", "docs/briefs/001-tabular.md", "src/tremor/tabular.py",
           "tests/test_tabular.py", 10, "tabular",
           "Turn each ECG's machine measurements into clean standard features (heart rate, PR, QRS, QT, QTc, axes) and "
           "its automated report text into yes/no flags (pacemaker, atrial fibrillation, and others). Everything "
           "downstream (cohort exclusions, the analysis table, statistics, models) uses these.",
           [PANDAS, NUMPY, DB], "starter", "2 to 4 hours", [], "nothing",
           expected="All 10 acceptance tests pass. For the normal test ECG: heart rate 60 bpm, PR 150 ms, P 100 ms, "
                    "QRS 90 ms, QT 400 ms, QTc 400 ms. Impossible or placeholder values (such as 29999) become missing "
                    "instead of errors. `UNIT_MS` is 1.0: MIMIC-IV-ECG stores the intervals in milliseconds."),
    module("M02", "Add case versus control statistics", "docs/briefs/002-stats.md", "src/tremor/stats.py",
           "tests/test_stats.py", 12, "stats",
           "Produce the descriptive tables (medians and quartiles, percentages) and the case versus control tests "
           "(Mann-Whitney U, chi-square or Fisher, Benjamini-Hochberg adjustment) for the report's Table 1 and Table 2.",
           [PANDAS, NUMPY, SCIPY, CHECKER], "starter", "2 to 4 hours", [], "nothing",
           tryit="python -m tremor.stats --synthetic", part="stats",
           expected="On the synthetic table (60 cases, 180 controls): `compare_continuous.csv` has 14 rows (age, 9 ECG "
                    "features, 4 tremor features) and `compare_categorical.csv` has 6 rows (sex, 5 flags). After "
                    "adjustment, the three tremor power variables are significant. `t_axis` also comes out "
                    "significant purely by chance on this fake data, a good example of why the report gives effect "
                    "sizes as well as p-values. Synthetic numbers are fake: never report them."),
    module("M03", "Add the per-ECG tremor summary across independent leads", "docs/briefs/003-waveform-summary.md",
           "src/tremor/waveform_summary.py", "tests/test_waveform_summary.py", 9, "waveform-summary",
           "Combine the 12 per-lead tremor measurements of each ECG into one row (medians over the 8 independent "
           "leads, plus the number of usable leads). This is how waveform information enters the analysis table.",
           [PANDAS, NUMPY], "starter", "1 to 3 hours", [], "nothing",
           expected="All 9 acceptance tests pass, including an end-to-end test that runs the existing `features.py` "
                    "on a synthetic ECG with a 5 Hz tremor and finds a median peak near 5 Hz."),
    module("M04", "Add model training and evaluation with grouped splits", "docs/briefs/004-modeling.md",
           "src/tremor/modeling.py", "tests/test_modeling.py", 10, "modeling",
           "Train logistic regression and gradient boosting on standard ECG features alone and with the tremor "
           "features added, keeping patients and match groups apart, and evaluate on a held-out test set. This "
           "answers the main research question.",
           [PANDAS, NUMPY, SKLEARN, CHECKER], "intermediate", "3 to 5 hours", [], "nothing",
           tryit="python -m tremor.modeling --synthetic", part="models",
           expected="`summary.csv` has 4 rows (2 feature sets x 2 models). On the default synthetic table, test AUC "
                    "is about 0.4 to 0.5 with standard features and about 0.6 with the tremor features added, because "
                    "the fake data has a built-in tremor difference. The tests themselves use a stronger synthetic "
                    "effect and require a gain of more than 0.15 AUC."),
    module("M05", "Add report figure functions", "docs/briefs/005-plots.md", "src/tremor/plots.py",
           "tests/test_plots.py", 10, "plots",
           "One function per report figure: cohort flow, feature boxplots, per-lead tremor heatmap, ROC curves, "
           "calibration. When the real results exist, each figure is one command away.",
           [PANDAS, NUMPY, MPL, CHECKER], "starter", "2 to 4 hours", [], "nothing",
           tryit="python -m tremor.plots --synthetic", part="figures",
           expected="Five PNG files in `reports/figures/`, readable in black and white (cases hatched). If issue M04 "
                    "is not merged yet, `roc_curves.png` and `calibration.png` are skipped with a message and the "
                    "check reports those two as missing: that is expected until M04 is merged."),
    module("M06", "Add data quality checks and small-count suppression", "docs/briefs/006-quality.md",
           "src/tremor/quality.py", "tests/test_quality.py", 9, "quality",
           "Measure how complete the data is (missing values by group, usable ECG leads) and provide the "
           "small-count suppression (\"<11\") that every shared real-data table passes through.",
           [PANDAS, NUMPY, MPL, CHECKER], "starter", "1 to 3 hours", [], "nothing",
           tryit="python -m tremor.quality --synthetic", part="quality",
           expected="On the synthetic table: 0 to about 8 percent missing per variable, and most ECGs have all 8 leads "
                    "usable (about 160 of 180 controls and 53 of 60 cases). In `lead_counts.csv`, counts from 1 to 10 "
                    "appear as \"<11\"."),
    module("M07", "Add bootstrap effect sizes for group differences", "docs/briefs/007-effect-sizes.md",
           "src/tremor/effect_sizes.py", "tests/test_effect_sizes.py", 9, "effect-sizes",
           "Report how much cases and controls differ (difference in medians) with a 95 percent bootstrap confidence "
           "interval, not just a p-value.",
           [PANDAS, NUMPY, CHECKER], "starter", "1 to 2 hours", [], "nothing",
           tryit="python -m tremor.effect_sizes --synthetic", part="effects",
           expected="`effect_sizes.csv` has 7 rows. On the synthetic table, the intervals for the four tremor features "
                    "exclude zero (`ci_excludes_zero` True) and those for QTc, heart rate and QRS include zero."),
    module("M08", "Add model uncertainty, importance, and sensitivity checks", "docs/briefs/008-model-checks.md",
           "src/tremor/model_checks.py", "tests/test_model_checks.py", 10, "model-checks",
           "Add a 95 percent interval for each AUC, a paired bootstrap test of whether the tremor features improve "
           "AUC, the features the models rely on, and sensitivity subsets (no atrial fibrillation, all 8 leads).",
           [PANDAS, NUMPY, SKLEARN, CHECKER], "intermediate", "2 to 4 hours", ["M04"], "<<M04>> (one test uses `modeling.py`)",
           tryit="python -m tremor.model_checks --synthetic --n-resamples 200", part="checks",
           expected="Five CSV files in `reports/results/`. `auc_ci.csv` has 4 rows and `auc_difference.csv` 2 rows. "
                    "On the synthetic data the tremor features rank near the top of the permutation importance."),
    module("M09", "Add the distribution summary (mean, SD, percentiles, skewness, kurtosis)",
           "docs/briefs/009-distribution.md", "src/tremor/distribution.py", "tests/test_distribution.py", 11,
           "distribution",
           "Describe the shape of each continuous variable by group: mean, standard deviation, 5th and 95th "
           "percentiles, skewness and excess kurtosis, with a flag for strongly skewed variables. This documents in "
           "the Methods why the main comparisons use medians and Mann-Whitney U, and gives mean and SD for "
           "near-symmetric variables such as age. It never reports a minimum or maximum (on real data those are "
           "single patients' values), and it reports only `n` for groups with fewer than 11 values.",
           [PANDAS, NUMPY, ("scipy (`scipy.stats`)", "`skew` and `kurtosis` with `bias=False`"), CHECKER],
           "starter", "1 to 2 hours", [], "nothing",
           tryit="python -m tremor.distribution --synthetic", part="distribution",
           expected="`distribution.csv` has 28 rows (14 variables x 2 groups, control first). On the synthetic table "
                    "age is about 75 with SD about 9 in both groups and no ECG interval is flagged `skewed`, while "
                    "`tremor_band_power_median` is flagged in both groups (skewness about 1.6 in controls) and "
                    "`tremor_rel_power_max` in cases has excess kurtosis far above 0. That is the pattern the Methods "
                    "sentence describes: intervals roughly symmetric, tremor power right-skewed. Synthetic numbers "
                    "are fake: never report them."),
]

ISSUES += [
    # ---------------- data pipeline (real data; advanced) ----------------
    {
        "key": "D01", "title": "[D01] Load the credentialed data into the prod tables and verify it", "milestone": "2A",
        "type": "data-pipeline", "level": "advanced", "effort": "2 to 3 hours", "target": "Wed Nov 18",
        "blocked": [], "blocked_text": "nothing", "real": True, "agent": "code+real",
        "what": "Load MIMIC-IV-ECG and the credentialed MIMIC-IV-ECG-Ext-ICD into the `prod_` tables of the shared "
                "database and verify them, so every later step runs on real data.",
        "tools": [DB, PANDAS],
        "files": "- Change if needed: `src/tremor/load_full.py`\n- Add: a synthetic test in `tests/test_load_full.py` "
                 "that pins the real Ext-ICD diagnosis-list format\n- Never commit anything under `data/`.",
        "steps": """
1. On the server, place `record_list.csv` and `machine_measurements.csv` (MIMIC-IV-ECG, open access) and `records_w_diag_icd10.csv` (Ext-ICD, credentialed) under `data/` (never committed).
2. Look at the Ext-ICD header and the shape of one diagnosis-list cell on the server. Do not copy any value anywhere. Write a synthetic test with a made-up cell in the same format, and make `load_full.parse_code_list` pass it.
3. Open the pull request for the parser test and any fix (section below). After Braxton merges it:
4. Load: `python -m tremor.bootstrap --steps prod cohort summary --confirm-credentialed`
5. Comment here with aggregate row counts per `prod_` table (counts under 11 as "<11"), and confirm `docs/DATA_DICTIONARY.md` records that the machine-measurement intervals are milliseconds and the axes degrees.
6. Confirm with the instructor or admin who can read the `prod_*` tables. Record the answer here.
""",
        "checks": [("pytest -q tests/test_load_full.py", "all passed, including the new format test"),
                   ("pytest -q", "0 failed"),
                   ("python -m tremor.bootstrap --steps summary --env prod", "prints row counts for every `prod_` table; none are 0 except tables filled by later issues (cohort, tremor_features, analysis_table)")],
        "expected": "`prod_ecg_records` matches the number of rows in `record_list.csv`; `prod_machine_measurements` is "
                    "close to it; `prod_ecg_context` and `prod_ecg_diagnosis` are filled from Ext-ICD; at least one "
                    "subject has a `G20%` code.",
        "done": ["Format test merged", "Prod tables loaded and aggregate counts commented here", "Access question answered here"],
        "pr": {"slug": "load-full", "files": ["src/tremor/load_full.py", "tests/test_load_full.py"],
               "commit": "Pin the Ext-ICD diagnosis list format with a test", "pr_title": "Pin the Ext-ICD diagnosis list format with a test",
               "checks_to_paste": ["pytest -q", "python tools/check_no_data.py --base origin/main"]},
    },
    {
        "key": "D02", "title": "[D02] Finalize the report-flag phrases from the real report vocabulary", "milestone": "2A",
        "type": "data-pipeline", "level": "intermediate", "effort": "1 to 2 hours", "target": "Fri Nov 20",
        "blocked": ["D01", "M01"], "blocked_text": "<<D01>>, <<M01>>", "real": True, "agent": "code+real",
        "what": "Make the automated report flags match how the real machine reports are worded (for example, "
                "\"wandering atrial pacemaker\" is a rhythm, not a device), so the pacemaker exclusion and flag "
                "comparisons are right.",
        "tools": [DB, PANDAS],
        "files": "- Change: `src/tremor/tabular.py` (`REPORT_FLAGS` only)\n- Change: `tests/test_tabular.py`: add, never "
                 "remove, one test case per new phrase (allowed for this issue only)\n- Change: `docs/DATA_DICTIONARY.md` "
                 "(a short note on the decision)",
        "steps": """
1. On the server, list the distinct report statements in `report_0` to `report_17` (statement text and count only, no IDs) that contain any of: paced, pacemaker, pacing, fibrillation, afib, flutter, bundle branch, rbbb, lbbb, qt, hypertrophy, lvh, rvh.
2. For each flag, decide the include and exclude phrases. Note how common atrial flutter statements are; tremor can mimic flutter, so record it as a candidate sensitivity check.
3. Update `REPORT_FLAGS`, add a test case per new phrase, and note the decision in `docs/DATA_DICTIONARY.md` (phrases only; frequencies under 11 as "<11").
4. Open the pull request (section below).
""",
        "checks": [("pytest -q tests/test_tabular.py", "all passed (the original 10 plus your new cases)"),
                   ("pytest -q", "0 failed")],
        "expected": "Each flag's phrases cover the device or condition statements you found and exclude the look-alike "
                    "rhythm statements.",
        "done": ["`REPORT_FLAGS` updated with tests", "Pull request merged by Braxton"],
        "pr": {"slug": "report-flags", "files": ["src/tremor/tabular.py", "tests/test_tabular.py", "docs/DATA_DICTIONARY.md"],
               "commit": "Finalize report flag phrases from the real report vocabulary",
               "pr_title": "Finalize report flag phrases from the real report vocabulary",
               "checks_to_paste": ["pytest -q", "python tools/check_no_data.py --base origin/main"]},
    },
    {
        "key": "D03", "title": "[D03] Build cohort v2 with diagnosis-linked case ECGs", "milestone": "2A",
        "type": "data-pipeline", "level": "advanced", "effort": "3 to 5 hours", "target": "Fri Nov 20",
        "blocked": ["D01", "D02"], "blocked_text": "<<D01>>, <<D02>>", "real": True, "agent": "code+real",
        "what": "Build the final matched cohort on the real data, with documented decisions and the step counts for "
                "the cohort flow figure. **Decision needed:** confirm the case-ECG timing rule with Braxton before "
                "the pull request is marked ready.",
        "tools": [DB, PANDAS, NUMPY, CHECKER],
        "files": "- Change: `src/tremor/cohort.py`\n- Add tests: `tests/test_cohort.py`\n- Change: `docs/COHORT_DEFINITION.md`\n"
                 "- Output (server only, never committed): `reports/real/tables/cohort_steps.csv`",
        "steps": """
1. **Case ECG timing (decision).** The current prod query takes each patient's earliest ED or hospital ECG, which can come before Parkinson's is ever coded. Recommended: for cases, the earliest ED or hospital ECG from a stay where a `G20%` code is linked to that ECG in `ecg_diagnosis`; for controls, the earliest ED or hospital ECG. Confirm with Braxton.
2. `G20%` includes the newer ICD-10-CM subcodes (G20.A1, G20.B2, and so on).
3. **Control exclusions:** no `G20%` or `G25%` code in any Ext-ICD linked stay (and, if MIMIC-IV `hosp` diagnoses are loaded, none anywhere).
4. **ECG exclusions before matching:** `flag_pacemaker`, ECGs with no machine measurements, ECGs after the date of death.
5. **Matching:** sex exact, age within 5 years, up to 3 controls per case, seed 0 (existing `match_controls`). MIMIC caps ages above 89.
6. Add tests for `match_controls` with synthetic frames: no cases, one case, a case with no eligible controls, fewer controls than the ratio. Document the decisions in `docs/COHORT_DEFINITION.md`.
7. Make the cohort step write `reports/real/tables/cohort_steps.csv` with columns `step,count` in order (all ECGs, ED or hospital ECGs, after exclusions, one ECG per patient, matched cohort), with counts under 11 written as "<11".
8. Open the pull request (section below). After it is merged, build the prod cohort on the server and run the real-data check.
""",
        "checks": [("pytest -q tests/test_cohort.py", "all passed"), ("pytest -q", "0 failed"),
                   ("python tools/check_outputs.py --root reports/real --part cohort", "`ok: cohort outputs look right ...` (run on the server after the build)")],
        "expected": "Each case has 1 to 3 controls of the same sex within 5 years of age; the step counts never increase "
                    "from one step to the next; every case ECG comes from a stay with a `G20%` code (if that rule is chosen).",
        "done": ["Decisions documented and confirmed by Braxton", "Tests merged", "Prod cohort built",
                 "Real-data check comment posted (the `ok` line only)"],
        "pr": {"slug": "cohort-v2", "files": ["src/tremor/cohort.py", "tests/test_cohort.py", "docs/COHORT_DEFINITION.md"],
               "commit": "Build cohort v2 with diagnosis-linked case ECGs", "pr_title": "Build cohort v2 with diagnosis-linked case ECGs",
               "checks_to_paste": ["pytest -q", "python tools/check_no_data.py --base origin/main"]},
    },
    {
        "key": "D04", "title": "[D04] Download the cohort waveforms and compute per-lead tremor features", "milestone": "2A",
        "type": "data-pipeline", "level": "advanced", "effort": "2 to 4 hours plus download time", "target": "Sat Nov 21",
        "blocked": ["D03"], "blocked_text": "<<D03>>", "real": True, "agent": "code+real",
        "what": "Compute the 3 to 12 Hz tremor features for every ECG in the cohort, from a local copy of just the "
                "cohort's waveform files.",
        "tools": [("wfdb", "reading WFDB records"), NUMPY, ("scipy (`scipy.signal`)", "the existing filtering and spectral code in `features.py`"), PANDAS, DB],
        "files": "- Change: `src/tremor/run_demo.py` (add a `--local-dir` option) or add `src/tremor/run_features.py`\n"
                 "- Add a test with a synthetic WFDB record written to a temporary folder\n- Waveforms live under `data/` (never committed)",
        "steps": """
1. Add the local-directory option so `record_features` can read records from disk, with a test that writes a small synthetic record with `wfdb.wrsamp` into a temporary folder and reads it back.
2. Open the pull request (section below). After it is merged:
3. On the server, export the cohort's waveform paths (the `path` column of `record_list`) to a file list (not committed), and download only those `.hea` and `.dat` files into `data/mimic-iv-ecg/files/` (MIMIC-IV-ECG waveforms are open access).
4. Run feature extraction against the local copy to fill `prod_tremor_features` (one row per study and lead).
5. Comment here with the number of records processed and failed (aggregate only).
""",
        "checks": [("pytest -q", "0 failed, including the new local-record test"),
                   ("python -m tremor.bootstrap --steps summary --env prod", "`tremor_features` has about 12 rows per cohort ECG")],
        "expected": "Almost every cohort ECG gets 12 lead rows; failures are a small minority and are counted.",
        "done": ["Local-read test merged", "`prod_tremor_features` filled", "Processed and failed counts commented"],
        "pr": {"slug": "local-waveforms", "files": ["src/tremor/run_demo.py", "tests/test_features.py"],
               "commit": "Read cohort waveforms from a local copy", "pr_title": "Read cohort waveforms from a local copy",
               "checks_to_paste": ["pytest -q", "python tools/check_no_data.py --base origin/main"]},
    },
    {
        "key": "D05", "title": "[D05] Build the real analysis table", "milestone": "2A",
        "type": "data-pipeline", "level": "advanced", "effort": "2 to 4 hours", "target": "Sun Nov 22",
        "blocked": ["D03", "D04", "M01", "M03"], "blocked_text": "<<D03>>, <<D04>>, <<M01>>, <<M03>>", "real": True,
        "agent": "code+real",
        "what": "Assemble the one-row-per-patient analysis table (`docs/ANALYSIS_TABLE.md`) from the real data and store "
                "it in the database, so every analysis reads the same table.",
        "tools": [DB, PANDAS],
        "files": "- Add: `src/tremor/build_table.py`, `tests/test_build_table.py`\n- Change: `src/tremor/db.py` "
                 "(`TABLES`), `sql/schema_full.sql` (new `{analysis_table}`)",
        "steps": """
1. `build_analysis_table(conn, env)`: cohort rows, then `tabular.load_tabular`, `derive_features`, `flag_reports`, `assemble`, then `waveform_summary.summarize_leads` on the `tremor_features` rows, left-joined on `study_id`, then `validate_analysis_table`.
2. Store the result in a new `analysis_table` database table (added to `TABLES` and the schema so it gets the `prod_` prefix), and add `load_analysis_table(env)` to read it back with each person's own login.
3. Test with synthetic frames and a fake connection (no database).
4. Open the pull request (section below). After it is merged, build the table on the server.
""",
        "checks": [("pytest -q tests/test_build_table.py", "all passed"), ("pytest -q", "0 failed"),
                   ("python -c \"from tremor.build_table import load_analysis_table; from tremor.analysis_table import validate_analysis_table; validate_analysis_table(load_analysis_table('prod')); print('ok')\"",
                    "`ok` (run on the server after the build; prints no data)")],
        "expected": "One row per cohort patient with every column in `ALL_COLUMNS`; validation passes.",
        "done": ["Builder and tests merged", "Real table built and validated (comment the `ok`)"],
        "pr": {"slug": "build-table", "files": ["src/tremor/build_table.py", "tests/test_build_table.py", "src/tremor/db.py", "sql/schema_full.sql"],
               "commit": "Build and store the real analysis table", "pr_title": "Build and store the real analysis table",
               "checks_to_paste": ["pytest -q", "python tools/check_no_data.py --base origin/main"]},
    },
    {
        "key": "D06", "title": "[D06] Add the run_analysis command for real-data runs", "milestone": "2A",
        "type": "data-pipeline", "level": "advanced", "effort": "3 to 5 hours", "target": "Sun Nov 22",
        "blocked": ["D05", "M02", "M04", "M05", "M06", "M07", "M08"],
        "blocked_text": "<<D05>> and the modules it runs (<<M02>>, <<M04>>, <<M05>>, <<M06>>, <<M07>>, <<M08>>; a part can be added as soon as its module is merged)",
        "real": True, "agent": "code+real",
        "what": "One command that runs any part of the analysis on the real table and writes suppressed outputs, so "
                "nobody writes database code to analyze: `python -m tremor.run_analysis --env prod --part stats`.",
        "tools": [PANDAS, ("the team's modules", "quality, stats, effect_sizes, modeling, model_checks, plots"), CHECKER],
        "files": "- Add: `src/tremor/run_analysis.py`, `tests/test_run_analysis.py`\n- Do not change any other file. "
                 "(`reports/` is already ignored by git and blocked by the pull request check.)",
        "steps": """
1. Parts: `quality`, `stats`, `effects`, `models`, `checks`, `figures`, `all`. Each calls the same functions as that module's `--synthetic` main, on `load_analysis_table(env)`, and writes to `reports/real/tables/`, `reports/real/results/`, `reports/real/figures/` with exactly the files and columns in `tools/check_outputs.py` `CONTRACT`. The figures part reads `reports/real/tables/cohort_steps.csv` for the cohort flow.
2. Pass every count column named in `CONTRACT` through `quality.suppress_small_counts` before writing.
3. Print only file paths and the `check_outputs` result, never tables.
4. Test each part with the synthetic table by monkeypatching `load_analysis_table`, and run `check_outputs` on the test output.
5. Open the pull request (section below). After it is merged, run `--part all` on the server.
""",
        "checks": [("pytest -q tests/test_run_analysis.py", "all passed"), ("pytest -q", "0 failed"),
                   ("python -m tremor.run_analysis --env prod --part all && python tools/check_outputs.py --root reports/real --part all",
                    "`ok: cohort, quality, stats, effects, models, checks, figures outputs look right ...` (on the server)")],
        "expected": "Every real-data output matches the contract, with suppression applied.",
        "done": ["Command and tests merged", "Real `--part all` run passes `check_outputs` (comment the `ok` line)",
                 "Team told in the channel that Phase 2B issues are unblocked"],
        "pr": {"slug": "run-analysis", "files": ["src/tremor/run_analysis.py", "tests/test_run_analysis.py"],
               "commit": "Add run_analysis command for real-data runs", "pr_title": "Add run_analysis command for real-data runs",
               "checks_to_paste": ["pytest -q", "python tools/check_no_data.py --base origin/main"]},
    },
]


def run_issue(key, title, parts, what, blocked, blocked_text, level, effort, target, steps_extra, expected, done):
    checks = []
    for part in parts:
        checks += [(f"python -m tremor.run_analysis --env prod --part {part}", "runs without errors and lists the files written"),
                   (f"python tools/check_outputs.py --root reports/real --part {part}", f"`ok: {part} outputs look right ...`")]
    steps = f"""
1. On the JupyterHub terminal:
{HUB_SETUP}
2. Run each command in **Checks** below, in order. Each `check_outputs` line must print `ok: ...`. If one prints PROBLEMS, stop and follow the real-data rules for failures.
{steps_extra.strip()}
"""
    return {
        "key": key, "title": f"[{key}] {title}", "milestone": "2B", "type": "analysis-run", "level": level,
        "effort": effort, "target": target, "blocked": blocked, "blocked_text": blocked_text, "real": True,
        "agent": "person", "what": what,
        "tools": [("`tremor.run_analysis`", "runs the analysis on the real table (pandas, numpy, scipy, scikit-learn and matplotlib inside)"),
                  CHECKER, ("JupyterLab", "open the output files on the server")],
        "files": f"- Reads: the real analysis table (through `run_analysis`)\n- Writes (server only, never committed): `reports/real/`\n"
                 f"- No repository files change.",
        "steps": steps, "checks": checks,
        "expected": expected, "done": done,
    }


ISSUES += [
    run_issue("R01", "Review data quality on the real analysis table", ["quality"],
              "Know how complete the real data is before anyone interprets results, and write the data-quality paragraph.",
              ["D06", "M06"], "<<D06>>, <<M06>>", "starter", "about 1 hour", "Tue Nov 24",
              """3. Open `reports/real/tables/missingness.csv`, `lead_counts.csv` and `reports/real/figures/missingness.png` in JupyterLab.
4. Note which variables have more than 10 percent missing values, whether missingness differs between cases and controls, and how many ECGs had all 8 leads usable.
5. If one group has far more missing values for a variable, comment here in words only (no numbers) and tag Braxton.
6. Write a short data-quality paragraph in the report, in your own words, aggregate numbers only.""",
              "A missingness table with one row per variable and a lead-count table with 9 rows. Counts from 1 to 10 show as \"<11\".",
              ["`check_outputs` ok line commented here", "Data-quality paragraph in the report", "Missingness figure placed in the report"]),
    run_issue("R02", "Run the group comparisons and effect sizes on the real data", ["stats", "effects"],
              "Produce Table 1 (who is in the cohort) and Table 2 (how cases and controls differ), and write those results.",
              ["D06", "M02", "M07"], "<<D06>>, <<M02>>, <<M07>>", "intermediate", "about 2 hours", "Wed Nov 25",
              """3. Open the CSVs in `reports/real/tables/` in JupyterLab.
4. Table 1: age (median, IQR) and sex (percent male) by group, with group sizes. Table 2: each ECG and tremor feature with median (IQR) by group, adjusted p-value, and median difference with its 95 percent interval; report-flag percentages by group.
5. Write the results paragraph in your own words: which variables differ after adjustment, in which direction and by how much. Age and sex should be similar by design (matched). No causal claims.
6. For interpretation help, run `python -m tremor.stats --synthetic` and `python -m tremor.effect_sizes --synthetic` and ask your LLM about those fake versions.""",
              "Fourteen continuous and six categorical variables compared; adjusted p-values between 0 and 1; one effect-size row per variable in `EFFECT_VARIABLES`. Whatever the real differences turn out to be, report them as found, including no difference.",
              ["Both `check_outputs` ok lines commented here", "Table 1 and Table 2 in the report", "Results paragraph in the report"]),
    run_issue("R03", "Run the models and model checks on the real data", ["models", "checks"],
              "Answer the main research question (do tremor features improve discrimination over standard ECG features?) and write the model results.",
              ["D06", "M04", "M08"], "<<D06>>, <<M04>>, <<M08>>", "intermediate", "about 2 hours", "Wed Nov 25",
              """3. Open the CSVs in `reports/real/results/` in JupyterLab.
4. Main table: 4 rows (2 feature sets x 2 models) with test AUC and 95 percent interval, sensitivity, specificity, precision. Main comparison: the AUC difference (standard plus tremor minus standard) for each model, with interval and p-value. Supporting: the top 5 features by permutation importance, and whether the sensitivity subsets agree.
5. Write the results paragraph in your own words. A null result (no improvement) is a valid finding; say so plainly.
6. For interpretation help, run `python -m tremor.model_checks --synthetic --n-resamples 200` and ask your LLM about the fake version.""",
              "Four model rows with AUCs between 0 and 1 and intervals with low below high; two paired comparisons. The real AUCs may be anywhere: report them as they are.",
              ["Both `check_outputs` ok lines commented here", "Results table and comparison in the report", "Results paragraph in the report"]),
    run_issue("R04", "Produce the final figures from the real data", ["figures"],
              "Build every report and slide figure from the real results.",
              ["D06", "M05"], "<<D06>>, <<M05>>", "starter", "1 to 2 hours", "Sat Nov 28",
              """3. Look at each PNG in `reports/real/figures/` (cohort flow, feature boxplots, lead heatmap, ROC curves, calibration; the missingness figure comes from the quality part). Use grayscale print preview: cases and controls must still be distinguishable.
4. Confirm the cohort flow shows no count under 11 (they appear as "<11").
5. Write a one or two sentence caption per figure: what it shows and the group sizes.
6. Download the figures from JupyterLab and place them in the report and slides. They never go on GitHub.""",
              "Five valid PNG figures that match the tables from R01 to R03.",
              ["`check_outputs` ok line commented here", "Figures with captions in the report and slides"]),
]

WRITING_TOOLS = [("the team's report document", "where the report is written (not the repository)"),
                 ("`docs/` in the repository", "the source for methods: cohort, analysis table, modeling plan")]

ISSUES += [
    {
        "key": "W01", "title": "[W01] Draft the report background and methods", "milestone": "2C", "type": "writing",
        "level": "starter", "effort": "about 3 hours", "target": "Sun Nov 29", "blocked": [],
        "blocked_text": "nothing (can start now; update the cohort part after <<D03>>)", "agent": "person",
        "what": "Write the parts of the report that do not depend on results, so only results remain at the end.",
        "tools": WRITING_TOOLS,
        "files": "- No repository files change.",
        "steps": """
1. Background and introduction, from the proposal: tremor artifact on ECGs, why it could matter, the research question.
2. Methods from `docs/COHORT_DEFINITION.md`, `docs/ANALYSIS_TABLE.md` and `docs/MODELING_PLAN.md`: data sources, case and control definitions (ICD-10 G20), matching (sex, age within 5 years, up to 3 controls), one ECG per patient, ECG features, tremor features, statistical tests (Mann-Whitney U, chi-square or Fisher, Benjamini-Hochberg, bootstrap intervals), the two models, grouped splits, metrics.
3. Placeholders for results: "[Figure 1: cohort flow]", "[Table 1]", "[N cases]", and so on.
4. Limitations already known: diagnosis codes, ECG timing, retrospective single-center data, machine-read report flags, multiple comparisons.
5. Tell the team in the channel if the methods text and the code disagree anywhere.
""",
        "checks": [("Read the methods against `docs/` once", "every method in the text exists in the code or docs")],
        "expected": "Background, methods and limitations drafted, with placeholders only where results go.",
        "done": ["Sections drafted in the report", "Methods checked against the docs"],
    },
    {
        "key": "W02", "title": "[W02] Write the results and discussion and assemble the report", "milestone": "2C",
        "type": "writing", "level": "intermediate", "effort": "about 3 hours", "target": "draft Wed Dec 2, final Fri Dec 4",
        "blocked": ["W01", "R01", "R02", "R03", "R04"], "blocked_text": "<<W01>>, <<R01>>, <<R02>>, <<R03>>, <<R04>>",
        "agent": "person",
        "what": "Merge the result write-ups from R01 to R04 into one consistent report, and write the discussion.",
        "tools": WRITING_TOOLS,
        "files": "- No repository files change.",
        "steps": """
1. Place the results from R01 to R04 in order: cohort, data quality, group comparisons, models.
2. Discussion: what the results mean for the question, how they compare with the literature in the proposal, and what they do not show.
3. Make figure and table numbers match the text, and the methods match what was run.
4. Ask every teammate to read the full draft before Fri Dec 4.
""",
        "checks": [("Search the report for numbers under 11", "none appear except as \"<11\""),
                   ("Search the report for rows, IDs, or dates", "none: aggregate results only")],
        "expected": "A complete report: background, methods, results, discussion, limitations, references.",
        "done": ["Full draft shared by Wed Dec 2", "Final version agreed by Fri Dec 4"],
    },
    {
        "key": "W03", "title": "[W03] Build and rehearse the final presentation", "milestone": "2C", "type": "writing",
        "level": "starter", "effort": "about 3 hours", "target": "slides Thu Dec 3, rehearsal Sat Dec 5",
        "blocked": ["R04"], "blocked_text": "<<R04>> (the outline can start now)", "agent": "person",
        "what": "A presentation in the same order as the report, with each section presented by the person who did that work.",
        "tools": [("the team's slide deck", "the presentation"), ("`reports/real/figures/`", "the final figures (from R04)")],
        "files": "- No repository files change.",
        "steps": """
1. Outline: title; problem and question; data and cohort (flow figure); features and group differences; models and the main comparison (ROC); limitations and conclusion.
2. Each presenter makes their own slides; one person keeps the deck consistent.
3. Hold one full timed rehearsal on Sat Dec 5.
""",
        "checks": [("Check every slide number against the report", "all match"),
                   ("Check slides for counts under 11", "none appear except as \"<11\"")],
        "expected": "A rehearsed deck within the time limit.",
        "done": ["Slides complete by Thu Dec 3", "Rehearsal done Sat Dec 5"],
    },
    {
        "key": "W04", "title": "[W04] Write the runbook and tag the v1.0 release", "milestone": "2C", "type": "writing",
        "level": "advanced", "effort": "about 2 hours", "target": "Fri Dec 4", "blocked": ["D06"],
        "blocked_text": "<<D06>>", "agent": "code",
        "what": "Anyone with credentialed access can reproduce every result from the repository.",
        "tools": [("Markdown", "the runbook"), ("git", "the release tag")],
        "files": "- Add: `docs/RUNBOOK.md`\n- Change: `README.md`, `AGENTS.md` (status)",
        "steps": """
1. `docs/RUNBOOK.md`: the exact run order (bootstrap, load, cohort, waveforms, build table, `run_analysis --part all`, `check_outputs --part all`) with the expected duration of each step.
2. Update `README.md` and the `AGENTS.md` status to the final state.
3. Open the pull request (section below). After it is merged, Braxton tags `v1.0`.
""",
        "checks": [("pytest -q", "0 failed"), ("python -m compileall -q src tools", "prints nothing")],
        "expected": "A new teammate could follow the runbook from an empty server to the final outputs.",
        "done": ["Runbook merged", "`v1.0` tagged and linked in the report"],
        "pr": {"slug": "runbook", "files": ["docs/RUNBOOK.md", "README.md", "AGENTS.md"],
               "commit": "Add runbook and final status", "pr_title": "Add runbook and final status",
               "checks_to_paste": ["pytest -q", "python -m compileall -q src tools", "python tools/check_no_data.py --base origin/main"]},
    },
]


def labels_for(i: dict) -> list[str]:
    out = [f"type: {i['type']}", f"level: {i['level']}"]
    if i.get("real"):
        out.append("real-data")
    return out


def gh(*args):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:3])} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def fill(body: str, numbers: dict[str, int], self_number: int | None = None, done: frozenset = frozenset()) -> str:
    """Replace <<KEY>> with #number ([KEY] if not created yet, "KEY (already merged)" if skipped) and <<SELF>>
    with this issue's own number."""
    def sub(m):
        key = m.group(1)
        if key == "SELF":
            return str(self_number) if self_number is not None else "N"
        if key in done:
            return f"{key} (already merged)"
        return f"#{numbers[key]}" if key in numbers else f"[{key}]"
    return re.sub(r"<<(\w+)>>", sub, body)


def _body_file(text: str) -> str:
    fh = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8")
    fh.write(text)
    fh.close()
    return fh.name


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--create", action="store_true", help="actually create labels, milestones and issues")
    ap.add_argument("--show", metavar="KEY", help="print the full body of one issue (for example M02) and exit")
    ap.add_argument("--skip", metavar="KEY", action="append", default=[],
                    help="do not create this issue because its work is already merged (repeatable, for example "
                         "--skip M01); other issues then show it as already merged")
    a = ap.parse_args(argv)
    keys = {i["key"] for i in ISSUES}
    unknown = sorted(set(a.skip) - keys)
    if unknown:
        print(f"unknown key(s) for --skip: {', '.join(unknown)}")
        return 1
    done = frozenset(a.skip)
    todo = [i for i in ISSUES if i["key"] not in done]

    if a.show:
        i = next((x for x in ISSUES if x["key"] == a.show), None)
        if i is None:
            print(f"unknown key {a.show}")
            return 1
        print(i["title"] + "\n\n" + fill(render(i), {}, done=done))
        return 0
    if not a.create:
        print("PREVIEW (nothing is created; add --create to create, --show KEY to see one body)\n")
        for m in MILESTONES.values():
            print("milestone:", m[0], "due", m[1][:10])
        for i in todo:
            blocked = [k for k in i["blocked"] if k not in done]
            print(f"{i['title']}\n    {MILESTONES[i['milestone']][0]} | {', '.join(labels_for(i))} | blocked by: "
                  f"{', '.join(blocked) or 'nothing'}")
        skipped = f" ({len(done)} skipped as already merged: {', '.join(sorted(done))})" if done else ""
        print(f"\n{len(todo)} issues{skipped}")
        return 0

    repo = gh("repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner")
    for name, (color, desc) in LABELS.items():
        gh("label", "create", name, "--color", color, "--description", desc, "--force")
    existing_ms = {m["title"] for m in json.loads(gh("api", f"repos/{repo}/milestones?state=all&per_page=100"))}
    for title, due in MILESTONES.values():
        if title not in existing_ms:
            gh("api", f"repos/{repo}/milestones", "--method", "POST", "-f", f"title={title}", "-f", f"due_on={due}")
    existing = {x["title"]: x["number"] for x in json.loads(
        gh("issue", "list", "--state", "all", "--limit", "500", "--json", "number,title"))}
    numbers: dict[str, int] = {}
    for i in todo:
        if i["title"] in existing:
            numbers[i["key"]] = existing[i["title"]]
            print(f"exists   #{numbers[i['key']]} {i['title']}")
            continue
        path = _body_file(fill(render(i), numbers, done=done))
        args = ["issue", "create", "--title", i["title"], "--body-file", path,
                "--milestone", MILESTONES[i["milestone"]][0]]
        for label in labels_for(i):
            args += ["--label", label]
        url = gh(*args)
        Path(path).unlink(missing_ok=True)
        n = int(url.rstrip("/").rsplit("/", 1)[-1])
        numbers[i["key"]] = n
        path = _body_file(fill(render(i), numbers, self_number=n, done=done))
        gh("issue", "edit", str(n), "--body-file", path)
        Path(path).unlink(missing_ok=True)
        print(f"created  #{n} {i['title']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
