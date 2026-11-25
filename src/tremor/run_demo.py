"""End-to-end demo: cohort rows from MySQL -> waveform features -> tremor_features table.

    python -m tremor.run_demo --limit 20
    python -m tremor.run_demo --limit 20 --all-ecgs      # ignore cohort, use any demo ECGs
    python -m tremor.run_demo --limit 20 --local-dir <folder>  # read a downloaded copy

The ECG demo waveforms are open, so wfdb streams them from PhysioNet (needs internet),
unless --local-dir <folder> points at a downloaded copy of the files/ tree.
Note the 100-patient demo rarely has Parkinson's cases; --all-ecgs is for testing the
signal code only. Real results need the full MIMIC-IV-ECG + Ext-ICD data.
"""
from __future__ import annotations

import argparse
import posixpath

import pandas as pd

from tremor.db import fetch_df, get_conn, insert_df, render, resolve_env, tbl
from tremor.features import local_record_features, record_features

PN_DIRS = {"demo": "mimic-iv-ecg-demo/0.1", "prod": "mimic-iv-ecg/1.0"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--all-ecgs", action="store_true")
    ap.add_argument("--env", choices=["demo", "prod"], default=None)
    ap.add_argument("--local-dir", default=None)
    a = ap.parse_args()

    env = resolve_env(a.env)
    with get_conn(env) as conn:
        if a.all_ecgs:
            recs = fetch_df(conn, render("SELECT study_id, path FROM {ecg_records} LIMIT %s", env), (a.limit,))
        else:
            recs = fetch_df(
                conn,
                render("SELECT c.study_id, e.path FROM {cohort} c JOIN {ecg_records} e USING (study_id) LIMIT %s", env),
                (a.limit,),
            )
        if recs.empty:
            print("No records to process (cohort empty? try --all-ecgs).")
            return
        rows = []
        for r in recs.itertuples():
            # path like 'files/p1000/p10000032/s40689238/40689238'
            if a.local_dir:
                feats = local_record_features(a.local_dir, r.path)
            else:
                d, name = posixpath.split(r.path)
                feats = record_features(name, pn_dir=f"{PN_DIRS[env]}/{d}")
            for lead, f in feats.items():
                rows.append({"study_id": r.study_id, "lead": lead, **f})
        df = pd.DataFrame(rows)
        print(insert_df(conn, tbl("tremor_features", env), df), "feature rows written")


if __name__ == "__main__":
    main()
