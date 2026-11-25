"""Build the Parkinson's vs matched-control cohort.

Prod cases are patients with an eligible ECG whose study has an ICD-10 G20 code in
`ecg_diagnosis`, so the diagnosis is linked to that ECG's ED or hospital stay. Controls have
no G20 or G25 code on any ECG and no ECG in the case study list. Each patient contributes one
ECG (earliest, lowest study_id on ties), matched on sex and age (+/- AGE_TOL years), up to
RATIO controls per case. ECGs with no recorded sex or age are dropped before matching.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from tremor.db import fetch_df, get_conn, insert_df, render, resolve_env, tbl

AGE_TOL = 5
RATIO = 3
SUPPRESS_BELOW = 11
STEP_NAMES = ["all ECGs", "ED or hospital ECGs", "eligible ECGs", "patients with an index ECG", "matched cohort"]
ECG_COLUMNS = ["subject_id", "study_id", "ecg_time", "gender", "age", "dod", "ecg_taken_in_ed_or_hosp"]
COHORT_COLUMNS = ["subject_id", "study_id", "label", "match_group", "gender", "age"]

CASE_SQL = """
SELECT DISTINCT subject_id FROM {diagnoses_icd}
WHERE (icd_version = 10 AND icd_code LIKE 'G20%%')
   OR (icd_version = 9  AND icd_code = '3320')
"""
EXCLUDE_SQL = """
SELECT DISTINCT subject_id FROM {diagnoses_icd}
WHERE (icd_version = 10 AND (icd_code LIKE 'G20%%' OR icd_code LIKE 'G25%%'))
   OR (icd_version = 9  AND (icd_code LIKE '332%%' OR icd_code = '3331'))
"""
FIRST_ECG_SQL = """
SELECT e.subject_id, e.study_id, p.gender, p.anchor_age AS age
FROM {ecg_records} e
JOIN {patients} p USING (subject_id)
JOIN (SELECT subject_id, MIN(ecg_time) t FROM {ecg_records} GROUP BY subject_id) f
  ON f.subject_id = e.subject_id AND f.t = e.ecg_time
"""

# PROD: Ext-ICD tables (ICD-10 only, ED/hospital ECGs only)
PROD_CASE_SQL = """
SELECT DISTINCT subject_id FROM {ecg_diagnosis} WHERE icd_code LIKE 'G20%%'
"""
PROD_EXCLUDE_SQL = """
SELECT DISTINCT subject_id FROM {ecg_diagnosis}
WHERE icd_code LIKE 'G20%%' OR icd_code LIKE 'G25%%'
"""
PROD_ECGS_SQL = """
SELECT subject_id, study_id, ecg_time, gender, age, dod, ecg_taken_in_ed_or_hosp
FROM {ecg_context}
"""
PROD_NO_MEASUREMENTS_SQL = """
SELECT c.study_id
FROM {ecg_context} c
LEFT JOIN {machine_measurements} m ON m.study_id = c.study_id
WHERE c.ecg_taken_in_ed_or_hosp = 1 AND m.study_id IS NULL
"""
PROD_REPORTS_SQL = """
SELECT m.study_id, m.subject_id,
       CONCAT_WS(' ', m.report_0, m.report_1, m.report_2, m.report_3, m.report_4, m.report_5,
                 m.report_6, m.report_7, m.report_8, m.report_9, m.report_10, m.report_11,
                 m.report_12, m.report_13, m.report_14, m.report_15, m.report_16, m.report_17) AS report_0
FROM {machine_measurements} m
JOIN {ecg_context} c ON c.study_id = m.study_id
WHERE c.ecg_taken_in_ed_or_hosp = 1
"""
PROD_CASE_STUDIES_SQL = """
SELECT DISTINCT study_id FROM {ecg_diagnosis} WHERE icd_code LIKE 'G20%%'
"""


def queries(env: str) -> tuple[str, ...]:
    """SQL strings for one environment. Prod returns five queries, demo returns three."""
    if env == "prod":
        return (PROD_ECGS_SQL, PROD_CASE_STUDIES_SQL, PROD_EXCLUDE_SQL, PROD_NO_MEASUREMENTS_SQL,
                PROD_REPORTS_SQL)
    return FIRST_ECG_SQL, CASE_SQL, EXCLUDE_SQL


def drop_unmatchable(ecg: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Remove ECGs with no recorded sex or age. They cannot be matched, so they leave the cohort entirely.

    Returns the kept rows and counts {"no_sex": n, "no_age": n}. A row missing both is counted in both.
    """
    sex = ecg["gender"]
    has_sex = sex.notna() & (sex.astype(str).str.strip() != "")
    has_age = pd.to_numeric(ecg["age"], errors="coerce").notna()
    counts = {"no_sex": int((~has_sex).sum()), "no_age": int((~has_age).sum())}
    return ecg[has_sex & has_age], counts


def match_controls(cases: pd.DataFrame, pool: pd.DataFrame, ratio=RATIO, tol=AGE_TOL,
                   seed=0) -> pd.DataFrame:
    """Greedy sex + age matching without replacement.

    Cases are taken in ascending subject_id order and the pool is sorted by subject_id before
    the seeded shuffle, so the result does not depend on input row order. Returns the columns
    of `cases` plus `label` and `match_group`.
    """
    columns = list(cases.columns) + ["label", "match_group"]
    if cases.empty:
        return pd.DataFrame(columns=columns)
    case_cols = list(cases.columns)
    cases = cases.sort_values("subject_id", kind="mergesort").reset_index(drop=True)
    pool = pool.sort_values("subject_id", kind="mergesort").reset_index(drop=True)
    rng = np.random.default_rng(seed)
    pool = pool.sample(frac=1, random_state=int(rng.integers(1 << 31))).copy()
    used: set[int] = set()
    out = []
    for gid, (_, c) in enumerate(cases.iterrows()):
        case_row = {col: c[col] for col in case_cols}
        case_row.update(label=1, match_group=gid)
        out.append(case_row)
        ok = pool[
            (pool.gender == c.gender)
            & ((pool.age - c.age).abs() <= tol)
            & (~pool.subject_id.isin(used))
        ].head(ratio)
        for _, r in ok.iterrows():
            used.add(int(r.subject_id))
            control_row = {col: r[col] for col in case_cols}
            control_row.update(label=0, match_group=gid)
            out.append(control_row)
    return pd.DataFrame(out, columns=columns)


def eligible_ecgs(ecgs: pd.DataFrame, ineligible_study_ids: set[int]) -> pd.DataFrame:
    """Apply the eligibility rules and return eligible rows, index reset."""
    out = ecgs.copy()
    out["ecg_time"] = pd.to_datetime(out["ecg_time"], errors="coerce")
    out["dod"] = pd.to_datetime(out["dod"], errors="coerce")
    mask = (
        (out["ecg_taken_in_ed_or_hosp"] == 1)
        & out["gender"].isin(["M", "F"])
        & out["age"].notna()
        & out["ecg_time"].notna()
        & (out["dod"].isna() | (out["ecg_time"].dt.normalize() <= out["dod"]))
        & (~out["study_id"].isin(ineligible_study_ids))
    )
    return out.loc[mask].reset_index(drop=True)


def pick_index_ecgs(ecgs: pd.DataFrame) -> pd.DataFrame:
    """One ECG per subject: the earliest ecg_time, ties broken by the lowest study_id."""
    ordered = ecgs.sort_values(["subject_id", "ecg_time", "study_id"], kind="mergesort")
    index = ordered.drop_duplicates("subject_id", keep="first")
    return index.sort_values("subject_id", kind="mergesort").reset_index(drop=True)


def validate_cohort(cohort: pd.DataFrame, ratio: int = RATIO, tol: int = AGE_TOL) -> None:
    """Raise ValueError when the cohort breaks a rule. Messages never include patient values."""
    if cohort.empty:
        return
    if not cohort["subject_id"].is_unique:
        raise ValueError("subject_id must be unique in the cohort")
    for gid, group in cohort.groupby("match_group", sort=True):
        cases = group[group["label"] == 1]
        controls = group[group["label"] == 0]
        if len(cases) != 1:
            raise ValueError(f"match_group {gid} must have exactly one case")
        if not 1 <= len(controls) <= ratio:
            raise ValueError(f"match_group {gid} must have between 1 and {ratio} controls")
        case = cases.iloc[0]
        if (controls["gender"] != case["gender"]).any():
            raise ValueError(f"match_group {gid} has a control with the wrong sex")
        if pd.isna(case["age"]) or controls["age"].isna().any():
            raise ValueError(f"match_group {gid} has a missing age")
        if ((controls["age"] - case["age"]).abs() > tol).any():
            raise ValueError(f"match_group {gid} has a control outside the age tolerance")


def assemble_cohort(ecgs: pd.DataFrame, case_study_ids: set[int], exclude_subject_ids: set[int],
                    ineligible_study_ids: set[int], ratio: int = RATIO, tol: int = AGE_TOL,
                    seed: int = 0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build the matched cohort from raw ECG rows. Pure function, no database."""
    elig = eligible_ecgs(ecgs, ineligible_study_ids)
    cases = pick_index_ecgs(elig[elig["study_id"].isin(case_study_ids)])

    case_linked = set(ecgs.loc[ecgs["study_id"].isin(case_study_ids), "subject_id"])
    pool_mask = (~elig["subject_id"].isin(exclude_subject_ids)) & (~elig["subject_id"].isin(case_linked))
    pool = pick_index_ecgs(elig[pool_mask])

    matched = match_controls(cases, pool, ratio, tol, seed)
    if not matched.empty:
        with_control = set(matched.loc[matched["label"] == 0, "match_group"])
        matched = matched[matched["match_group"].isin(with_control)].copy()
        order = sorted(matched["match_group"].unique())
        renumber = {old: new for new, old in enumerate(order)}
        matched["match_group"] = matched["match_group"].map(renumber).astype(int)

    cohort = matched[COHORT_COLUMNS].copy()
    for col in ("subject_id", "study_id", "label", "match_group"):
        cohort[col] = cohort[col].astype(int)
    if not cohort.empty:
        validate_cohort(cohort, ratio, tol)

    ed_count = int((ecgs["ecg_taken_in_ed_or_hosp"] == 1).sum())
    counts = [len(ecgs), ed_count, len(elig), len(cases) + len(pool), len(cohort)]
    steps = pd.DataFrame({"step": STEP_NAMES, "count": pd.Series(counts, dtype=object)})
    return cohort, steps


def suppress_steps(steps: pd.DataFrame) -> pd.DataFrame:
    """Copy of the flow where counts from 1 to 10 become '<11'. Zero and 11+ stay as ints."""
    out = steps.copy()

    def _small(value):
        if isinstance(value, (int, np.integer)) and 1 <= int(value) < SUPPRESS_BELOW:
            return "<11"
        return value

    out["count"] = out["count"].map(_small)
    return out


def pacemaker_study_ids(reports: pd.DataFrame) -> set[int]:
    """Study ids whose machine report mentions a pacemaker or a paced rhythm."""
    from tremor.tabular import flag_reports

    flags = flag_reports(reports)
    if flags.empty or "flag_pacemaker" not in flags.columns:
        return set()
    hits = flags["flag_pacemaker"].fillna(False).astype(bool)
    return {int(v) for v in flags.loc[hits, "study_id"]}


def _id_set(df: pd.DataFrame, column: str) -> set[int]:
    """Set of ids from one column, empty when the frame has no rows or no such column."""
    return set() if df.empty or column not in df.columns else set(df[column])


def build(conn, env: str = "demo", steps_path=None) -> pd.DataFrame:
    """Build the cohort, validate it, then replace the cohort table. Never uses INSERT IGNORE."""
    if env == "prod":
        ecgs_sql, case_sql, exclude_sql, no_measure_sql, reports_sql = queries(env)
        ecgs = fetch_df(conn, render(ecgs_sql, env))
        case_studies = _id_set(fetch_df(conn, render(case_sql, env)), "study_id")
        exclude_subjects = _id_set(fetch_df(conn, render(exclude_sql, env)), "subject_id")
        no_measurements = _id_set(fetch_df(conn, render(no_measure_sql, env)), "study_id")
        reports = fetch_df(conn, render(reports_sql, env))
        ineligible = no_measurements | pacemaker_study_ids(reports)
        cohort, steps = assemble_cohort(ecgs, case_studies, exclude_subjects, ineligible)
        shown = suppress_steps(steps)
        for _, row in shown.iterrows():
            print(f"[{env}] {row['step']}: {row['count']}")
        if steps_path is not None:
            path = Path(steps_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            shown.to_csv(path, index=False)
    else:
        first_sql, case_sql, exclude_sql = queries(env)
        ecg = fetch_df(conn, render(first_sql, env)).copy()
        case_ids = _id_set(fetch_df(conn, render(case_sql, env)), "subject_id")
        excluded = _id_set(fetch_df(conn, render(exclude_sql, env)), "subject_id")
        print(f"[{env}] candidate ECGs {len(ecg)}, case patients {len(case_ids)}, "
              f"excluded patients {len(excluded)}")
        n_before = len(ecg)
        ecg, missing = drop_unmatchable(ecg)
        print(f"[{env}] dropped {n_before - len(ecg)} ECGs that cannot be matched "
              f"(no sex {missing['no_sex']}, no age {missing['no_age']})")
        ecg["ecg_time"] = ecg["study_id"]
        ecg = pick_index_ecgs(ecg)
        cases = ecg[ecg["subject_id"].isin(case_ids)]
        pool = ecg[~ecg["subject_id"].isin(excluded)]
        cohort = match_controls(cases, pool)
        if not cohort.empty:
            validate_cohort(cohort)

    if cohort.empty:
        return cohort
    cur = conn.cursor()
    cur.execute(f"DELETE FROM `{tbl('cohort', env)}`")
    cur.close()
    insert_df(conn, tbl("cohort", env), cohort[["subject_id", "study_id", "label", "match_group"]])
    return cohort


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--env", choices=["demo", "prod"], default=None)
    ap.add_argument("--steps-out", default=None)
    a = ap.parse_args()
    env = resolve_env(a.env)
    steps_path = a.steps_out
    if env == "prod" and steps_path is None:
        steps_path = "reports/real/tables/cohort_steps.csv"
    with get_conn(env) as conn:
        cohort = build(conn, env, steps_path=steps_path)
    if cohort.empty:
        print("No Parkinson's cases with an ECG in the demo data (expected: the 100-patient demo is tiny).")
        print("Use run_demo.py --all-ecgs to exercise the signal code, or move to the full data.")
    else:
        print(cohort.groupby("label").size())


if __name__ == "__main__":
    main()
