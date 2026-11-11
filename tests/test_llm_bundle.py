from pathlib import Path

import pytest

from llm_bundle import main, make_bundle

ROOT = Path(__file__).resolve().parents[1]
BRIEFS = sorted((ROOT / "docs" / "briefs").glob("0*.md"))


@pytest.mark.parametrize("brief", BRIEFS, ids=[b.stem for b in BRIEFS])
def test_every_brief_bundles_with_its_tests(brief):
    text = make_bundle(str(brief))
    assert "BRIEF" in text and "Files you must write" in text
    assert "### AGENTS.md" in text
    assert "### tests/test_" in text  # the acceptance tests travel with the brief
    assert "[omitted: context budget used]" not in text


def test_main_writes_the_bundle(tmp_path):
    brief = BRIEFS[0]
    assert main([str(brief), "--out", str(tmp_path)]) == 0
    assert (tmp_path / f"{brief.stem}.txt").read_text().startswith("You are a careful Python engineer")
