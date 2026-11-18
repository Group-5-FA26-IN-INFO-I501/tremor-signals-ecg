# Contributing

## Git workflow
Full rules and everyday commands: `docs/GIT_STRATEGY.md`. Interim tasks to pick from: `docs/assignments/README.md`.
- `main` is always runnable and tested. Work on branches named `<initials>/<short-topic>`.
- One concern per PR. Braxton (technical lead) reviews and merges with Squash and merge; do not merge your own PR.
- Commit messages: imperative, short subject, optional body. Example: `Add pacemaker exclusion to cohort`.

## Before opening a PR
```bash
export PYTHONPATH=src:tools
pytest -q
python -m compileall -q src tools
```
- Update the matching file in `docs/`.
- Confirm no data, `.env`, or patient identifiers are in the diff (`git diff --stat`, then skim).

## Code style
- Type hints on public functions, docstrings stating inputs, outputs, and units (Hz, seconds, samples).
- Parameterized SQL only. No string-built queries with values.
- No hidden global state; take a connection or path as an argument.
- Keep notebooks for exploration; move reusable logic to `src/tremor/`.
- Clear notebook outputs before committing. Outputs can hold query results, and the PR check rejects them.

## Using a coding agent on this repo
Any model or tool is fine. The rules are the same for all of them and live in `AGENTS.md`.
1. Point it at `AGENTS.md` and the specific docs for your task.
2. Never give it real data (see `docs/DATA_GOVERNANCE.md`).
3. Ask it to write tests first or alongside code; run them yourself.
4. You are responsible for every line you commit. Read and understand the diff.
5. Prompt starter: "Read AGENTS.md and docs/ARCHITECTURE.md. Task: <task>. Do not use real patient data. Add tests."

## Issue and task hygiene
Interim tasks are GitHub issues: claim one by assigning yourself, and close it from your PR with `Closes #<issue>`
(see `docs/assignments/README.md`). `docs/TASKS.md` is the overview; the issue assignee is the owner.

## Pull requests
See `docs/PR_REVIEW.md`. Every PR gets automated checks on GitHub and a human approval before merge.
