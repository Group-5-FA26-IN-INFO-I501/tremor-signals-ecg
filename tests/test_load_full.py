import pandas as pd
import pytest

from tremor.db import database_name, resolve_env
from tremor.load_full import (
    DIAG_COLUMNS,
    explode_diagnoses,
    explode_diagnosis_list,
    infer_icd_version,
    parse_code_list,
)


def test_parse_python_list_string():
    assert parse_code_list("['G20', 'I48.0']") == ["G20", "I480"]


def test_parse_json_list_string():
    assert parse_code_list('["G20","E11"]') == ["G20", "E11"]


def test_parse_delimited_and_empty():
    assert parse_code_list("G20;I10") == ["G20", "I10"]
    assert parse_code_list("[]") == []
    assert parse_code_list(float("nan")) == []
    assert parse_code_list(None) == []


def test_parse_strips_whitespace_and_dots():
    assert parse_code_list("  [' G20 ', ' i48.0 ', '332.0']  ") == ["G20", "I480", "3320"]
    assert parse_code_list(" G20 , I10 ") == ["G20", "I10"]
    assert parse_code_list(["", "  ", None, float("nan"), " G20 "]) == ["G20"]


def test_infer_icd_version():
    assert infer_icd_version("3320") == 9
    assert infer_icd_version("4019") == 9
    assert infer_icd_version("G20") == 10
    assert infer_icd_version("I480") == 10
    assert infer_icd_version("G20A1") == 10
    assert infer_icd_version("E119") == 10  # ambiguous V/E prefixes default to 10


def test_explode_diagnosis_list_splits_one_field():
    df = pd.DataFrame(
        {
            "study_id": [1, 2, 3, 4],
            "subject_id": [10, 20, 30, 40],
            "all_diag": ["['332.0', 'G20']", "[]", None, "G20; g20 ; I48.0"],
        }
    )
    out = explode_diagnosis_list(df, "all_diag", "all_diag")
    assert list(out.columns) == DIAG_COLUMNS
    assert set(map(tuple, out.values)) == {
        (1, 10, "3320", 9, "all_diag"),
        (1, 10, "G20", 10, "all_diag"),
        (4, 40, "G20", 10, "all_diag"),
        (4, 40, "I480", 10, "all_diag"),
    }


def test_explode_diagnosis_list_forced_version():
    df = pd.DataFrame({"study_id": [1], "subject_id": [10], "codes": ["['V3000', 'E8809']"]})
    assert explode_diagnosis_list(df, "codes", "codes")["icd_version"].tolist() == [10, 10]
    forced = explode_diagnosis_list(df, "codes", "codes", version=9)
    assert forced["icd_version"].tolist() == [9, 9]


def test_explode_diagnosis_list_rejects_bad_version():
    df = pd.DataFrame({"study_id": [1], "subject_id": [10], "codes": ["['G20']"]})
    with pytest.raises(ValueError, match="9 or 10"):
        explode_diagnosis_list(df, "codes", "codes", version=11)


def test_explode_diagnosis_list_missing_field_is_empty():
    df = pd.DataFrame({"study_id": [1], "subject_id": [10]})
    out = explode_diagnosis_list(df, "all_diag", "all_diag")
    assert out.empty
    assert list(out.columns) == DIAG_COLUMNS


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
    assert list(out.columns) == DIAG_COLUMNS
    assert set(map(tuple, out[["study_id", "icd_code", "icd_version", "source"]].values)) == {
        (1, "G20", 10, "ed_diag_ed"),
        (1, "G20", 10, "ed_diag_hosp"),
        (1, "I10", 10, "ed_diag_hosp"),
        (2, "E11", 10, "hosp_diag_hosp"),
    }


def test_explode_diagnoses_per_source_version():
    df = pd.DataFrame(
        {
            "study_id": [1],
            "subject_id": [10],
            "ed_diag_ed": ["['3320']"],
            "ed_diag_hosp": ["['G20']"],
        }
    )
    out = explode_diagnoses(df, version={"ed_diag_ed": 10})
    assert {(r.icd_code, r.icd_version) for r in out.itertuples()} == {("3320", 10), ("G20", 10)}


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
