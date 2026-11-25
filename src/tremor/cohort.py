"""Build the Parkinson's vs matched-control cohort.

Cases: a Parkinson's diagnosis code.
  demo: any MIMIC-IV hospital diagnosis ICD-10 G20* or ICD-9 332.0 (stored as '3320').
  prod: any ICD-10 G20* in the Ext-ICD ED or hospital diagnosis lists (Ext-ICD has no ICD-9 codes).
Controls: no code for Parkinson's, other extrapyramidal and movement disorders, or essential tremor:
ICD-10 G20* or G25* (G25* includes G25.0 essential tremor), plus in demo ICD-9 332* or 333.1 (stored as '3331').
In prod, cases and controls both come from ECGs taken in the ED or during a hospital stay.
Matched on sex and age (+/- AGE_TOL years), up to RATIO controls per case. One ECG per patient (earliest).
ECGs with no recorded sex or age are dropped before matching, for cases and controls alike.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from tremor.db import fetch_df, get_conn, insert_df, render, resolve_env, tbl

AGE_TOL = 5
RATIO = 3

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


def drop_unmatchable(ecg: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Remove ECGs with no recorded sex or age. They cannot be matched, so they leave the cohort entirely.

    Returns the kept rows and counts {"no_sex": n, "no_age": n}. A row missing both is counted in both.
    """
    sex = ecg["gender"]
    has_sex = sex.notna() & (sex.astype(str).str.strip() != "")
    has_age = pd.to_numeric(ecg["age"], errors="coerce").notna()
    counts = {"no_sex": int((~has_sex).sum()), "no_age": int((~has_age).sum())}
    return ecg[has_sex & has_age], counts


def match_controls(cases: pd.DataFrame, pool: pd.DataFrame, ratio=RATIO, tol=AGE_TOL, seed=0) -> pd.DataFrame:
    """Greedy sex + age matching without replacement. Returns rows with label and match_group."""
    rng = np.random.default_rng(seed)
    pool = pool.sample(frac=1, random_state=int(rng.integers(1 << 31))).copy()
    used: set[int] = set()
    out = []
    if cases.empty:
        return pd.DataFrame()
    for gid, (_, c) in enumerate(cases.iterrows()):
        out.append({**c.to_dict(), "label": 1, "match_group": gid})
        ok = pool[
            (pool.gender == c.gender)
            & ((pool.age - c.age).abs() <= tol)
            & (~pool.subject_id.isin(used))
        ].head(ratio)
        for _, r in ok.iterrows():
            used.add(int(r.subject_id))
            out.append({**r.to_dict(), "label": 0, "match_group": gid})
    return pd.DataFrame(out)


# PROD: Ext-ICD tables (ICD-10 only, ED/hospital ECGs only)
PROD_CASE_SQL = """
SELECT DISTINCT subject_id FROM {ecg_diagnosis} WHERE icd_code LIKE 'G20%%'
"""
PROD_EXCLUDE_SQL = """
SELECT DISTINCT subject_id FROM {ecg_diagnosis}
WHERE icd_code LIKE 'G20%%' OR icd_code LIKE 'G25%%'
"""
PROD_FIRST_ECG_SQL = """
SELECT e.subject_id, e.study_id, c.gender, c.age
FROM {ecg_records} e
JOIN {ecg_context} c USING (study_id)
JOIN (SELECT e2.subject_id, MIN(e2.ecg_time) t
      FROM {ecg_records} e2 JOIN {ecg_context} c2 USING (study_id)
      WHERE c2.ecg_taken_in_ed_or_hosp = 1 GROUP BY e2.subject_id) f
  ON f.subject_id = e.subject_id AND f.t = e.ecg_time
WHERE c.ecg_taken_in_ed_or_hosp = 1
"""


def queries(env: str) -> tuple[str, str, str]:
    if env == "prod":
        return PROD_FIRST_ECG_SQL, PROD_CASE_SQL, PROD_EXCLUDE_SQL
    return FIRST_ECG_SQL, CASE_SQL, EXCLUDE_SQL


def build(conn, env: str = "demo") -> pd.DataFrame:
    first_sql, case_sql, excl_sql = queries(env)
    ecg = fetch_df(conn, render(first_sql, env))
    case_ids = set(fetch_df(conn, render(case_sql, env)).get("subject_id", []))
    excl = set(fetch_df(conn, render(excl_sql, env)).get("subject_id", []))
    print(f"[{env}] candidate ECGs {len(ecg)}, case patients {len(case_ids)}, excluded patients {len(excl)}")
    n_before = len(ecg)
    ecg, missing = drop_unmatchable(ecg)
    print(f"[{env}] dropped {n_before - len(ecg)} ECGs that cannot be matched "
          f"(no sex {missing['no_sex']}, no age {missing['no_age']})")
    cases = ecg[ecg.subject_id.isin(case_ids)]
    pool = ecg[~ecg.subject_id.isin(excl)]
    cohort = match_controls(cases, pool)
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
    a = ap.parse_args()
    env = resolve_env(a.env)
    with get_conn(env) as conn:
        cohort = build(conn, env)
    if cohort.empty:
        print("No Parkinson's cases with an ECG in the demo data (expected: the 100-patient demo is tiny).")
        print("Use run_demo.py --all-ecgs to exercise the signal code, or move to the full data.")
    else:
        print(cohort.groupby("label").size())


if __name__ == "__main__":
    main()
