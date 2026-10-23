from tremor import check_ecg_files as c


def test_schema_columns_reads_real_schema():
    t = c.schema_columns("\n".join((c.SQL_DIR / f).read_text() for f in c.SCHEMAS))
    assert "study_id" in t["machine_measurements"] and "report_17" in t["machine_measurements"]
    assert "INDEX" not in t["machine_measurements"] and "idx_mm_subject" not in t["machine_measurements"]
    assert "subject_id" in t["ecg_records"]


def test_compare_sorts_columns():
    r = c.compare(["a", "b", "x"], ["a", "b", "c"])
    assert r == {"loaded": ["a", "b"], "left_null": ["c"], "ignored": ["x"]}


def test_undocumented_skips_report_columns():
    assert c.undocumented(["rr_interval", "t_end", "report_3"], "rr_interval: heart rate") == ["t_end"]


def test_header_reads_only_first_row(tmp_path):
    p = tmp_path / "f.csv"
    p.write_text("a,b\n1,2\n")
    assert c.header(p) == ["a", "b"]
