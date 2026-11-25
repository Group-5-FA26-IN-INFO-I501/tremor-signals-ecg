"""Acceptance tests for src/tremor/build_table.py (brief 012). Synthetic frames and a fake connection only."""
import numpy as np
import pandas as pd
import pytest

from tremor import build_table
from tremor.analysis_table import ALL_COLUMNS, INDEPENDENT_LEADS, FLAG_COLS, TREMOR_COLS

REPORT_COLS = [f"report_{i}" for i in range(18)]


def _cohort():
    return pd.DataFrame({"subject_id": [1, 2, 3, 4, 5, 6], "study_id": [10, 20, 30, 40, 50, 60],
                         "match_group": [0, 0, 0, 1, 1, 1], "label": [1, 0, 0, 1, 0, 0]})


def _context():
    return pd.DataFrame({"study_id": [10, 20, 30, 40, 50, 60], "gender": ["M", "M", "M", "F", "F", "F"],
                         "age": [75, 73, 77, 68, 70, 66]})


def _measurements():
    rows = []
    for sid, study in zip([1, 2, 3, 4, 5, 6], [10, 20, 30, 40, 50, 60]):
        row = {"study_id": study, "subject_id": sid, "rr_interval": 1000, "p_onset": 100, "p_end": 200,
               "qrs_onset": 250, "qrs_end": 340, "t_end": 650, "p_axis": 45, "qrs_axis": 40, "t_axis": 50}
        for c in REPORT_COLS:
            row[c] = ""
        row["report_0"] = "Ventricular paced rhythm" if study == 10 else "Normal sinus rhythm"
        rows.append(row)
    return pd.DataFrame(rows)


def _tremor_long(studies_full=(10, 20, 30, 40, 50), study_few=60):
    """Full studies get all 8 independent leads; study_few gets only 3 (below MIN_LEADS); 60 may be omitted."""
    rng = np.random.default_rng(0)
    rows = []
    for study in studies_full:
        for lead in INDEPENDENT_LEADS:
            rows.append({"study_id": study, "lead": lead, "band_power": float(rng.uniform(0.001, 0.003)),
                         "rel_band_power": float(rng.uniform(0.02, 0.06)), "peak_freq_hz": float(rng.uniform(4, 8))})
    if study_few is not None:
        for lead in INDEPENDENT_LEADS[:3]:
            rows.append({"study_id": study_few, "lead": lead, "band_power": 0.002, "rel_band_power": 0.04,
                         "peak_freq_hz": 6.0})
    return pd.DataFrame(rows)


def test_assemble_produces_valid_all_columns_table():
    table = build_table.assemble_analysis_table(_cohort(), _measurements(), _context(), _tremor_long())
    assert list(table.columns) == ALL_COLUMNS
    assert len(table) == 6
    assert table["subject_id"].is_unique
    assert set(table["label"]) == {0, 1}
    assert table.loc[table["study_id"] == 10, "heart_rate_bpm"].iloc[0] == pytest.approx(60.0)
    assert table.loc[table["study_id"] == 10, "flag_pacemaker"].iloc[0]
    assert not table.loc[table["study_id"] == 20, "flag_pacemaker"].iloc[0]


def test_tremor_summary_joins_and_suppresses_few_leads():
    table = build_table.assemble_analysis_table(_cohort(), _measurements(), _context(), _tremor_long())
    full = table.loc[table["study_id"] == 10].iloc[0]
    assert full["tremor_n_leads"] == 8
    assert pd.notna(full["tremor_band_power_median"])
    few = table.loc[table["study_id"] == 60].iloc[0]
    assert few["tremor_n_leads"] == 3
    assert pd.isna(few["tremor_band_power_median"])


def test_study_with_no_waveforms_gets_zero_leads_and_nan_tremor():
    table = build_table.assemble_analysis_table(_cohort(), _measurements(), _context(),
                                                _tremor_long(studies_full=(10, 20, 30, 40, 50), study_few=None))
    row = table.loc[table["study_id"] == 60].iloc[0]
    assert row["tremor_n_leads"] == 0
    assert all(pd.isna(row[c]) for c in TREMOR_COLS)


def test_empty_tremor_still_builds():
    table = build_table.assemble_analysis_table(_cohort(), _measurements(), _context(),
                                                pd.DataFrame(columns=["study_id", "lead", "band_power",
                                                                      "rel_band_power", "peak_freq_hz"]))
    assert list(table.columns) == ALL_COLUMNS
    assert (table["tremor_n_leads"] == 0).all()


def test_n_leads_is_int_and_flags_are_bool():
    table = build_table.assemble_analysis_table(_cohort(), _measurements(), _context(), _tremor_long())
    assert table["tremor_n_leads"].dtype.kind == "i"
    for col in FLAG_COLS:
        assert table[col].dtype == bool


class FakeCursor:
    def __init__(self, log): self.log = log
    def execute(self, sql, params=None): self.log.append(sql)
    def close(self): pass


class FakeConn:
    def __init__(self): self.executed = []
    def cursor(self, *a, **k): return FakeCursor(self.executed)


def test_build_and_store_with_fake_connection(monkeypatch):
    monkeypatch.setenv("MYSQL_DATABASE_DEMO", "same_db")
    monkeypatch.setenv("MYSQL_DATABASE_PROD", "same_db")
    monkeypatch.setenv("MYSQL_CREDENTIALS_FILE", "/nonexistent/none")
    monkeypatch.setattr(build_table, "load_tabular", lambda conn, env: (_measurements(), _context()))
    rendered = {build_table.render(build_table.COHORT_SQL, "prod"): _cohort(),
                build_table.render(build_table.TREMOR_SQL, "prod"): _tremor_long()}
    monkeypatch.setattr(build_table, "fetch_df", lambda conn, sql, params=None: rendered[sql].copy())
    captured = {}
    monkeypatch.setattr(build_table, "insert_df", lambda conn, table, df: captured.update(table=table, df=df.copy()) or len(df))
    conn = FakeConn()
    table = build_table.build_analysis_table(conn, "prod")
    assert list(table.columns) == ALL_COLUMNS and len(table) == 6
    n = build_table.store_analysis_table(conn, table, "prod")
    assert n == 6
    assert any("DELETE FROM `prod_analysis_table`" in s for s in conn.executed)
    assert captured["table"] == "prod_analysis_table"
    assert list(captured["df"].columns) == ALL_COLUMNS
