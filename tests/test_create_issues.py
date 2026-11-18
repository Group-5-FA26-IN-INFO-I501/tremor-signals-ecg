import json
import re
from pathlib import Path

import pytest

import create_phase2_issues as ci
from create_phase2_issues import ISSUES, LABELS, LEVELS, MILESTONES, TYPES, fill, labels_for, render

ROOT = Path(__file__).resolve().parents[1]
SECTIONS = ["## What and why", "## Before you start", "## Tools", "## Files", "## Steps", "## Checks",
            "## Expected results", "## Done when"]


def test_titles_unique_and_prefixed():
    titles = [i["title"] for i in ISSUES]
    assert len(titles) == len(set(titles))
    assert all(t.startswith(f"[{i['key']}] ") for t, i in zip(titles, ISSUES))


def test_every_reference_points_to_an_earlier_issue():
    seen = set()
    for i in ISSUES:
        for ref in re.findall(r"<<(\w+)>>", render(i)):
            assert ref == "SELF" or ref in seen, f"{i['key']} refers to {ref} before it is created"
        assert set(i["blocked"]) <= seen
        seen.add(i["key"])


def test_labels_levels_and_milestones_defined():
    for i in ISSUES:
        assert set(labels_for(i)) <= set(LABELS)
        assert i["milestone"] in MILESTONES
        assert i["level"] in LEVELS and i["type"] in TYPES
        assert "owner" not in i and "assignee" not in i


def test_every_issue_has_all_sections():
    for i in ISSUES:
        body = render(i)
        for s in SECTIONS:
            assert s in body, f"{i['key']} is missing {s}"


def test_code_issues_have_exact_pull_request_steps():
    for i in ISSUES:
        body = render(i)
        if i.get("pr"):
            for needed in ["Closes #<<SELF>>", "gh pr create --draft --base main", "**Do not merge.**",
                           "git checkout -b <initials>/<<SELF>>-", "pr-check", "## Data safety"]:
                assert needed in body, f"{i['key']} pull request steps are missing {needed!r}"
            for f in i["pr"]["files"]:
                assert f in body
        else:
            assert "## Closing this issue" in body


def test_real_data_issues_carry_the_rules_and_label():
    for i in ISSUES:
        body = render(i)
        if i.get("real"):
            assert "real-data" in labels_for(i)
            assert "## Real-data rules" in body
        if i["type"] == "analysis-run":
            assert i.get("real") and "Do not hand its real-data steps to an LLM agent" in body


def test_module_issue_test_counts_match_the_test_files():
    for i in ISSUES:
        if i["type"] != "module":
            continue
        test = re.search(r"pytest -q (tests/test_\w+\.py)", render(i)).group(1)
        path = ROOT / test
        if not path.exists():
            pytest.skip(f"{test} not in this checkout")
        n = len(re.findall(r"^def test_", path.read_text(encoding="utf-8"), flags=re.M))
        assert f"**{n} passed**" in render(i), f"{i['key']}: {test} has {n} tests"


def test_check_commands_do_not_break_the_markdown_table():
    for i in ISSUES:
        for command, expected in i["checks"]:
            assert "|" not in command and "|" not in expected, i["key"]


def test_fill_replaces_tokens():
    assert fill("needs <<A1>> and <<A3>> in #<<SELF>>", {"A1": 12}) == "needs #12 and [A3] in #N"
    assert fill("#<<SELF>> after <<M01>>", {}, self_number=40, done=frozenset({"M01"})) == "#40 after M01 (already merged)"


def test_no_em_dashes():
    em_dash = chr(8212)
    assert not any(em_dash in render(i) or em_dash in i["title"] for i in ISSUES)


def test_create_with_fake_gh(monkeypatch):
    calls, bodies = [], {}
    state = {"n": 100}

    def fake_gh(*args):
        calls.append(args)
        if args[:2] == ("repo", "view"):
            return "org/repo"
        if args[0] == "api" and len(args) == 2:
            return "[]"
        if args[:2] == ("issue", "list"):
            return json.dumps([{"number": 7, "title": ISSUES[1]["title"]}])
        if args[:2] in {("issue", "create"), ("issue", "edit")}:
            text = Path(args[args.index("--body-file") + 1]).read_text(encoding="utf-8")
            if args[1] == "create":
                state["n"] += 1
                bodies[state["n"]] = ("create", text)
                return f"https://github.com/org/repo/issues/{state['n']}"
            bodies[int(args[2])] = ("edit", text)
        return ""

    monkeypatch.setattr(ci, "gh", fake_gh)
    assert ci.main(["--create", "--skip", "M01"]) == 0
    created = [a for a in calls if a[:2] == ("issue", "create")]
    assert len(created) == len(ISSUES) - 2          # M01 skipped, M02 already exists
    assert not any("--assignee" in a for a in calls)
    assert all(kind == "edit" for kind, _ in bodies.values())
    final = "\n".join(text for _, text in bodies.values())
    assert "<<" not in final and "[M" not in final and "[D" not in final
    assert "M01 (already merged)" in final and "#7" in final
    for n, (_, text) in bodies.items():
        if "## Open a pull request" in text:
            assert f"Closes #{n}" in text
