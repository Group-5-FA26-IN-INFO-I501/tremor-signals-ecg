---
title: Short name of the task
context: AGENTS.md, docs/ANALYSIS_TABLE.md, src/tremor/analysis_table.py, tests/test_<module>.py
writes: src/tremor/<module>.py
---
# Task
One paragraph: what to build and why.

# Interface
Exact function names, signatures, units, return types.

# Behavior and edge cases
Rules, formulas, how missing or implausible values are handled.

# Acceptance test
`tests/test_<module>.py` already exists and is the definition of done. It starts with
`pytest.importorskip("tremor.<module>")`, uses small synthetic DataFrames or `tremor.synthetic`, and needs no
database and no network. Never edit it to make it pass.

# Constraints
- Follow AGENTS.md. Parameterized SQL only. Type hints and docstrings with units. No em dashes.
- Pure functions where possible. No real patient data anywhere.
