"""Fail a PR that adds data files, credentials or oversized files.

    python tools/check_no_data.py --base origin/main
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import PurePosixPath

MAX_BYTES = 1_000_000
BAD_SUFFIXES = (".csv", ".csv.gz", ".tsv", ".dat", ".hea", ".zip", ".gz", ".parquet", ".dump", ".bak", ".db", ".sqlite")
BAD_NAMES = {".env"}
BAD_DIRS = {"data", "reports"}
SECRET_PATTERNS = [
    (re.compile(r"ghp_[A-Za-z0-9]{30,}"), "GitHub token"),
    (re.compile(r"github_pat_[A-Za-z0-9_]{20,}"), "GitHub fine-grained token"),
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "private key"),
    (re.compile(r"(?i)MYSQL_PASSWORD\s*=\s*(?!change_me)\S+"), "real-looking MySQL password"),
]


def bad_paths(paths: list[str]) -> list[str]:
    problems = []
    for p in paths:
        pp = PurePosixPath(p)
        low = p.lower()
        if "mysql-password" in pp.name.lower() or pp.name.lower().endswith(".env"):
            problems.append(f"{p}: credentials file must not be committed")
        elif pp.name in BAD_NAMES:
            problems.append(f"{p}: environment file must not be committed")
        elif any(part in BAD_DIRS for part in pp.parts[:-1]):
            problems.append(f"{p}: files under data/ or reports/ must not be committed")
        elif low.endswith(BAD_SUFFIXES):
            problems.append(f"{p}: data or archive file type is not allowed")
    return problems


def scan_added_lines(diff_text: str) -> list[str]:
    problems = []
    current = "?"
    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
        elif line.startswith("+") and not line.startswith("+++"):
            body = line[1:].lstrip()
            if body.startswith("#") or body.startswith("//"):
                continue  # a comment-added line, not a secret
            for pat, label in SECRET_PATTERNS:
                if pat.search(line):
                    problems.append(f"{current}: added line looks like a {label}")
    return problems


def notebook_has_outputs(text: str) -> bool:
    """True if a notebook (JSON text) holds cell outputs or execution counts.

    Outputs can contain query results, so committed notebooks must be saved with outputs cleared.
    Unparseable notebooks are treated as unsafe.
    """
    try:
        nb = json.loads(text)
    except ValueError:
        return True
    cells = nb.get("cells", [])
    if not cells and "worksheets" in nb:  # old nbformat 3
        cells = [c for w in nb["worksheets"] for c in w.get("cells", [])]
    for c in cells:
        if c.get("outputs") or c.get("execution_count") or c.get("prompt_number"):
            return True
    return False


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/main")
    a = ap.parse_args()
    names = [ln for ln in _git("diff", "--name-only", "--diff-filter=AM", f"{a.base}...HEAD").splitlines() if ln]
    problems = bad_paths(names)
    for n in names:
        try:
            size = int(_git("cat-file", "-s", f"HEAD:{n}").strip())
        except subprocess.CalledProcessError:
            continue
        if size > MAX_BYTES:
            problems.append(f"{n}: {size} bytes exceeds the {MAX_BYTES} byte limit")
    for n in names:
        if n.endswith(".ipynb"):
            try:
                text = _git("show", f"HEAD:{n}")
            except subprocess.CalledProcessError:
                continue
            if notebook_has_outputs(text):
                problems.append(f"{n}: notebook has saved outputs; clear them (Kernel > Restart & Clear Output) before committing")
    problems += scan_added_lines(_git("diff", "-U0", f"{a.base}...HEAD"))
    if problems:
        print("This PR must not be merged as is:")
        for p in problems:
            print("  -", p)
        print("See docs/DATA_GOVERNANCE.md.")
        return 1
    print(f"ok: {len(names)} changed files, no data or secrets found")
    return 0


if __name__ == "__main__":
    sys.exit(main())
