"""Batch version of run_demo: waveform features for the cohort, resumable and tolerant of bad records.

    python -m tremor.run_batch --env prod --dry-run          # how many records, how many already done
    python -m tremor.run_batch --env prod --limit 200        # try a small batch first
    python -m tremor.run_batch --env prod --workers 4        # the whole cohort

Each chunk is written to tremor_features as soon as it is done, and records that already have features are skipped,
so a stopped run picks up where it left off. Records that fail after the retries are listed in
data/batch_failures.csv (study ids and error text only) and tried again on the next run.
"""
from __future__ import annotations

import argparse
import csv
import posixpath
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Iterable, Iterator

import pandas as pd

from tremor.db import fetch_df, get_conn, insert_df, render, resolve_env, tbl
from tremor.download import DATA_DIR
from tremor.features import record_features
from tremor.run_demo import PN_DIRS

FAILURES = DATA_DIR / "batch_failures.csv"
APPROX_KB_PER_RECORD = 100   # rough guess (90 GB over about 800,000 ECGs), only used for the dry-run estimate

Extract = Callable[[str, str], dict]


def pending(recs: pd.DataFrame, done_ids: Iterable[int]) -> pd.DataFrame:
    """Records without features yet, in a stable order."""
    done = set(int(i) for i in done_ids)
    left = recs[~recs["study_id"].astype(int).isin(done)]
    return left.sort_values("study_id").reset_index(drop=True)


def chunked(df: pd.DataFrame, size: int) -> Iterator[pd.DataFrame]:
    for i in range(0, len(df), size):
        yield df.iloc[i : i + size]


def fetch_features(path: str, pn_root: str) -> dict:
    """Features for one record. `path` looks like 'files/p1000/p10000032/s40689238/40689238'."""
    d, name = posixpath.split(path)
    return record_features(name, pn_dir=f"{pn_root}/{d}")


def extract_with_retries(path: str, pn_root: str, extract: Extract, retries: int, wait: float, sleep=time.sleep) -> dict:
    """Call extract, retrying with a growing wait. Raises the last error; an empty result counts as a failure."""
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            feats = extract(path, pn_root)
            if not feats:
                raise ValueError("no leads returned")
            return feats
        except Exception as e:  # network errors and bad records both end up here
            last = e
            if attempt < retries:
                sleep(wait * (attempt + 1))
    raise last  # type: ignore[misc]


def process_chunk(chunk: pd.DataFrame, pn_root: str, extract: Extract = fetch_features, workers: int = 4,
                  retries: int = 2, wait: float = 5.0, sleep=time.sleep) -> tuple[pd.DataFrame, list[tuple[int, str]]]:
    """Feature rows (study_id, lead, ...) and failures [(study_id, error)] for one chunk of records."""
    def one(row):
        try:
            return row.study_id, extract_with_retries(row.path, pn_root, extract, retries, wait, sleep), None
        except Exception as e:
            return row.study_id, None, f"{type(e).__name__}: {e}"[:200]

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = list(pool.map(one, chunk.itertuples()))
    rows, failures = [], []
    for sid, feats, err in results:
        if err:
            failures.append((int(sid), err))
            continue
        rows += [{"study_id": int(sid), "lead": lead, **f} for lead, f in feats.items()]
    return pd.DataFrame(rows), failures


def log_failures(failures: list[tuple[int, str]], path=FAILURES) -> None:
    if not failures:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["study_id", "error"])
        w.writerows(failures)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env", choices=["demo", "prod"], default=None)
    ap.add_argument("--limit", type=int, default=None, help="process at most this many records this run")
    ap.add_argument("--chunk", type=int, default=100, help="records per database write")
    ap.add_argument("--workers", type=int, default=4, help="parallel downloads (be polite to PhysioNet)")
    ap.add_argument("--retries", type=int, default=2)
    ap.add_argument("--all-ecgs", action="store_true", help="ignore the cohort (testing the signal code only)")
    ap.add_argument("--dry-run", action="store_true", help="report counts and an estimate, fetch nothing")
    a = ap.parse_args()

    env = resolve_env(a.env)
    sql = ("SELECT study_id, path FROM {ecg_records}" if a.all_ecgs
           else "SELECT c.study_id, e.path FROM {cohort} c JOIN {ecg_records} e USING (study_id)")
    with get_conn(env) as conn:
        recs = fetch_df(conn, render(sql, env))
        done = fetch_df(conn, render("SELECT DISTINCT study_id FROM {tremor_features}", env))["study_id"]
        todo = pending(recs, done)
        if a.limit:
            todo = todo.head(a.limit)
        print(f"{len(recs)} records, {len(recs) - len(pending(recs, done))} already done, {len(todo)} to process now")
        if a.dry_run or todo.empty:
            if a.dry_run:
                print(f"rough download size for this run: {len(todo) * APPROX_KB_PER_RECORD / 1024:.0f} MB (a guess)")
            return 0
        pn_root, start, written, failed = PN_DIRS[env], time.time(), 0, 0
        for i, chunk in enumerate(chunked(todo, a.chunk), 1):
            df, failures = process_chunk(chunk, pn_root, workers=a.workers, retries=a.retries)
            written += insert_df(conn, tbl("tremor_features", env), df) if not df.empty else 0
            conn.commit()   # get_conn only commits on exit; commit per chunk so a stopped run keeps its progress
            log_failures(failures)
            failed += len(failures)
            n = min(i * a.chunk, len(todo))
            rate = n / max(time.time() - start, 1e-6)
            print(f"{n}/{len(todo)} records, {written} feature rows, {failed} failed, "
                  f"{rate:.1f} records/s, about {(len(todo) - n) / rate / 60:.0f} min left", flush=True)
    return 1 if failed and not written else 0


if __name__ == "__main__":
    raise SystemExit(main())
