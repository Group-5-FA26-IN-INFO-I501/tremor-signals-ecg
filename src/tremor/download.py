"""Download open demo datasets from PhysioNet and verify checksums.

Run on your own machine (needs internet access to physionet.org):
    python -m tremor.download
"""
from __future__ import annotations

import hashlib
import os
import sys
import urllib.request
from pathlib import Path

from tremor.db import ROOT

DATA_DIR = Path(os.getenv("DATA_DIR", ROOT / "data"))

CLINICAL = "https://physionet.org/files/mimic-iv-demo/2.2/"
ECG = "https://physionet.org/files/mimic-iv-ecg-demo/0.1/"

CLINICAL_FILES = [
    "hosp/patients.csv.gz",
    "hosp/admissions.csv.gz",
    "hosp/diagnoses_icd.csv.gz",
    "hosp/d_icd_diagnoses.csv.gz",
]
ECG_FILES = ["record_list.csv"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    print(f"downloading {url}")
    urllib.request.urlretrieve(url, dest)
    return dest


def verify(base_dir: Path, sums_file: Path) -> list[str]:
    """Check files against a PhysioNet SHA256SUMS.txt. Returns list of problems."""
    problems = []
    for line in sums_file.read_text().splitlines():
        if not line.strip():
            continue
        digest, rel = line.split(maxsplit=1)
        p = base_dir / rel.strip().lstrip("*")
        if p.exists() and sha256(p) != digest:
            problems.append(f"checksum mismatch: {rel}")
    return problems


def main() -> int:
    clin_dir = DATA_DIR / "mimic-iv-demo"
    ecg_dir = DATA_DIR / "mimic-iv-ecg-demo"
    for f in CLINICAL_FILES:
        fetch(CLINICAL + f, clin_dir / f)
    fetch(CLINICAL + "SHA256SUMS.txt", clin_dir / "SHA256SUMS.txt")
    problems = verify(clin_dir, clin_dir / "SHA256SUMS.txt")
    for f in ECG_FILES:
        fetch(ECG + f, ecg_dir / f)
    if problems:
        print("\n".join(problems))
        return 1
    print("clinical demo verified. Waveforms are fetched on demand by run_demo.py (wfdb).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
