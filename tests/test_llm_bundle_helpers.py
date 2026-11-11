"""Unit tests for the brief parsing helpers in tools/llm_bundle.py (no network, no data)."""
import pytest

from llm_bundle import build_prompt, parse_brief, read_context


def test_parse_brief_splits_header_and_body():
    meta, body = parse_brief("---\ntitle: X\ncontext: a.md, b.py\nwrites: src/x.py\n---\n# Task\nDo it.\n")
    assert meta["context"] == ["a.md", "b.py"]
    assert meta["writes"] == ["src/x.py"]
    assert body.startswith("# Task")


@pytest.mark.parametrize("text", ["# no header\n", "---\ntitle: X\n---\nbody\n"])
def test_parse_brief_rejects_missing_header_or_writes(text):
    with pytest.raises(ValueError):
        parse_brief(text)


def test_read_context_rejects_files_outside_the_repo(tmp_path):
    (tmp_path / "ok.md").write_text("hello")
    assert "### ok.md" in read_context(["ok.md"], root=tmp_path)
    with pytest.raises(ValueError):
        read_context(["../outside.md"], root=tmp_path)
    with pytest.raises(ValueError):
        read_context(["missing.md"], root=tmp_path)


def test_read_context_respects_the_budget(tmp_path):
    (tmp_path / "a.md").write_text("x" * 50)
    (tmp_path / "b.md").write_text("y" * 50)
    text = read_context(["a.md", "b.md"], root=tmp_path, limit=60)
    assert "[... truncated ...]" in text


def test_build_prompt_lists_the_files_to_write():
    prompt = build_prompt({"writes": ["src/x.py"]}, "BODY", "CTX")
    assert prompt.startswith("Files you must write (exact paths): src/x.py")
    assert "CONTEXT FILES\nCTX" in prompt and prompt.endswith("BRIEF\nBODY")
