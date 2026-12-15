# -*- coding: utf-8 -*-
"""Пакетный запуск опытов ЛР11."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable
RESULTS = ROOT / "results"


def run(cmd: list[str]):
    print("RUN", " ".join(cmd))
    subprocess.run(cmd, cwd=ROOT, check=True)


def pick_threshold() -> int:
    best = None
    for name in ("val_12", "val_24", "val_36"):
        row = list(csv.DictReader((RESULTS / name / "metrics.csv").open(encoding="utf-8-sig")))[0]
        cand = {
            "name": name,
            "threshold": int(row["threshold"]),
            "f1": float(row["f1"]),
            "fp": int(row["fp"]),
        }
        if best is None:
            best = cand
            continue
        if cand["f1"] > best["f1"]:
            best = cand
        elif cand["f1"] == best["f1"] and cand["fp"] < best["fp"]:
            best = cand
        elif (
            cand["f1"] == best["f1"]
            and cand["fp"] == best["fp"]
            and cand["threshold"] < best["threshold"]
        ):
            best = cand
    return best["threshold"]


def main():
    RESULTS.mkdir(exist_ok=True)
    runs = [
        ([PY, "inspect_defects.py", "--split", "val", "--threshold", "12", "--out", "results/val_12"],),
        ([PY, "inspect_defects.py", "--split", "val", "--threshold", "24", "--out", "results/val_24"],),
        ([PY, "inspect_defects.py", "--split", "val", "--threshold", "36", "--out", "results/val_36"],),
        (
            [
                PY,
                "inspect_defects.py",
                "--split",
                "val",
                "--threshold",
                "24",
                "--no-normalize",
                "--out",
                "results/val_raw",
            ],
        ),
    ]
    for (cmd,) in runs:
        if Path(cmd[-1]).exists():
            continue
        run(cmd)
    thr = pick_threshold()
    test_out = RESULTS / "test"
    if not test_out.exists():
        run(
            [
                PY,
                "inspect_defects.py",
                "--split",
                "test",
                "--threshold",
                str(thr),
                "--out",
                "results/test",
            ]
        )
    (RESULTS / "selected_threshold.json").write_text(
        json.dumps({"threshold": thr, "rule": "max F1, then min FP, then min T"}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    run([PY, "summarize_results.py"])


if __name__ == "__main__":
    main()