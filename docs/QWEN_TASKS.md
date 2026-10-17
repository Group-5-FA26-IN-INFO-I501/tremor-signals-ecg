# Offloading coding tasks to the local model

Bounded coding tasks are written as a brief in `docs/briefs/`, run against Qwen3-Coder in LM Studio with
`tools/qwen_task.py`, then reviewed and merged like any other change.

## Run a brief (on the machine where LM Studio runs)
1. In LM Studio, load Qwen3-Coder and start the local server (Developer tab). Note the model id.
2. In the repo, on a new branch with no uncommitted changes in the target files:
   ```bash
   git checkout -b <initials>/<task>
   export PYTHONPATH=src:tools
   LM_MODEL="qwen/qwen3-coder-30b" python3 tools/qwen_task.py docs/briefs/001-tabular.md
   ```
   Add `--dry-run` to see the prompt size without calling the model.
   Add `--repair 2` to run the brief's tests and send failures back to the model, up to twice (see below).
3. Read `git diff`. The raw reply is saved in `.qwen/last_response.md` (git-ignored).
4. Run `pytest -q`. Fix by editing the brief and rerunning, or by hand.
5. Commit and open a PR as usual. The PR check and the advisory review apply.

## Repair loop (`--repair N`)
The model writes code without running it, so first drafts often have missing imports or wrong data setups. With
`--repair N` the script runs only the test files the brief names (`tests/...` entries under `writes:`, plus an optional
`tests:` line), feeds the pytest output back to the model, and rewrites the files, up to N times.
- **Best practice: tests first.** Have a person write the tests from the brief's expected numbers, commit them, list them
  under `tests:` (not `writes:`), and let the model write only the implementation. Those tests are protected: the script
  ignores any attempt by the model to rewrite them.
- It uses `QWEN_PYTHON`, else the repo's `.venv`, else the interpreter running the script. If pytest is missing there it
  stops before calling the model, so an environment problem is never mistaken for a code bug.
- `--repair` executes the model's code (through pytest). `--dry-run` never does.
- Passing tests do not mean the logic is right. A model that writes both the code and its own tests can pass against its
  own mistake (for example a statistical bootstrap that never repeats a resampled group). Review anything that computes
  a metric, a split or a match by hand.

## Rules
- The script writes only the paths in the brief's `writes:` list and refuses files with uncommitted changes.
- It does not execute the model's code unless you pass `--run-tests` or `--repair`, so read the diff first.
- Briefs and context files must never contain real data, credentials or patient identifiers.
- The model's output is a draft. Review it against `AGENTS.md`: parameterized SQL, `{table}` placeholders, patient-level
  splits, tests that need no database.

## Writing a brief
Copy `docs/briefs/TEMPLATE.md`. Specify exact function names and signatures, units, formulas, edge cases, and the tests
with expected numbers. Smaller, precise briefs give better results than broad ones.
