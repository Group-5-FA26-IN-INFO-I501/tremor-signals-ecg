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
3. Read `git diff`. The raw reply is saved in `.qwen/last_response.md` (git-ignored).
4. Run `pytest -q`. Fix by editing the brief and rerunning, or by hand.
5. Commit and open a PR as usual. The PR check and the advisory review apply.

## Rules
- The script writes only the paths in the brief's `writes:` list and refuses files with uncommitted changes.
- It does not execute the model's code. `--run-tests` runs pytest on it, so read the diff first.
- Briefs and context files must never contain real data, credentials or patient identifiers.
- The model's output is a draft. Review it against `AGENTS.md`: parameterized SQL, `{table}` placeholders, patient-level
  splits, tests that need no database.

## Writing a brief
Copy `docs/briefs/TEMPLATE.md`. Specify exact function names and signatures, units, formulas, edge cases, and the tests
with expected numbers. Smaller, precise briefs give better results than broad ones.
