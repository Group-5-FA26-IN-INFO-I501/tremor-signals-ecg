---
title: Document the tabular feature module
context: AGENTS.md, docs/ARCHITECTURE.md, docs/TASKS.md, src/tremor/tabular.py
writes: docs/ARCHITECTURE.md, docs/TASKS.md
---
# Task
`src/tremor/tabular.py` now exists with tests. Update two docs to reflect that. Return each file in full, changing
only what is listed below. Every other line, table row, heading and code fence must be reproduced exactly as given.

# Changes
## docs/ARCHITECTURE.md
- Add one row to the Modules table, placed after the `features.py` row:
  `tabular.py` | Machine-measurement features: `derive_features` (heart rate, PR, P duration, QRS, QT, Bazett QTc in ms, axes; implausible values become NaN), `flag_reports` (automated report text flags for exclusion and sensitivity checks only), `assemble` (X, y, patient groups; raises on a repeated subject_id), `load_tabular` | yes (`load_tabular` only) | no
- Replace the line "Planned: `train.py`, `evaluate.py`, `tabular.py` (machine measurements features)." with
  "Planned: `train.py`, `evaluate.py`."
- Add one bullet under "Known limitations":
  "`UNIT_MS` in `tabular.py` is 1.0 and has not been verified against the MIMIC-IV-ECG documentation; if the interval columns are sample indices at 500 Hz it must be 2.0. `load_tabular` has not been tested against a database."

## docs/TASKS.md
- In row 8, replace the text "brief ready: `docs/briefs/001-tabular.md` (run with `tools/qwen_task.py`)" with
  "`tabular.py` written and unit tested (brief `docs/briefs/001-tabular.md`); still to do: verify `UNIT_MS`, run `load_tabular` against prod". Change its status from `open` to `in progress`.

# Constraints
- No em dashes anywhere. Plain prose. Do not add, remove or reorder anything else.
- Output both files complete, in the FILE block format.
