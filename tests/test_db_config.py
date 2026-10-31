import re
from pathlib import Path

import pytest

from check_no_data import bad_paths
from tremor import db
from tremor.dbinfo import grants_allow_create, scrub_grant

CLASS_FILE = """DB username: braxphil
DB password: pa:ss word#1
DB databasename: braxphil_db

# comment
Unknown key: ignored
"""

ENV_VARS = ["MYSQL_HOST", "MYSQL_PORT", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_UNIX_SOCKET",
            "MYSQL_DATABASE_DEMO", "MYSQL_DATABASE_PROD", "MYSQL_CREDENTIALS_FILE",
            "TREMOR_ALLOW_SHARED_DB", "TREMOR_ENV"]


@pytest.fixture
def clean(monkeypatch, tmp_path):
    for v in ENV_VARS:
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "home").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(db, "ROOT", tmp_path / "root")
    return tmp_path


def test_parse_class_file_keeps_colons_in_values():
    c = db.parse_credentials_text(CLASS_FILE)
    assert c == {"user": "braxphil", "password": "pa:ss word#1", "database": "braxphil_db"}


def test_file_found_in_working_dir_and_used(clean):
    (clean / "braxphil-mysql-password").write_text(CLASS_FILE)
    a = db.server_args()
    assert a["user"] == "braxphil" and a["password"] == "pa:ss word#1" and a["host"] == "127.0.0.1"
    assert db.database_name("demo") == "braxphil_db"


def test_env_overrides_file_and_placeholder_is_ignored(clean, monkeypatch):
    (clean / "braxphil-mysql-password").write_text(CLASS_FILE)
    monkeypatch.setenv("MYSQL_USER", "other")
    monkeypatch.setenv("MYSQL_PASSWORD", "change_me")
    a = db.server_args()
    assert a["user"] == "other"
    assert a["password"] == "pa:ss word#1"  # placeholder does not mask the file


def test_explicit_file_path_and_socket(clean, monkeypatch):
    f = clean / "creds.txt"
    f.write_text("DB username: u\nDB password: p\nDB socket: /tmp/mysql.sock\n")
    monkeypatch.setenv("MYSQL_CREDENTIALS_FILE", str(f))
    a = db.server_args()
    assert a == {"unix_socket": "/tmp/mysql.sock", "user": "u", "password": "p"}


def test_several_candidate_files_is_an_error(clean):
    (clean / "a-mysql-password").write_text(CLASS_FILE)
    (clean / "b-mysql-password").write_text(CLASS_FILE)
    with pytest.raises(ValueError, match="several"):
        db.find_credentials_file()


def test_no_file_means_defaults(clean):
    assert db.find_credentials_file() is None
    assert db.server_args() == {"host": "127.0.0.1", "port": 3306, "user": "root", "password": ""}
    assert db.database_name("prod") == "tremor_prod" and db.table_prefix("prod") == ""


def test_describe_config_never_includes_password(clean):
    (clean / "braxphil-mysql-password").write_text(CLASS_FILE)
    d = db.describe_config()
    assert d["password_set"] is True
    assert "pa:ss" not in repr(d)


def test_prod_falls_back_to_file_database_and_gets_prefixes(clean):
    (clean / "braxphil-mysql-password").write_text(CLASS_FILE)
    assert db.database_name("demo") == db.database_name("prod") == "braxphil_db"
    assert db.table_prefix("demo") == "demo_" and db.table_prefix("prod") == "prod_"
    assert db.tbl("ecg_records", "prod") == "prod_ecg_records"
    db.assert_isolated()  # different prefixes, so no error


def test_separate_databases_need_no_prefix(clean, monkeypatch):
    monkeypatch.setenv("MYSQL_DATABASE_DEMO", "d")
    monkeypatch.setenv("MYSQL_DATABASE_PROD", "p")
    assert db.table_prefix("demo") == "" and db.table_prefix("prod") == ""
    assert db.tbl("cohort", "demo") == "cohort"


def test_same_database_and_same_prefix_is_refused(clean, monkeypatch):
    monkeypatch.setenv("MYSQL_DATABASE_DEMO", "same_db")
    monkeypatch.setenv("MYSQL_DATABASE_PROD", "same_db")
    monkeypatch.setenv("MYSQL_TABLE_PREFIX_DEMO", "x_")
    monkeypatch.setenv("MYSQL_TABLE_PREFIX_PROD", "x_")
    with pytest.raises(ValueError, match="would mix"):
        db.connect_args("prod")


def test_unknown_table_and_unsafe_prefix_rejected(clean, monkeypatch):
    with pytest.raises(ValueError, match="unknown table"):
        db.tbl("users; DROP TABLE x")
    monkeypatch.setenv("MYSQL_TABLE_PREFIX_DEMO", "a-b")
    with pytest.raises(ValueError, match="unsafe table prefix"):
        db.table_prefix("demo")


def test_render_fills_placeholders(clean, monkeypatch):
    monkeypatch.setenv("MYSQL_DATABASE_DEMO", "same_db")
    monkeypatch.setenv("MYSQL_DATABASE_PROD", "same_db")
    sql = "SELECT * FROM {ecg_records} e JOIN {cohort} c USING (study_id)"
    assert db.render(sql, "prod") == "SELECT * FROM prod_ecg_records e JOIN prod_cohort c USING (study_id)"
    assert db.render(sql, "demo") == "SELECT * FROM demo_ecg_records e JOIN demo_cohort c USING (study_id)"


def test_sql_files_and_cohort_queries_render_for_both_envs(clean, monkeypatch):
    from tremor import cohort
    monkeypatch.setenv("MYSQL_DATABASE_DEMO", "same_db")
    monkeypatch.setenv("MYSQL_DATABASE_PROD", "same_db")
    sql_dir = Path(__file__).resolve().parents[1] / "sql"
    for env in ("demo", "prod"):
        # ecg_diagnosis is declared in both schema files; the second CREATE IF NOT EXISTS is a
        # no-op, so compare the set of tables rather than the number of declarations.
        created = set()
        for f in db.SCHEMA_FILES:
            text = db.render((sql_dir / f).read_text(), env)
            assert "{" not in text
            created.update(re.findall(r"CREATE TABLE IF NOT EXISTS (\w+) \(", text))
        assert created == {f"{env}_{t}" for t in db.TABLES}
        for q in cohort.queries(env):
            text = db.render(q, env)
            assert "{" not in text
            assert f" {env}_" in text  # at least one prefixed table, no bare ones left
    # a bare, unprefixed table name must not appear after FROM/JOIN in the rendered prod queries
    for q in cohort.queries("prod"):
        for name in re.findall(r"(?:FROM|JOIN)\s+(\w+)", db.render(q, "prod")):
            assert name.startswith("prod_")


def test_ecg_diagnosis_declared_identically_in_both_schema_files():
    sql_dir = Path(__file__).resolve().parents[1] / "sql"

    def definition(path: Path) -> str:
        text = path.read_text()
        match = re.search(r"CREATE TABLE IF NOT EXISTS \{ecg_diagnosis\} \((.*?)\);", text, re.S)
        assert match, f"{path.name} does not declare {{ecg_diagnosis}}"
        return re.sub(r"\s+", " ", match.group(1)).strip()

    a = definition(sql_dir / "schema.sql")
    b = definition(sql_dir / "schema_full.sql")
    assert a == b
    assert "icd_version" in a


def test_unsafe_database_name_rejected(clean, monkeypatch):
    monkeypatch.setenv("MYSQL_DATABASE_DEMO", "x; DROP DATABASE y")
    with pytest.raises(ValueError, match="unsafe"):
        db.database_name("demo")


def test_scrub_grant_removes_password_hash():
    g = "GRANT ALL PRIVILEGES ON `x`.* TO 'u'@'%' IDENTIFIED BY PASSWORD '*ABC123'"
    assert "ABC123" not in scrub_grant(g)


def test_grants_allow_create():
    assert grants_allow_create(["GRANT ALL PRIVILEGES ON *.* TO `root`@`%`"])
    assert grants_allow_create(["GRANT SELECT, CREATE ON `x`.* TO `u`@`%`"])
    assert not grants_allow_create(["GRANT SELECT, INSERT, UPDATE ON `x`.* TO `u`@`%`", "GRANT USAGE ON *.* TO `u`@`%`"])


def test_credentials_files_cannot_be_committed():
    problems = bad_paths(["braxphil-mysql-password", "docs/ok.md", "sub/Team-MySQL-Password.txt"])
    assert len(problems) == 2
