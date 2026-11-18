# Git Strategy

This is how the team uses branches, commits and pull requests. It is written for teammates who are not primarily
programmers and for the LLMs that help them. The step-by-step commands for a task are in
`docs/assignments/HOW_TO_WORK_WITH_AN_LLM.md`; this page explains the rules behind them.

## `main` is always working
`main` is protected in practice: it is always runnable and its tests always pass. Nobody commits to `main`
directly. Every change reaches `main` through a pull request that Braxton reviews and merges with **Squash and
merge**, so each pull request becomes one clean commit on `main`. Do not merge your own pull request.

## Branch names
Name a branch `<initials>/<short-topic>`, lowercase, with hyphens between words. The topic comes from the task card
you claimed in `docs/assignments/`, for example `jm/tabular`, `jm/stats`, `uj/waveform-summary`, `uj/modeling`,
`oo/plots`. The technical lead's branches start with `bp/`. One branch per task.

## One concern per pull request
A pull request does one thing: one brief, one fix, or one doc change. Small diffs get reviewed quickly and are easy
to undo. Split a change in two when the halves could be reviewed or merged separately, for example a new module and
an unrelated doc fix, or a refactor and the feature that uses it. If you are not sure, ask before mixing them.

Open a **draft** pull request when you want early feedback on work in progress; it cannot be merged by accident.
Click "Ready for review" when the tests pass and the checks in the how-to guide (Step 7) are clean.

## Commit messages
Write the subject in the imperative, as if completing "This commit will ...": `Add case versus control statistics
module`, not `added stats`. Add a body if the reason is not obvious, and mention the brief or task, for example
`Implements docs/briefs/002-stats.md`. In the pull request description, write `Closes #<issue number>` so the task's
issue closes when it merges. Do not add AI attribution lines (such as "Generated with" or "Co-Authored-By" an AI tool)
to commits or pull requests; you are the author and you are responsible for the content.

## Checks on every pull request
GitHub runs the `pr-check` workflow on every pull request: a compile check, a scan that rejects data files,
credentials and notebooks with saved outputs (`tools/check_no_data.py`), and the full test suite. A red X means
something failed; open the check to see which step. Human approval stays with Braxton; a green check is required but
is not an approval. See `docs/PR_REVIEW.md` for what the reviewer looks for.

## Acceptance tests
Each brief has a test file in `tests/` that defines done. Never edit a test to make it pass; change the code. If a
test seems wrong, ask Braxton in the team channel. Changing a test is a separate pull request that Braxton makes.

## Keeping your branch up to date
If `main` moves while you work (someone else's pull request merged), bring those changes into your branch by
merging:
```bash
git checkout main
git pull
git checkout <your-branch>
git merge main
```
If git reports a conflict, open the listed files, keep the right lines, remove the `<<<<<<<`, `=======` and
`>>>>>>>` markers, then `git add <file>`, `git commit`, and `git push`. Ask for help if a conflict is in a file you
did not change. Merging is safer than rebasing for most of us; rebasing is an option only for the technical lead's
own branches. Never force-push `main`, and never force-push a branch someone else is using.

## Never commit these
`.env`, any `*mysql-password*` file, anything under `data/`, generated outputs under `reports/` (tables, results,
figures), CSV or other data files, and notebooks with saved outputs. The first five are git-ignored or rejected by
the PR check, and notebooks with outputs are rejected too. Clear notebook outputs before committing (Kernel >
Restart & Clear Output). If something like this ever reaches a pull request, do not just delete it in a new commit;
tell Braxton right away (`docs/PR_REVIEW.md`).

## Everyday commands
```bash
# start a task (how-to Step 3)
git checkout main
git pull
git checkout -b xx/stats

# upload your work and open a pull request (how-to Step 8)
git add src/tremor/stats.py
git commit -m "Add case versus control statistics module"
git push -u origin xx/stats

# after review comments (how-to Step 9)
git add src/tremor/stats.py
git commit -m "Address review comments"
git push
```
Replace `xx` with your initials and `stats` with your task's topic. Always `git add` the named file, not `git add .`,
so nothing unexpected is included; check `git status` first.
