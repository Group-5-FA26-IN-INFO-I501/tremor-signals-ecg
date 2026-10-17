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


# ---------- qwen_task repair loop ----------
from qwen_task import (brief_test_files, build_repair_prompt, frozen_tests, pick_python, pytest_available, repair_loop,
                       run_tests, trim_report)


def test_test_paths_and_frozen_tests():
    meta = {"writes": ["src/tremor/x.py", "tests/test_x.py"], "tests": ["tests/test_spec.py"]}
    assert brief_test_files(meta) == ["tests/test_x.py", "tests/test_spec.py"]
    assert frozen_tests(meta) == ["tests/test_spec.py"]
    assert brief_test_files({"writes": ["src/tremor/x.py"]}) == []


def test_repair_prompt_protects_human_tests_and_trims_long_reports():
    msg = build_repair_prompt("FAILED test_a", ["tests/test_spec.py"])
    assert "FAILED test_a" in msg and "do not edit them: tests/test_spec.py" in msg
    assert "never weaken" in msg
    long = "x" * 20000 + "TAIL"
    assert trim_report(long).endswith("TAIL") and len(trim_report(long)) < 7000


def test_repair_loop_stops_when_fixed_or_out_of_rounds():
    state = {"n": 0}

    def check():  # fails twice, then passes
        return (state["n"] >= 2, f"report{state['n']}")

    applied = []
    ok, _, used = repair_loop(5, check, lambda r: {"f.py": r}, lambda fixes: (applied.append(fixes), state.update(n=state["n"] + 1)))
    assert ok and used == 2 and applied == [{"f.py": "report0"}, {"f.py": "report1"}]
    ok, _, used = repair_loop(1, lambda: (False, "r"), lambda r: {"f.py": "x"}, lambda f: None)
    assert not ok and used == 1
    ok, _, used = repair_loop(3, lambda: (False, "r"), lambda r: {}, lambda f: None)  # empty reply ends the loop
    assert not ok and used == 1
    assert repair_loop(3, lambda: (True, ""), lambda r: {"f.py": "x"}, lambda f: None) == (True, "", 0)


def test_run_tests_reports_pass_and_fail(tmp_path):
    (tmp_path / "test_ok.py").write_text("def test_a():\n    assert 1 + 1 == 2\n")
    (tmp_path / "test_bad.py").write_text("def test_b():\n    assert undefined_name == 1\n")
    ok, _ = run_tests(["test_ok.py"], root=tmp_path)
    assert ok
    ok, report = run_tests(["test_bad.py"], root=tmp_path)
    assert not ok and "NameError" in report


def test_pick_python_prefers_env_then_venv(tmp_path, monkeypatch):
    monkeypatch.delenv("QWEN_PYTHON", raising=False)
    assert pick_python(tmp_path) == __import__("sys").executable
    (tmp_path / ".venv" / "bin").mkdir(parents=True)
    (tmp_path / ".venv" / "bin" / "python").write_text("")
    assert pick_python(tmp_path) == str(tmp_path / ".venv" / "bin" / "python")
    monkeypatch.setenv("QWEN_PYTHON", "/x/python")
    assert pick_python(tmp_path) == "/x/python"


def test_pytest_available_true_here_false_for_missing_interpreter():
    assert pytest_available(__import__("sys").executable)
    assert not pytest_available("/nonexistent/python")


def test_pytest_available_false_for_python_without_pytest(tmp_path):
    fake = tmp_path / "py"
    fake.write_text("#!/bin/sh\nexit 1\n")
    fake.chmod(0o755)
    assert not pytest_available(str(fake))
