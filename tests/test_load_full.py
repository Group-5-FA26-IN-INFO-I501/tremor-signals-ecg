import pandas as pd
import pytest

from tremor.db import database_name, resolve_env
from tremor.load_full import explode_diagnoses, needs_confirmation, parse_code_list


def test_parse_python_list_string():
    assert parse_code_list("['G20', 'I48.0']") == ["G20", "I480"]


def test_parse_json_list_string():
    assert parse_code_list('["G20","E11"]') == ["G20", "E11"]


def test_parse_delimited_and_empty():
    assert parse_code_list("G20;I10") == ["G20", "I10"]
    assert parse_code_list("[]") == []
    assert parse_code_list(float("nan")) == []
    assert parse_code_list(None) == []


def test_explode_dedupes_and_tags_source():
    df = pd.DataFrame(
        {
            "study_id": [1, 2],
            "subject_id": [10, 20],
            "ed_diag_ed": ["['G20']", "[]"],
            "ed_diag_hosp": ["['G20', 'I10']", None],
            "hosp_diag_hosp": [None, "['E11']"],
        }
    )
    out = explode_diagnoses(df)
    assert set(map(tuple, out[["study_id", "icd_code", "source"]].values)) == {
        (1, "G20", "ed_diag_ed"),
        (1, "G20", "ed_diag_hosp"),
        (1, "I10", "ed_diag_hosp"),
        (2, "E11", "hosp_diag_hosp"),
    }


def test_env_database_names(monkeypatch):
    monkeypatch.delenv("MYSQL_DATABASE_DEMO", raising=False)
    monkeypatch.delenv("MYSQL_DATABASE_PROD", raising=False)
    assert database_name("demo") == "tremor_demo"
    assert database_name("prod") == "tremor_prod"
    monkeypatch.setenv("TREMOR_ENV", "prod")
    assert resolve_env() == "prod"
    with pytest.raises(ValueError):
        resolve_env("staging")


def test_unsafe_database_name_rejected(monkeypatch):
    monkeypatch.setenv("MYSQL_DATABASE_PROD", "x; DROP DATABASE y")
    with pytest.raises(ValueError):
        database_name("prod")


def test_only_ext_icd_pieces_need_confirmation():
    assert not needs_confirmation({"records", "machine"})
    assert needs_confirmation({"records", "context"})
    assert needs_confirmation({"diagnosis"})
