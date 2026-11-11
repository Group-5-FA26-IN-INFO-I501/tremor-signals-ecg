from check_no_data import bad_paths, scan_added_lines


def test_bad_paths_blocks_data_and_env():
    assert bad_paths([".env", "data/x.txt", "x/y.csv", "a.zip"]) and len(bad_paths([".env", "data/x.txt", "x/y.csv", "a.zip"])) == 4
    assert bad_paths([".env.example", "src/tremor/db.py", "sql/schema.sql", "docs/a.md"]) == []


def test_secret_scan_flags_tokens_not_placeholders():
    # Build the key at runtime so this test file does not itself match the scanner.
    key = "MYSQL_" + "PASSWORD"
    diff = "+++ b/x.py\n+TOKEN = 'ghp_" + "a" * 36 + f"'\n+{key}=change_me\n+{key}=hunter2\n"
    problems = scan_added_lines(diff)
    assert len(problems) == 2
    assert any("GitHub token" in p for p in problems)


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
