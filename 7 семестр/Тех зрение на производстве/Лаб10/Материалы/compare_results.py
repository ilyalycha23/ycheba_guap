# -*- coding: utf-8 -*-
"""Сравнение измерений с эталонами для отчёта ЛР10."""
from __future__ import annotations

import csv
import json
from math import dist, sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def read_csv(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def dev(meas, ref):
    if ref in ("", None) or meas in ("", None):
        return None
    m, r = float(meas), float(ref)
    return {"abs": abs(m - r), "rel_pct": 100 * abs(m - r) / r if r else None}


def main():
    plate = read_csv(RESULTS / "plate" / "measurements.csv")[0]
    plate_ref = read_csv(ROOT / "data/reference/plate_reference.csv")[0]
    bench_ref = {r["sample"]: r for r in read_csv(ROOT / "data/reference/bench_reference.csv")}

    u1, v1 = float(plate["hole1_u_px"]), float(plate["hole1_v_px"])
    u2, v2 = float(plate["hole2_u_px"]), float(plate["hole2_v_px"])
    scale_plate = 0.25
    c_manual = scale_plate * dist((u1, v1), (u2, v2))

    plate_cmp = {
        k: {"measured": float(plate[k]), "reference": float(plate_ref[k]), **(dev(plate[k], plate_ref[k]) or {})}
        for k in plate_ref
    }
    plate_cmp["center_distance_manual_mm"] = c_manual

    cyl120 = read_csv(RESULTS / "cylinders" / "measurements.csv")
    cyl135 = read_csv(RESULTS / "cylinders_135" / "measurements.csv")
    threshold_cmp = []
    for a, b in zip(cyl120, cyl135, strict=True):
        threshold_cmp.append(
            {
                "object_id": int(a["object_id"]),
                "area_120": float(a["area_mm2"]),
                "area_135": float(b["area_mm2"]),
                "volume_120": float(a["volume_mm3"]),
                "volume_135": float(b["volume_mm3"]),
                "angle_120": float(a["angle_deg"]),
            }
        )

    ball1 = read_csv(RESULTS / "balls" / "measurements.csv")[0]
    cyl1 = cyl120[0]
    center_checks = {
        "ball1": {
            "uc_manual": (float(ball1["u1_px"]) + float(ball1["u2_px"])) / 2,
            "vc_manual": (float(ball1["v1_px"]) + float(ball1["v2_px"])) / 2,
            "uc_csv": float(ball1["uc_px"]),
            "vc_csv": float(ball1["vc_px"]),
        },
        "cylinder1": {
            "uc_manual": (float(cyl1["u1_px"]) + float(cyl1["u2_px"])) / 2,
            "vc_manual": (float(cyl1["v1_px"]) + float(cyl1["v2_px"])) / 2,
            "uc_csv": float(cyl1["uc_px"]),
            "vc_csv": float(cyl1["vc_px"]),
        },
    }

    bench = {}
    for name in ("box_a", "box_b", "cylinder_a", "cylinder_b"):
        m = read_csv(RESULTS / name / "measurements.csv")[0]
        r = bench_ref[name]
        fields = [
            "length_mm",
            "width_mm",
            "diameter_mm",
            "height_mm",
            "volume_cm3",
            "x_mm",
            "y_mm",
            "z_mm",
            "xr_mm",
            "yr_mm",
            "zr_mm",
            "theta_robot_deg",
            "angle_deg",
        ]
        bench[name] = {
            "measured": {k: float(m[k]) for k in fields if k in m and m[k] != ""},
            "reference": {k: float(r[k]) for k in fields if k in r and r[k] != ""},
            "delta": {
                k: dev(m.get(k), r.get(k))
                for k in fields
                if k in r and r.get(k) not in ("", None) and m.get(k) not in ("", None)
            },
        }

    scales = json.loads((RESULTS / "scales.json").read_text(encoding="utf-8")) if (RESULTS / "scales.json").exists() else {}

    payload = {
        "plate": plate_cmp,
        "threshold_cylinders": threshold_cmp,
        "center_checks": center_checks,
        "bench": bench,
        "scales": scales,
        "manual_robot_box_a": {
            "uc": 300,
            "vc": 230,
            "top_scale": 0.26666666666666666,
            "origin_u": 330,
            "origin_v": 225,
            "X": 0.26666666666666666 * (300 - 330),
            "Y": 0.26666666666666666 * (225 - 230),
            "note": "Сверка с xr_mm, yr_mm в measurements.csv",
        },
    }
    out = RESULTS / "analysis.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", out)


if __name__ == "__main__":
    main()