"""Acceptance tests for cohort v2 (brief: docs/briefs/010-cohort-v2.md).

These tests are the definition of done. Do not edit them to make them pass; change the code.
Everything here is synthetic: made-up IDs, dates and ages, and a fake database connection.
"""
import numpy as np
import pandas as pd
import pytest

from tremor import cohort, db


def ecg(subject, study, time="2150-01-01 10:00", gender="M", age=70, dod=None, edh=1):
    return {"subject_id": subject, "study_id": study, "ecg_time": time, "gender": gender, "age": age, "dod": dod,
            "ecg_taken_in_ed_or_hosp": edh}


def frame(*rows):
    return pd.DataFrame(list(rows), columns=cohort.ECG_COLUMNS)


def controls_for(n, start_subject, start_study, gender="M", age=70):
    return [ecg(start_subject + i, start_study + i, gender=gender, age=age) for i in range(n)]


@pytest.fixture
def same_db(monkeypatch):
    monkeypatch.setenv("MYSQL_DATABASE_DEMO", "same_db")
    monkeypatch.setenv("MYSQL_DATABASE_PROD", "same_db")
    monkeypatch.setenv("MYSQL_CREDENTIALS_FILE", "/nonexistent/none")


def test_constants():
    assert cohort.AGE_TOL == 5 and cohort.RATIO == 3 and cohort.SUPPRESS_BELOW == 11
    assert cohort.STEP_NAMES == ["all ECGs", "ED or hospital ECGs", "eligible ECGs", "patients with an index ECG",
                                 "matched cohort"]
    assert cohort.ECG_COLUMNS == ["subject_id", "study_id", "ecg_time", "gender", "age", "dod",
                                  "ecg_taken_in_ed_or_hosp"]
    assert cohort.COHORT_COLUMNS == ["subject_id", "study_id", "label", "match_group", "gender", "age"]
    assert not hasattr(cohort, "PROD_FIRST_ECG_SQL")


def test_eligible_ecgs_applies_each_rule():
    e = frame(
        ecg(1, 11),                                            # eligible
        ecg(2, 12, edh=0),                                     # not ED or hospital
        ecg(3, 13, gender=None),                               # sex missing
        ecg(4, 14, gender="U"),                                # sex not M or F
        ecg(5, 15, age=None),                                  # age missing
        ecg(6, 16, time=None),                                 # time missing
        ecg(7, 17, time="2150-01-05 08:00", dod="2150-01-04"),  # after death
        ecg(8, 18, time="2150-01-04 23:00", dod="2150-01-04"),  # same day as death: eligible
        ecg(9, 19),                                            # ineligible study (paced or no measurements)
    )
    out = cohort.eligible_ecgs(e, {19})
    assert sorted(out["study_id"]) == [11, 18]
    assert list(out.index) == [0, 1]


def test_pick_index_ecgs_earliest_then_lowest_study():
    e = frame(
        ecg(1, 30, time="2150-03-01 10:00"),
        ecg(1, 20, time="2150-02-01 10:00"),
        ecg(2, 45, time="2150-01-01 10:00"),
        ecg(2, 41, time="2150-01-01 10:00"),   # tie with 45 at the same time: lowest study_id wins
        ecg(2, 40, time="2150-06-01 10:00"),
    )
    e["ecg_time"] = pd.to_datetime(e["ecg_time"])
    out = cohort.pick_index_ecgs(e)
    assert list(out["subject_id"]) == [1, 2]
    assert list(out["study_id"]) == [20, 41]


def test_case_index_is_the_diagnosis_linked_ecg():
    e = frame(ecg(1, 100, time="2150-01-01 10:00"),           # earlier ECG without the code
              ecg(1, 101, time="2150-05-01 10:00"),           # G20 linked to this ECG
              *controls_for(3, 500, 5000))
    out, _ = cohort.assemble_cohort(e, case_study_ids={101}, exclude_subject_ids={1}, ineligible_study_ids=set())
    case = out[out["label"] == 1]
    assert list(case["study_id"]) == [101]


def test_case_without_an_eligible_linked_ecg_is_neither_case_nor_control():
    e = frame(ecg(1, 100), ecg(1, 101, time="2150-05-01"), *controls_for(3, 500, 5000))
    out, _ = cohort.assemble_cohort(e, case_study_ids={101}, exclude_subject_ids=set(), ineligible_study_ids={101})
    assert 1 not in set(out["subject_id"])
    assert out.empty


def test_controls_exclude_g20_g25_and_case_linked_patients():
    e = frame(ecg(1, 100, age=70),
              ecg(2, 200, age=70),     # G25 (excluded) patient
              ecg(3, 300, age=70),     # has a case-linked ECG that is not eligible
              ecg(3, 301, age=70, edh=0),
              *controls_for(3, 500, 5000))
    out, _ = cohort.assemble_cohort(e, case_study_ids={100, 301}, exclude_subject_ids={1, 2},
                                    ineligible_study_ids=set())
    controls = set(out.loc[out["label"] == 0, "subject_id"])
    assert controls == {500, 501, 502}
    assert {2, 3}.isdisjoint(set(out["subject_id"]))


def test_tied_case_ecgs_give_one_case_and_full_groups():
    e = frame(ecg(1, 100, time="2150-01-01 10:00"), ecg(1, 101, time="2150-01-01 10:00"),
              *controls_for(6, 500, 5000))
    out, _ = cohort.assemble_cohort(e, case_study_ids={100, 101}, exclude_subject_ids={1},
                                    ineligible_study_ids=set())
    assert (out["label"] == 1).sum() == 1
    assert list(out.loc[out["label"] == 1, "study_id"]) == [100]
    assert out["subject_id"].is_unique
    assert out.groupby("match_group")["label"].sum().eq(1).all()
    assert (out["label"] == 0).sum() == 3


def test_matching_rules_and_dropped_unmatched_cases():
    e = frame(
        ecg(1, 100, gender="F", age=60),
        ecg(2, 200, gender="M", age=80),
        ecg(3, 300, gender="M", age=20),                         # no control within 5 years: dropped
        ecg(500, 5000, gender="F", age=64), ecg(501, 5001, gender="F", age=56),
        ecg(502, 5002, gender="M", age=60),                      # wrong sex for case 1, too young for case 2
        ecg(503, 5003, gender="M", age=85), ecg(504, 5004, gender="M", age=75), ecg(505, 5005, gender="M", age=81),
        ecg(506, 5006, gender="M", age=79), ecg(507, 5007, gender="F", age=66),   # 66 is outside 60 +/- 5
    )
    out, _ = cohort.assemble_cohort(e, case_study_ids={100, 200, 300}, exclude_subject_ids={1, 2, 3},
                                    ineligible_study_ids=set())
    assert list(out.columns) == cohort.COHORT_COLUMNS
    assert set(out.loc[out["label"] == 1, "subject_id"]) == {1, 2}
    assert sorted(out["match_group"].unique()) == [0, 1]
    for _, g in out.groupby("match_group"):
        c = g[g["label"] == 1].iloc[0]
        ctrl = g[g["label"] == 0]
        assert 1 <= len(ctrl) <= 3
        assert (ctrl["gender"] == c["gender"]).all()
        assert ((ctrl["age"] - c["age"]).abs() <= 5).all()
    assert set(out.loc[out["match_group"] == out.loc[out.subject_id == 1, "match_group"].iloc[0], "subject_id"]) \
        == {1, 500, 501}
    for col in ["subject_id", "study_id", "label", "match_group"]:
        assert out[col].dtype.kind == "i"


def test_result_does_not_depend_on_row_order():
    rows = [ecg(s, s * 10, gender="M" if s % 2 else "F", age=50 + s % 20) for s in range(1, 120)]
    e = frame(*rows)
    cases = {s * 10 for s in range(1, 120, 9)}
    excl = {s for s in range(1, 120, 9)}
    a, _ = cohort.assemble_cohort(e, cases, excl, set())
    b, _ = cohort.assemble_cohort(e.sample(frac=1, random_state=3), cases, excl, set())
    pd.testing.assert_frame_equal(a.reset_index(drop=True), b.reset_index(drop=True))


def test_steps_counts():
    e = frame(ecg(1, 100), ecg(1, 99, edh=0), ecg(7, 700, age=None),
              *controls_for(4, 500, 5000))
    out, steps = cohort.assemble_cohort(e, {100}, {1}, set())
    assert list(steps.columns) == ["step", "count"]
    assert list(steps["step"]) == cohort.STEP_NAMES
    assert list(steps["count"]) == [7, 6, 5, 5, 4]
    assert all(isinstance(v, int) for v in steps["count"])


def test_suppress_steps():
    s = pd.DataFrame({"step": ["a", "b", "c", "d"], "count": [5000, 10, 1, 0]})
    out = cohort.suppress_steps(s)
    assert list(out["count"]) == [5000, "<11", "<11", 0]
    assert list(s["count"]) == [5000, 10, 1, 0]


def test_validate_cohort_catches_problems():
    good = pd.DataFrame({"subject_id": [1, 2, 3], "study_id": [10, 20, 30], "label": [1, 0, 0],
                         "match_group": [0, 0, 0], "gender": ["M", "M", "M"], "age": [70, 72, 68]})
    cohort.validate_cohort(good)
    bad = [good.assign(subject_id=[1, 2, 2]),
           good.assign(label=[0, 0, 0]),
           good.assign(label=[1, 1, 0]),
           good.assign(gender=["M", "F", "M"]),
           good.assign(age=[70, 76, 68]),
           good.iloc[:1]]
    for b in bad:
        with pytest.raises(ValueError):
            cohort.validate_cohort(b)


def test_queries_render_for_both_envs(same_db):
    prod = cohort.queries("prod")
    assert prod == (cohort.PROD_ECGS_SQL, cohort.PROD_CASE_STUDIES_SQL, cohort.PROD_EXCLUDE_SQL,
                    cohort.PROD_NO_MEASUREMENTS_SQL, cohort.PROD_REPORTS_SQL)
    assert len(cohort.queries("demo")) == 3
    for q in prod:
        text = db.render(q, "prod")
        assert "{" not in text and "prod_" in text
    assert "report_17" in cohort.PROD_REPORTS_SQL and "CONCAT_WS" in cohort.PROD_REPORTS_SQL
    assert "IS NULL" in cohort.PROD_NO_MEASUREMENTS_SQL


class FakeCursor:
    def __init__(self, log):
        self.log = log

    def execute(self, sql, params=None):
        self.log.append(sql)

    def close(self):
        pass


class FakeConn:
    def __init__(self):
        self.executed = []

    def cursor(self, *a, **k):
        return FakeCursor(self.executed)


def test_build_prod_with_fake_connection(same_db, monkeypatch, tmp_path, capsys):
    ecgs = frame(ecg(1, 100), ecg(1, 101, time="2150-01-01 10:00"),      # tie: one case only
                 ecg(2, 200, age=71), ecg(9, 900, age=70),                # 9 is paced
                 *controls_for(6, 500, 5000))
    answers = {
        cohort.PROD_ECGS_SQL: ecgs,
        cohort.PROD_CASE_STUDIES_SQL: pd.DataFrame({"study_id": [100, 101, 200]}),
        cohort.PROD_EXCLUDE_SQL: pd.DataFrame({"subject_id": [1, 2]}),
        cohort.PROD_NO_MEASUREMENTS_SQL: pd.DataFrame({"study_id": [5005]}),
        cohort.PROD_REPORTS_SQL: pd.DataFrame({"study_id": [900], "subject_id": [9], "report_0": ["paced rhythm"]}),
    }
    rendered = {db.render(k, "prod"): v for k, v in answers.items()}

    def fake_fetch(conn, sql, params=None):
        return rendered[sql].copy()

    inserted = {}
    monkeypatch.setattr(cohort, "fetch_df", fake_fetch)
    monkeypatch.setattr(cohort, "insert_df", lambda conn, table, df: inserted.update(table=table, df=df.copy()))
    monkeypatch.setattr(cohort, "pacemaker_study_ids", lambda reports: set(reports["study_id"]))
    conn = FakeConn()
    steps_path = tmp_path / "tables" / "cohort_steps.csv"
    out = cohort.build(conn, "prod", steps_path=steps_path)

    assert (out["label"] == 1).sum() == 2
    assert out["subject_id"].is_unique and 9 not in set(out["subject_id"]) and 505 not in set(out["subject_id"])
    assert any(s.startswith("DELETE FROM `prod_cohort`") for s in conn.executed)
    assert inserted["table"] == "prod_cohort"
    assert list(inserted["df"].columns) == ["subject_id", "study_id", "label", "match_group"]
    written = pd.read_csv(steps_path)
    assert list(written["step"]) == cohort.STEP_NAMES
    assert written["count"].astype(str).str.fullmatch(r"\d+|<11").all()
    assert "<11" in set(written["count"].astype(str))      # every count in this tiny example is small
    printed = capsys.readouterr().out
    assert "matched cohort" in printed and "500" not in printed and "5000" not in printed


def test_build_demo_keeps_one_ecg_per_patient(same_db, monkeypatch):
    first = pd.DataFrame({"subject_id": [1, 1, 500, 501, 502], "study_id": [11, 10, 50, 51, 52],
                          "gender": ["M"] * 5, "age": [70] * 5})
    answers = {cohort.FIRST_ECG_SQL: first, cohort.CASE_SQL: pd.DataFrame({"subject_id": [1]}),
               cohort.EXCLUDE_SQL: pd.DataFrame({"subject_id": [1]})}
    rendered = {db.render(k, "demo"): v for k, v in answers.items()}
    monkeypatch.setattr(cohort, "fetch_df", lambda conn, sql, params=None: rendered[sql].copy())
    inserted = {}
    monkeypatch.setattr(cohort, "insert_df", lambda conn, table, df: inserted.update(df=df.copy()))
    out = cohort.build(FakeConn(), "demo")
    assert out["subject_id"].is_unique
    assert list(out.loc[out["label"] == 1, "study_id"]) == [10]
    assert len(inserted["df"]) == 4


def test_pacemaker_study_ids_uses_report_flags():
    pytest.importorskip("tremor.tabular")
    reports = pd.DataFrame({"study_id": [1, 2, 3], "subject_id": [7, 8, 9],
                            "report_0": ["Sinus rhythm Ventricular paced rhythm", "Sinus rhythm Normal ECG",
                                         "Wandering atrial pacemaker"]})
    assert cohort.pacemaker_study_ids(reports) == {1}


# --- drop_unmatchable (merged from #21, which landed first) ---
from tremor.cohort import drop_unmatchable, match_controls  # noqa: E402


def _unmatchable_ecgs():
    return pd.DataFrame({"subject_id": [1, 2, 3, 4, 5, 6, 7, 8], "study_id": [11, 12, 13, 14, 15, 16, 17, 18],
                         "gender": ["M", None, np.nan, "", "F", "M", "F", None],
                         "age": [70, 70, 70, 70, 70, None, np.nan, None]})


def test_drop_unmatchable_removes_missing_sex_and_missing_age():
    out, counts = drop_unmatchable(_unmatchable_ecgs())
    assert list(out.subject_id) == [1, 5]
    assert counts == {"no_sex": 4, "no_age": 3}


def test_drop_unmatchable_keeps_everything_when_sex_and_age_are_known():
    df = _unmatchable_ecgs().assign(gender=["M", "F"] * 4, age=[60, 61, 62, 63, 64, 65, 66, 67])
    out, counts = drop_unmatchable(df)
    assert len(out) == 8 and counts == {"no_sex": 0, "no_age": 0}


def test_drop_unmatchable_keeps_age_zero():
    out, _ = drop_unmatchable(pd.DataFrame({"subject_id": [1], "study_id": [11], "gender": ["F"], "age": [0]}))
    assert len(out) == 1


def test_unmatchable_case_is_not_left_in_cohort_without_controls():
    ecg, _ = drop_unmatchable(_unmatchable_ecgs())
    case_ids = {1, 2, 6}
    out = match_controls(ecg[ecg.subject_id.isin(case_ids)], ecg[~ecg.subject_id.isin(case_ids)])
    assert set(out.subject_id).isdisjoint({2, 6})
    assert out.gender.notna().all() and out.age.notna().all()
