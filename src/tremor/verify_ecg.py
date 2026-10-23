"""Sanity check after loading the open ECG tables. Prints counts and summary statistics only, never rows.

    python -m tremor.verify_ecg            # prod environment
    python -m tremor.verify_ecg --env demo
"""
from __future__ import annotations

import argparse

from tremor.db import fetch_df, get_conn, render

INTERVAL_COLS = ["rr_interval", "p_onset", "p_end", "qrs_onset", "qrs_end", "t_end", "p_axis", "qrs_axis", "t_axis"]
# plausible averages if the interval columns are milliseconds (docs/MODELING_PLAN.md and tabular.UNIT_MS)
RR_MEAN_RANGE = (600, 1200)
QRS_MEAN_RANGE = (60, 140)
MAX_GAP = 0.01        # records vs measurements row counts may differ by this share before we warn
MAX_NULL_SHARE = 0.2

COUNTS_SQL = """
SELECT (SELECT COUNT(*) FROM {ecg_records}) AS records,
       (SELECT COUNT(*) FROM {machine_measurements}) AS measurements,
       (SELECT COUNT(DISTINCT subject_id) FROM {ecg_records}) AS patients,
       (SELECT COUNT(*) FROM {machine_measurements} m
          LEFT JOIN {ecg_records} r ON r.study_id = m.study_id WHERE r.study_id IS NULL) AS measurements_without_record,
       (SELECT COUNT(*) FROM {ecg_records} r
          LEFT JOIN {machine_measurements} m ON m.study_id = r.study_id WHERE m.study_id IS NULL) AS records_without_measurements
"""
STATS_SQL = (
    "SELECT COUNT(*) AS n, MIN(ecg_time) AS first_ecg, MAX(ecg_time) AS last_ecg, "
    "MIN(rr_interval) AS rr_min, AVG(rr_interval) AS rr_mean, MAX(rr_interval) AS rr_max, "
    "AVG(qrs_end - qrs_onset) AS qrs_mean, SUM(rr_interval <= 0) AS rr_nonpositive, "
    + ", ".join(f"AVG({c} IS NULL) AS null_{c}" for c in INTERVAL_COLS)
    + " FROM {machine_measurements}"
)


def assess(counts: dict, stats: dict) -> list[str]:
    """Plain-language warnings from the counts and statistics (empty list means nothing stands out)."""
    out = []
    if not counts["records"] or not counts["measurements"]:
        return ["a table is empty, nothing else can be checked"]
    gap = abs(counts["records"] - counts["measurements"]) / max(counts["records"], counts["measurements"])
    if gap > MAX_GAP:
        out.append(f"records ({counts['records']}) and measurements ({counts['measurements']}) differ by "
                   f"{gap:.1%}; a load may have stopped early, rerun the ecg step")
    if counts["measurements_without_record"]:
        out.append(f"{counts['measurements_without_record']} measurement rows have no matching record")
    if stats["rr_mean"] is not None and not RR_MEAN_RANGE[0] <= float(stats["rr_mean"]) <= RR_MEAN_RANGE[1]:
        out.append(f"mean rr_interval {float(stats['rr_mean']):.0f} is outside {RR_MEAN_RANGE}; the unit may not be ms "
                   "(check UNIT_MS in tabular.py)")
    if stats["qrs_mean"] is not None and not QRS_MEAN_RANGE[0] <= float(stats["qrs_mean"]) <= QRS_MEAN_RANGE[1]:
        out.append(f"mean QRS duration {float(stats['qrs_mean']):.0f} is outside {QRS_MEAN_RANGE}; check UNIT_MS in tabular.py")
    if stats["rr_nonpositive"]:
        out.append(f"{int(stats['rr_nonpositive'])} rows have rr_interval <= 0")
    for c in INTERVAL_COLS:
        share = float(stats[f"null_{c}"] or 0)
        if share > MAX_NULL_SHARE:
            out.append(f"{c} is empty in {share:.0%} of rows")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", default="prod", choices=["demo", "prod"])
    a = ap.parse_args()
    with get_conn(a.env) as conn:
        counts = fetch_df(conn, render(COUNTS_SQL, a.env)).iloc[0].to_dict()
        stats = fetch_df(conn, render(STATS_SQL, a.env)).iloc[0].to_dict()
    print("counts:", {k: int(v) for k, v in counts.items()})
    print("rr_interval min / mean / max:", stats["rr_min"], f"{float(stats['rr_mean'] or 0):.0f}", stats["rr_max"])
    print("mean QRS duration:", f"{float(stats['qrs_mean'] or 0):.0f}", " ECG dates:", stats["first_ecg"], "to", stats["last_ecg"])
    print("empty share:", {c: round(float(stats[f"null_{c}"] or 0), 3) for c in INTERVAL_COLS})
    warnings = assess(counts, stats)
    print("\n" + ("\n".join("WARNING: " + w for w in warnings) if warnings else "nothing stands out"))
    return 1 if warnings else 0


if __name__ == "__main__":
    raise SystemExit(main())
