# Local PR reviewer (advisory)

`review_prs.py` asks a local model in LM Studio to review open PRs once a day and posts the result as a PR
comment plus a `qwen-review` commit status. It reads diffs through the GitHub API only. It never checks out or
runs PR code, and it never touches `.env`, `data/` or any database. Tests run on GitHub (`pr-check` workflow).

## One-time setup on the Mac
1. LM Studio: load the model (start with Qwen3-Coder 30B), set context length to 32k or more, and start the
   local server (Developer tab). Note the model id it shows.
2. Create a fine-grained token at GitHub > Settings > Developer settings, limited to
   `Group-5-FA26-IN-INFO-I501/tremor-signals-ecg` with: Contents (read), Pull requests (read and write),
   Commit statuses (read and write). Prefer a separate bot account if you can make one. If the org requires
   approval for tokens, an org owner must approve it.
3. Store it in the Keychain (not in a file):
   ```bash
   security add-generic-password -s tremor-pr-review -a "$USER" -w
   ```
4. Try it without posting anything:
   ```bash
   LM_MODEL="<model id>" python3 tools/pr_review/review_prs.py --dry-run
   ```
5. Schedule it. Copy `com.tremor.pr-review.plist` to `~/Library/LaunchAgents/`, fix the paths and model id,
   then `launchctl load ~/Library/LaunchAgents/com.tremor.pr-review.plist`.
   If the Mac is asleep at the scheduled time, launchd runs the job when it wakes. To wake it shortly before:
   `sudo pmset repeat wakeorpoweron MTWRFSU 07:25:00`.

## Windows fallback (Task Scheduler)
```bat
setx TREMOR_REVIEW_TOKEN "<token>"
setx LM_MODEL "<model id>"
schtasks /Create /SC DAILY /ST 07:30 /TN "tremor-pr-review" /TR "python C:\path\to\tools\pr_review\review_prs.py"
```
In the task's Settings tab, tick "Run task as soon as possible after a scheduled start is missed".

## Notes
- Output is advisory. The status is `success` unless the model says BLOCK (leaked data or clearly broken code).
  Do not make `qwen-review` a required check; the required checks are `test` and your approval.
- Only PRs from branches inside this repo are reviewed; fork PRs are skipped.
- Each commit is reviewed once (a hidden marker in the comment prevents repeats). Push a new commit to get a new review.
- Large diffs are split by file; a single file bigger than `MAX_CHARS` is truncated and flagged in the comment.
