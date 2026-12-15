# -*- coding: utf-8 -*-
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
DATA = ROOT / "data"


def load_metrics(name):
    return list(csv.DictReader((RESULTS / name / "metrics.csv").open(encoding="utf-8-sig")))[0]


def load_images(name):
    return list(csv.DictReader((RESULTS / name / "images.csv").open(encoding="utf-8-sig")))


def load_defects(name):
    return list(csv.DictReader((RESULTS / name / "defects.csv").open(encoding="utf-8-sig")))


def main():
    val_runs = []
    for folder, norm in [("val_12", True), ("val_24", True), ("val_36", True), ("val_raw", False)]:
        m = load_metrics(folder)
        val_runs.append(
            {
                "folder": folder,
                "T": int(m["threshold"]),
                "normalize": norm,
                "tp": int(m["tp"]),
                "fp": int(m["fp"]),
                "fn": int(m["fn"]),
                "precision": float(m["precision"]),
                "recall": float(m["recall"]),
                "f1": float(m["f1"]),
                "false_alarm_frames": int(m["false_alarm_frames"]),
            }
        )
    thr = json.loads((RESULTS / "selected_threshold.json").read_text(encoding="utf-8"))["threshold"]
    test_m = load_metrics("test")
    payload = {
        "selected_threshold": thr,
        "val_comparison": val_runs,
        "examples": {
            "offset_image": "val_018.png",
            "glare_image": "val_013.png",
            "dual_defect_test": "test_008.png",
            "classification_error": "test_010.png",
        },
        "test_metrics": {k: test_m[k] for k in test_m},
        "dual_defects": [d for d in load_defects("test") if d["image"] == "test_008.png"],
        "error_defect": [d for d in load_defects("test") if d["image"] == "test_010.png"],
    }
    (RESULTS / "analysis.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved analysis.json, T=", thr)


if __name__ == "__main__":
    main()