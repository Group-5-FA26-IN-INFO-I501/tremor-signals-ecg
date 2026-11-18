# How to Build Your Piece with an LLM (step by step)

You do not need to be a programmer to do a task. Each coding task comes with three things already in the
repository:

1. **A brief** in `docs/briefs/` that says exactly what to build: file name, function names, inputs, outputs.
2. **A test file** in `tests/` that checks the work automatically. When every test passes, the task is done.
3. **A bundle command** that packs the brief, the project rules, the files it depends on and the tests into one
   text file you can give to any LLM (ChatGPT, Claude, Gemini, Copilot, or a coding agent).

Your job is to run the steps below, give the bundle to your LLM, save what it writes, and run the tests until they
all pass. You never edit the tests, and you never give the LLM real patient data.

---

## Step 1. One-time setup (skip if you have done this before)

Do this in a terminal where you will keep your copy of the project. The JupyterHub terminal works well
(JupyterLab: File > New > Terminal).

1. Make a GitHub token so the terminal can download and upload code: on github.com go to your picture >
   Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token.
   Resource owner: `Group-5-FA26-IN-INFO-I501`. Repository access: Only select repositories >
   `tremor-signals-ecg`. Permissions: Contents = Read and write, Pull requests = Read and write.
   Copy the token somewhere safe. Never put it in a file in the project or paste it into an LLM.
2. Run these commands one at a time (replace the name and email with yours):
   ```bash
   git config --global user.name "Your Name"
   git config --global user.email "you@iu.edu"
   git config --global credential.helper 'cache --timeout=28800'
   cd ~
   git clone https://github.com/Group-5-FA26-IN-INFO-I501/tremor-signals-ecg.git
   ```
   When it asks for a username, type your GitHub username. When it asks for a password, paste the token.
3. Set up Python for the project:
   ```bash
   cd ~/tremor-signals-ecg
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   export PYTHONPATH=src:tools
   pytest -q
   ```
   The last line should end with something like `60 passed, 5 skipped` (the numbers grow as the team adds work).
   "Skipped" is normal: those are tests for pieces nobody has built yet. There must be no "failed".

## Step 2. Every time you open a new terminal

```bash
cd ~/tremor-signals-ecg
source .venv/bin/activate
export PYTHONPATH=src:tools
```

## Step 3. Claim a task and start it on its own branch

Pick an unassigned issue on GitHub and assign yourself (see `docs/assignments/README.md`). Your task card gives
the branch name as `<your-initials>/<topic>`. For example, Jordan McGee taking the statistics task:
```bash
git checkout main
git pull
git checkout -b jm/stats
```
Then check that your tests are waiting for you:
```bash
pytest -q tests/test_stats.py
```
Before your code exists this prints `1 skipped`. That is expected.

## Step 4. Give the task to your LLM

1. Make the bundle (use your brief's name):
   ```bash
   python tools/llm_bundle.py docs/briefs/002-stats.md
   ```
   It writes `~/llm_bundles/002-stats.txt`. In JupyterLab you can see it in the file browser under
   `llm_bundles`; right-click it and choose Download, or open it and copy everything.
2. Open your LLM, attach the bundle file (or paste its full contents), and send this message, replacing the
   file name with the one in your brief's "Files you must write" line:

   > I am working on a team research project and I am not an experienced programmer. The attached file contains
   > the rules, a brief, the files it depends on, and the automated tests. Write the complete file
   > `src/tremor/stats.py` so that every test in the attached test file passes. Follow the brief exactly: the same
   > function names, arguments, column names and column order. Use only the libraries the brief allows. Do not
   > change or rewrite the tests. Do not use em dashes. Reply with the complete file in one code block.

3. **If you use a coding agent that can open the repository** (Claude Code, Codex, Copilot agent), you can skip the
   bundle and say instead:

   > Read AGENTS.md and docs/briefs/002-stats.md. Create only src/tremor/stats.py so that tests/test_stats.py
   > passes. Do not edit any test or any other file. Run `PYTHONPATH=src:tools pytest -q tests/test_stats.py`
   > and keep fixing the code until every test passes.

## Step 5. Save the code

The LLM replies with a code block. Copy only the code inside the block (not the "FILE:" line and not the ``` lines).

In JupyterLab: in the file browser open `tremor-signals-ecg/src/tremor`, then File > New > Text File, paste the
code, and use File > Save As to name it exactly what your brief says (for example `stats.py`). The name and folder
must match exactly, or the tests will not find it.

## Step 6. Run your tests

```bash
pytest -q tests/test_stats.py
```
- **All passed** (for example `12 passed`): go to Step 7.
- **Some failed:** copy the whole output from the terminal and send it to the LLM with:

  > I saved your file as src/tremor/stats.py and ran `pytest -q tests/test_stats.py`. Here is the full output.
  > Fix the code, not the tests, so that every test passes. Reply with the complete corrected file in one code block.

  Replace the file with the new version (select all, paste, save) and run the tests again. Repeat. If you are still
  stuck after three rounds, post the error in the team channel and tag Braxton.
- **Still says skipped:** the file is in the wrong place or has the wrong name. Check Step 5.

## Step 7. Check everything before sharing

```bash
pytest -q
python -m compileall -q src tools
python -c "import sys; t = open(sys.argv[1], encoding='utf-8').read(); print('em dash found' if chr(8212) in t else 'ok')" src/tremor/stats.py
git status
```
- `pytest -q` must show no "failed". Some "skipped" is fine.
- `compileall` must print nothing.
- The `python -c` line must print `ok` (it looks for em dashes, which the project does not use).
- `git status` must list only your new file under "Untracked files". If it lists anything else (a changed test, a
  notebook, a data file), stop and ask Braxton before continuing.

Then try your command if your task card has one, for example `python -m tremor.stats --synthetic`.

## Step 8. Upload and open a pull request

```bash
git add src/tremor/stats.py
git commit -m "Add case versus control statistics module"
git push -u origin jm/stats
```
The push prints a link that starts with `https://github.com/Group-5-FA26-IN-INFO-I501/tremor-signals-ecg/pull/new/`.
Open it, and in the description write: which brief you implemented, `Closes #<issue number>` for your task's issue,
and the last line of your `pytest -q` output. Click "Create pull request".

GitHub then runs the checks automatically. A green check means they passed. Braxton reviews and merges; do not
merge your own pull request.

## Step 9. If the review asks for changes

Make the change (with your LLM if needed), run Step 6 and Step 7 again, then:
```bash
git add src/tremor/stats.py
git commit -m "Address review comments"
git push
```
The pull request updates by itself.

---

## Rules that always apply

- Never paste real MIMIC data, patient IDs, waveforms, query results, or screenshots of them into an LLM, a chat, or
  the repository. The synthetic data in `src/tremor/synthetic.py` is fake and safe to share.
- Never put passwords, tokens or the MySQL credentials file into the project or an LLM.
- Never edit the tests to make them pass. If you believe a test is wrong, ask Braxton.
- Only create the files your task card lists. One task per branch and per pull request.
- Results from synthetic data are fake. Do not put them in the report as findings.
- You are responsible for what you submit, even if an LLM wrote it. Read through the code once and ask your LLM to
  explain any part you do not understand. That explanation is useful for the final report and presentation.
