from tremor import verify_ecg as v

COUNTS = {"records": 1000, "measurements": 1000, "patients": 400, "measurements_without_record": 0,
          "records_without_measurements": 0}
STATS = {"rr_mean": 850.0, "qrs_mean": 95.0, "rr_nonpositive": 0, **{f"null_{c}": 0.01 for c in v.INTERVAL_COLS}}


def test_clean_load_has_no_warnings():
    assert v.assess(COUNTS, STATS) == []


def test_unit_problem_is_flagged():
    out = v.assess(COUNTS, {**STATS, "rr_mean": 425.0, "qrs_mean": 48.0})
    assert any("rr_interval" in w for w in out) and any("QRS" in w for w in out)


def test_partial_load_and_orphans_are_flagged():
    out = v.assess({**COUNTS, "measurements": 900, "measurements_without_record": 3}, STATS)
    assert any("differ" in w for w in out) and any("no matching record" in w for w in out)


def test_empty_table_short_circuits():
    assert len(v.assess({**COUNTS, "records": 0}, STATS)) == 1


def test_sql_uses_placeholders_only():
    assert "{machine_measurements}" in v.STATS_SQL and "{ecg_records}" in v.COUNTS_SQL
    rendered = v.render(v.STATS_SQL, "prod")
    assert "{" not in rendered and rendered.endswith("machine_measurements")
