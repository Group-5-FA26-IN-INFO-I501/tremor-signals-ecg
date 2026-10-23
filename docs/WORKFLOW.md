# Project Workflow

## 1. Data and analysis pipeline
```mermaid
flowchart LR
  S[Start] --> DL[Download + verify data]
  DL --> LD[Load into MySQL]
  LD --> CO[Build cohort<br/>cases G20 / 332.0<br/>matched controls]
  CO --> QC{Quality filter<br/>pacemaker, missing leads}
  QC -- fail --> EX[Exclude + log reason]
  QC -- pass --> WF[Read waveform<br/>WFDB, 500 Hz, 12 leads]
  WF --> TM[Tabular features<br/>machine measurements]
  WF --> TR[Tremor features<br/>remove mean beat,<br/>3 to 12 Hz power per lead]
  TM --> FT[(Feature table)]
  TR --> FT
  FT --> SP[Split by patient<br/>train / test]
  SP --> M1[Model A<br/>tabular only]
  SP --> M2[Model B<br/>tabular + waveform]
  M1 --> EV[Evaluate on held-out<br/>AUROC, sens, spec]
  M2 --> EV
  EV --> RP[Compare A vs B<br/>report + limitations]
```

## 2. Team and LLM workflow
```mermaid
flowchart TB
  T[Pick task in docs/TASKS.md] --> BR[Create branch]
  BR --> CTX[Give your LLM AGENTS.md +<br/>relevant docs, never real data]
  CTX --> CODE[Write code + tests]
  CODE --> LOCAL[Run pytest locally]
  LOCAL --> RUN[Run on your own data copy]
  RUN --> PR[Open PR, update docs]
  PR --> REV{Teammate review}
  REV -- changes --> CODE
  REV -- approved --> MERGE[Merge to main]
```

## 3. Data access gate (per teammate)
```mermaid
flowchart LR
  A[PhysioNet account] --> B[CITI training<br/>Data or Specimens Only Research]
  B --> C[Credentialing approved]
  C --> D[Sign DUA for<br/>Ext-ICD + MIMIC-IV]
  D --> E[Download to the hub or your machine]
  E --> F[Load into MySQL<br/>credentialed tables only if all<br/>users of that database are approved]
  A -. until then .-> G[Use open demo data only]
```

## 4. Stage table
| Stage | Input | Output | Owner module | Done when |
|---|---|---|---|---|
| Download | PhysioNet URLs | files in `data/` | `download.py` | checksums pass |
| Load | CSVs | MySQL tables | `load_demo.py` | row counts match |
| Cohort | MySQL tables | `cohort` | `cohort.py` | case/control counts logged |
| Features | WFDB records | `tremor_features` | `features.py`, `run_demo.py`, `run_batch.py` | 12 leads x N ECGs |
| Model | feature tables | metrics | `train.py` (planned) | held-out AUROC reported |
| Report | metrics | slides, paper | team | A vs B comparison written |
