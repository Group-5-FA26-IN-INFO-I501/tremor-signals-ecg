---
title: Short name of the task
context: AGENTS.md, src/tremor/db.py
writes: src/tremor/<module>.py, tests/test_<module>.py
# tests: tests/test_<module>_spec.py   (optional: existing tests the model must pass without editing; use with --repair)
---
# Task
One paragraph: what to build and why.

# Interface
Exact function names, signatures, units, return types.

# Behavior and edge cases
Rules, formulas, how missing or implausible values are handled.

# Tests (must pass with no database and no network)
List the cases, using small synthetic DataFrames. Include expected numbers.

# Constraints
- Follow AGENTS.md. Parameterized SQL only. Type hints and docstrings with units. No em dashes.
- Pure functions where possible. No real patient data anywhere.
