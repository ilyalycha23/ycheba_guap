# -*- coding: utf-8 -*-
"""Полный цикл ЛР12."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable

RUNS = [
    ("tune", 1, 0, "tune_a1_t0"),
    ("tune", 12, 1, "tune_a12_t1"),
    ("tune", 25, 1, "tune_a25_t1"),
    ("tune", 25, 2, "tune_a25_t2"),
    ("tune", 60, 2, "tune_a60_t2"),
    ("test", 1, 0, "test_a1_t0"),
    ("test", 60, 2, "test_a60_t2"),
]


def main():
    for split, area, tol, out in RUNS:
        out_path = ROOT / "results" / out
        if out_path.exists():
            continue
        cmd = [PY, "inspect_pcb.py", "--split", split, "--min-area", str(area), "--tolerance", str(tol), "--out", f"results/{out}"]
        subprocess.run(cmd, cwd=ROOT, check=True)
    shift_out = ROOT / "results" / "shift"
    if not (shift_out / "shifted.png").exists():
        subprocess.run(
            [PY, "inspect_pcb.py", "--split", "test", "--min-area", "25", "--out", "results/shift", "--shift-demo"],
            cwd=ROOT,
            check=True,
        )
    subprocess.run([PY, "summarize_results.py"], cwd=ROOT, check=True)
    subprocess.run([PY, "build_report.py"], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()