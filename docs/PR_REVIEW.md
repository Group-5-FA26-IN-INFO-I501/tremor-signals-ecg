# Pull Request Review Process

## Flow
1. Branch from `main`, make a small change with tests, open a PR using the template.
2. GitHub runs `pr-check` within minutes: compile check, no-data/no-secrets check, unit tests (synthetic data only).
3. Once a day the technical lead's local model posts an advisory review comment (`tools/pr_review/`).
4. The technical lead reads the comment, reads the diff, and approves or requests changes.
5. Merge only when `pr-check` is green and a human approved. The model never approves or merges.

## Branch protection checklist for `main` (GitHub > Settings > Branches > Add rule)
- [ ] Require a pull request before merging, with 1 approval
- [ ] Require review from Code Owners (set the username in `.github/CODEOWNERS` first)
- [ ] Dismiss stale approvals when new commits are pushed
- [ ] Require status checks to pass: `test` (from the `pr-check` workflow)
- [ ] Do NOT require `qwen-review` (it is advisory and runs once a day)
- [ ] Block force pushes and deletions
- [ ] Settings > Actions: for fork PRs require approval, or disable workflows for forks

## What reviewers look for
- No data, credentials, or real identifiers anywhere in the diff
- Parameterized SQL; no string-built queries
- Patient-level train/test splits; no leakage
- Tests for changed behavior; docs updated
- Rules in `AGENTS.md` followed

## If a PR ever contains data or a secret
Do not just delete the file in a new commit. Tell the technical lead immediately; the history must be cleaned
and any exposed token rotated.
