# -*- coding: utf-8 -*-
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"

EXPS = [
    ("tune_a1_t0", 1, 0),
    ("tune_a12_t1", 12, 1),
    ("tune_a25_t1", 25, 1),
    ("tune_a25_t2", 25, 2),
    ("tune_a60_t2", 60, 2),
]


def load_metrics(folder):
    return json.loads((RESULTS / folder / "metrics.json").read_text(encoding="utf-8"))


def main():
    tune = []
    best = None
    for folder, area, tol in EXPS:
        m = load_metrics(folder)
        row = {
            "folder": folder,
            "min_area": area,
            "tolerance": tol,
            "tp": m["tp"],
            "fp": m["fp"],
            "fn": m["fn"],
            "precision": m["precision"],
            "recall": m["recall"],
            "f1": m["f1"],
        }
        tune.append(row)
        if best is None or row["f1"] > best["f1"] or (
            row["f1"] == best["f1"] and row["recall"] > best["recall"]
        ):
            best = row
    payload = {
        "tune_experiments": tune,
        "selected": {"min_area": best["min_area"], "tolerance": best["tolerance"], "folder": best["folder"]},
        "test_baseline": load_metrics("test_a1_t0"),
        "test_selected": load_metrics("test_a60_t2"),
        "shift_demo": {"shifted_boxes": 24, "corrected_boxes": 0, "min_area": 25},
        "examples": {
            "masks_pair": "00041000",
            "tp_image": "12100001",
            "fp_image": "12100003",
            "fn_image": "12100000",
        },
        "classes_00041000": {"break_class_1": "539 259 592 316", "bridge_class_2": "454 300 493 396"},
    }
    (RESULTS / "analysis.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("selected", payload["selected"])


if __name__ == "__main__":
    main()