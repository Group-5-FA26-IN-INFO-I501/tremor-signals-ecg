"""Find and repair damaged rows in machine_measurements.csv by comparing with PhysioNet's copy.

    python -m tremor.repair_download                  # report only: bad lines, and where the file differs from the server
    python -m tremor.repair_download patch            # overwrite only the differing bytes, then rescan
    python -m tremor.repair_download patch 1000000    # a bigger comparison window around each bad line

A download that was interrupted or written twice can keep the right size but wrong bytes. This finds rows with the wrong
number of fields, fetches only the bytes around them from the server (HTTP range requests) and compares. It prints line
numbers, byte offsets and counts only, never file content.
"""
from __future__ import annotations

import csv
import os
import sys
import urllib.request

from tremor.load_full import ECG_DIR

URL = "https://physionet.org/files/mimic-iv-ecg/1.0/machine_measurements.csv"
PATH = str(ECG_DIR / "machine_measurements.csv")
FIELDS = 33


def scan(path: str = PATH, fields: int = FIELDS) -> list[tuple[int, int, int, int]]:
    """[(line_number, byte_offset, byte_length, field_count)] for lines with the wrong number of fields."""
    bad, off = [], 0
    with open(path, "rb") as f:
        for n, line in enumerate(f, 1):
            row = next(csv.reader([line.decode("utf-8", "replace")]), [])
            if len(row) != fields:
                bad.append((n, off, len(line), len(row)))
            off += len(line)
    return bad


def server_bytes(a: int, b: int, url: str = URL) -> bytes:
    req = urllib.request.Request(url, headers={"Range": f"bytes={a}-{b}", "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=180) as r:
        if r.status != 206:
            raise SystemExit(f"server did not honour the range request (status {r.status})")
        return r.read()


def diff_span(local: bytes, remote: bytes):
    """(first, last, count) of differing byte positions, or None when identical."""
    idx = [i for i, (x, y) in enumerate(zip(local, remote)) if x != y]
    return (idx[0], idx[-1], len(idx)) if idx else None


def windows(bad, pad: int, size: int) -> list[tuple[int, int]]:
    """Byte windows of +-pad around each bad line, merged when they overlap."""
    out: list[tuple[int, int]] = []
    for _, off, length, _ in bad:
        a, b = max(0, off - pad), min(size - 1, off + length + pad)
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def main(argv: list[str], path: str = PATH, fetch=server_bytes) -> int:
    patch = "patch" in argv
    nums = [a for a in argv if a.isdigit()]
    pad = int(nums[0]) if nums else 200_000
    bad = scan(path)
    print(f"{len(bad)} bad lines (wrong field count). first: {[(n, o, c) for n, o, _, c in bad[:10]]}")
    if not bad:
        return 0
    size = os.path.getsize(path)
    spans = []
    for a, b in windows(bad, pad, size)[:20]:
        with open(path, "rb") as f:
            f.seek(a)
            local = f.read(b - a + 1)
        remote = fetch(a, b)
        d = diff_span(local, remote)
        if d is None:
            print(f"bytes {a}-{b}: identical to the server (the file itself has this layout)")
            continue
        first, last, count = d
        edge = first == 0 or last == len(local) - 1
        print(f"bytes {a}-{b}: {count} bytes differ, from offset {a + first} to {a + last}"
              + ("  (reaches the window edge, rerun with a bigger window)" if edge else ""))
        spans.append((a + first, remote[first:last + 1]))
    if patch and spans:
        with open(path, "r+b") as f:
            for start, data in spans:
                f.seek(start)
                f.write(data)
        print("patched; rescanning")
        left = scan(path)
        print(f"{len(left)} bad lines remain")
        return 1 if left else 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
