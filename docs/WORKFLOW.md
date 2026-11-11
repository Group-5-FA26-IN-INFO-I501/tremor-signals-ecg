# Project Workflow

Steps to finish and blockers: `docs/COMPLETION_PLAN.md`. Git rules: `docs/GIT_STRATEGY.md`. Tasks to pick from:
`docs/assignments/README.md`.

## 1. Data and analysis pipeline
Everything after the analysis table can be built and tested now on the synthetic table; the real table replaces it
once credentialed data is loaded.
```mermaid
flowchart LR
  DL["Download and verify data"] --> LD["Load into MySQL"]
  LD --> CO["Build cohort<br/>cases G20 / 332.0<br/>matched controls"]
  CO --> QC{"Quality filter<br/>pacemaker, missing leads"}
  QC -- fail --> EX["Exclude and log reason"]
  QC -- pass --> WF["Read waveform<br/>WFDB, 500 Hz, 12 leads"]
  WF --> TR["features.py<br/>tremor power per lead"]
  TR --> WS["waveform_summary.py<br/>median over 8 leads"]
  LD --> TB["tabular.py<br/>machine measurements<br/>and report flags"]
  CO --> BT["build_table.py<br/>join and validate"]
  TB --> BT
  WS --> BT
  BT --> AT[("Analysis table<br/>one row per patient")]
  SY["synthetic.py<br/>fake table, same columns"] -.->|until access| AT
  AT --> ST["stats.py<br/>case vs control tables"]
  AT --> MO["modeling.py<br/>standard vs standard plus tremor<br/>grouped splits by match group"]
  AT --> PL["plots.py<br/>report figures"]
  MO --> PL
  ST --> RP["Report and slides"]
  MO --> RP
  PL --> RP
```

## 2. Team and LLM workflow
The same loop works with a chat LLM (attach the bundle) or a coding agent that can open the repository. Full steps:
`docs/assignments/HOW_TO_WORK_WITH_AN_LLM.md`.
```mermaid
flowchart TB
  IS["Claim a GitHub issue<br/>assign yourself"] --> BR["Create branch<br/>initials/topic"]
  BR --> BU["Bundle the brief with llm_bundle.py<br/>or point a coding agent at it<br/>never real data"]
  BU --> GEN["LLM writes the one file<br/>the task card lists"]
  GEN --> AT["Run the task's acceptance tests"]
  AT -- fail --> FIX["Send the output back to the LLM<br/>fix the code, never the test"]
  FIX --> AT
  AT -- pass --> CK["Checks: full pytest, compileall,<br/>em dash check, git status"]
  CK --> PR["Open pull request<br/>that closes the issue"]
  PR --> CI{"pr-check on GitHub"}
  CI -- red --> FIX
  CI -- green --> REV{"Braxton reviews"}
  REV -- changes --> FIX
  REV -- approved --> MERGE["Squash and merge<br/>issue closes"]
```

## 3. Data access gate (per teammate)
```mermaid
flowchart LR
  A["PhysioNet account"] --> B["CITI training<br/>Data or Specimens Only Research"]
  B --> C["Credentialing approved"]
  C --> D["Sign DUA for<br/>Ext-ICD and MIMIC-IV"]
  D --> E["Download to the hub or your machine"]
  E --> F["Load into MySQL<br/>credentialed tables only if all<br/>users of that database are approved"]
  A -.->|until then| G["Use open demo data<br/>and the synthetic table only"]
```

## 4. Stage table
| Stage | Input | Output | Owner module | Done when |
|---|---|---|---|---|
| Download | PhysioNet URLs | files in `data/` | `download.py` | checksums pass |
| Load | CSVs | MySQL tables | `load_demo.py`, `load_full.py` | row counts match |
| Cohort | MySQL tables | `cohort` | `cohort.py` | case/control counts logged |
| Waveform features | WFDB records | `tremor_features` (one row per lead) | `features.py`, `run_demo.py` | 12 leads x N ECGs |
| Tremor summary | per-lead tremor features | one row per ECG | `waveform_summary.py` (task 003) | acceptance tests pass |
| Tabular features | `machine_measurements`, report text | ECG features and flags | `tabular.py` (task 001) | acceptance tests pass |
| Analysis table | cohort, tabular, tremor summary | one row per patient | `build_table.py` (technical lead) | `validate_analysis_table` passes |
| Statistics | analysis table | comparison tables in `reports/tables/` | `stats.py` (task 002) | acceptance tests pass |
| Models | analysis table | metrics in `reports/results/` | `modeling.py` (task 004) | held-out AUROC reported |
| Figures | analysis table, model results | PNGs in `reports/figures/` | `plots.py` (task 005) | acceptance tests pass |
| Report | tables, metrics, figures | slides, paper | team (task 006) | standard vs standard plus tremor comparison written |

Outputs under `reports/` are git-ignored. Results from the synthetic table are fake and never go in the report.
