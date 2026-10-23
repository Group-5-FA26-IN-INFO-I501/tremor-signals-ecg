import pandas as pd

from tremor import check_diag_file as c


def test_shape_hides_content():
    assert c.shape("['G20', 'I48.0']") == "['A99', 'A99.9']"


def test_code_kind():
    assert c.code_kind("G20") == "icd10" and c.code_kind("3320") == "icd9" and c.code_kind("zz") == "other"


def test_diag_summary_counts_formats():
    s = c.diag_summary(pd.Series(["['G20', 'I10']", "[]", None, "['3320']", "garbage words"]))
    assert s["rows"] == 5 and s["non_empty"] == 3 and s["codes"] >= 3
    assert s["code_kinds"]["icd10"] == 2 and s["code_kinds"]["icd9"] == 1


def test_unparseable_cell_is_counted():
    assert c.diag_summary(pd.Series(["[]()"]))["parsed_to_nothing"] == 1


def test_column_report():
    r = c.column_report(["study_id", "hosp_diag_hosp", "mystery"])
    assert "ed_diag_ed" in r["diagnosis_missing"] and r["extra"] == ["mystery"]
