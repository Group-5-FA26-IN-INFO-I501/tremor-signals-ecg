from check_no_data import bad_paths, scan_added_lines
from pr_review.review_prs import (
    build_comment,
    chunk_files,
    parse_verdict,
    split_diff,
    status_state,
    worst,
)

DIFF = (
    "diff --git a/src/a.py b/src/a.py\n--- a/src/a.py\n+++ b/src/a.py\n@@ -1 +1 @@\n-x\n+y\n"
    "diff --git a/docs/b.md b/docs/b.md\n--- a/docs/b.md\n+++ b/docs/b.md\n@@ -1 +1 @@\n-p\n+q\n"
)


def test_split_diff_by_file():
    files = split_diff(DIFF)
    assert [n for n, _ in files] == ["src/a.py", "docs/b.md"]
    assert files[0][1].startswith("diff --git a/src/a.py")


def test_chunking_packs_and_truncates():
    files = [("a", "x" * 60), ("b", "y" * 60), ("c", "z" * 500)]
    chunks, truncated = chunk_files(files, 100)
    assert truncated == ["c"]
    assert all(len(c) <= 100 + 40 for c in chunks)
    assert len(chunks) == 3


def test_small_diff_is_one_chunk():
    chunks, truncated = chunk_files(split_diff(DIFF), 24000)
    assert len(chunks) == 1 and truncated == []


def test_verdict_parsing_defaults_to_concerns():
    assert parse_verdict("looks fine\nVERDICT: OK") == "OK"
    assert parse_verdict("bad\nVERDICT: BLOCK\n") == "BLOCK"
    assert parse_verdict("no verdict line") == "CONCERNS"
    assert worst(["OK", "BLOCK", "CONCERNS"]) == "BLOCK"
    assert status_state("BLOCK") == "failure" and status_state("CONCERNS") == "success"


def test_comment_contains_marker_and_is_advisory():
    c = build_comment("abcdef1234", "qwen3-coder", ["Looks ok.\nVERDICT: OK"], "OK", [])
    assert "<!-- qwen-review:abcdef1234 -->" in c
    assert "advisory" in c.lower() and "VERDICT:" not in c


def test_bad_paths_blocks_data_and_env():
    assert bad_paths([".env", "data/x.txt", "x/y.csv", "a.zip"]) and len(bad_paths([".env", "data/x.txt", "x/y.csv", "a.zip"])) == 4
    assert bad_paths([".env.example", "src/tremor/db.py", "sql/schema.sql", "docs/a.md"]) == []


def test_secret_scan_flags_tokens_not_placeholders():
    diff = "+++ b/x.py\n+TOKEN = 'ghp_" + "a" * 36 + "'\n+MYSQL_PASSWORD=change_me\n+MYSQL_PASSWORD=hunter2\n"
    problems = scan_added_lines(diff)
    assert len(problems) == 2
    assert any("GitHub token" in p for p in problems)


# ---------- qwen_task helpers ----------
import pytest

from qwen_task import build_prompt, parse_brief, parse_files, read_context, safe_path

BRIEF = """---
title: Demo
context: AGENTS.md
writes: src/tremor/x.py, tests/test_x.py
---
Write x.
"""


def test_parse_brief_header_and_body():
    meta, body = parse_brief(BRIEF)
    assert meta["writes"] == ["src/tremor/x.py", "tests/test_x.py"]
    assert meta["context"] == ["AGENTS.md"]
    assert body.strip() == "Write x."
    with pytest.raises(ValueError):
        parse_brief("no header here")
    with pytest.raises(ValueError):
        parse_brief("---\ntitle: t\n---\nbody")


def test_parse_files_extracts_blocks():
    reply = (
        "FILE: src/tremor/x.py\n```python\nx = 1\n```\n\n"
        "FILE: tests/test_x.py\n```python\ndef test_x():\n    assert True\n```\n"
    )
    files = parse_files(reply)
    assert files == {"src/tremor/x.py": "x = 1\n", "tests/test_x.py": "def test_x():\n    assert True\n"}
    assert parse_files("just prose") == {}


def test_safe_path_rules():
    allowed = ["src/tremor/x.py", "tests/test_*.py"]
    assert safe_path("src/tremor/x.py", allowed)
    assert safe_path("tests/test_y.py", allowed)
    assert not safe_path("src/tremor/other.py", allowed)
    assert not safe_path("../etc/passwd", ["../etc/passwd"])
    assert not safe_path("/abs/x.py", ["/abs/x.py"])


def test_read_context_stays_in_repo_and_truncates(tmp_path):
    (tmp_path / "a.txt").write_text("x" * 100)
    out = read_context(["a.txt"], root=tmp_path, limit=10)
    assert "truncated" in out
    with pytest.raises(ValueError):
        read_context(["../outside.txt"], root=tmp_path)
    assert "BRIEF" in build_prompt({"writes": ["a"]}, "body", out)


def test_scan_skips_comment_lines():
    # Build the key at runtime so this test file does not itself match the scanner.
    key = "MYSQL_" + "PASSWORD"
    diff = (
        "+++ b/.env.example\n"
        f"+{key}=real_looking\n"
        f"+#{key}=placeholder_in_a_comment\n"
        f"+  # {key}=also_in_a_comment\n"
        f"+// {key}=comment_too\n"
    )
    problems = scan_added_lines(diff)
    assert len(problems) == 1 and ".env.example" in problems[0]
