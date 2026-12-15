# -*- coding: utf-8 -*-
"""Пакетный запуск измерений ЛР10."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable


def cross_scales():
    import cv2
    import numpy as np

    def one(path: Path, mm=80.0):
        img = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), 1)
        mask = cv2.inRange(cv2.cvtColor(img, cv2.COLOR_BGR2HSV), (90, 80, 80), (130, 255, 255))
        n, _, stats, centroids = cv2.connectedComponentsWithStats(mask)
        pts = [centroids[i] for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > 20]
        pts.sort(key=lambda p: p[0])
        d = float(np.hypot(pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1]))
        return {"path": str(path.relative_to(ROOT)), "distance_px": d, "scale_mm_px": mm / d}

    paths = [
        ROOT / "data/plate_top_scale.png",
        ROOT / "data/bench/box_a_top_scale.png",
        ROOT / "data/bench/box_a_side_scale.png",
        ROOT / "data/bench/box_b_top_scale.png",
        ROOT / "data/bench/box_b_side_scale.png",
        ROOT / "data/bench/cylinder_a_top_scale.png",
        ROOT / "data/bench/cylinder_a_side_scale.png",
        ROOT / "data/bench/cylinder_b_top_scale.png",
        ROOT / "data/bench/cylinder_b_side_scale.png",
    ]
    return [one(p) for p in paths]


def run(cmd: list[str]):
    print("RUN", " ".join(cmd))
    subprocess.run(cmd, cwd=ROOT, check=True)


def main():
    scales = cross_scales()
    scale_map = {item["path"]: item["scale_mm_px"] for item in scales}
    out_dir = ROOT / "results"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "scales.json").write_text(json.dumps(scales, ensure_ascii=False, indent=2), encoding="utf-8")

    run([PY, "silhouettes.py", "balls", "--out", "results/balls"])
    run([PY, "silhouettes.py", "cylinders", "--out", "results/cylinders"])
    run([PY, "silhouettes.py", "cylinders", "--threshold", "135", "--out", "results/cylinders_135"])
    run([PY, "plate.py", "--scale", str(scale_map["data/plate_top_scale.png"]), "--out", "results/plate"])

    bench = [
        ("box", "box_a", "data/bench/box_a_top.png", "data/bench/box_a_side.png",
         "data/bench/box_a_top_scale.png", "data/bench/box_a_side_scale.png"),
        ("box", "box_b", "data/bench/box_b_top.png", "data/bench/box_b_side.png",
         "data/bench/box_b_top_scale.png", "data/bench/box_b_side_scale.png"),
        ("cylinder", "cylinder_a", "data/bench/cylinder_a_top.png", "data/bench/cylinder_a_side.png",
         "data/bench/cylinder_a_top_scale.png", "data/bench/cylinder_a_side_scale.png"),
        ("cylinder", "cylinder_b", "data/bench/cylinder_b_top.png", "data/bench/cylinder_b_side.png",
         "data/bench/cylinder_b_top_scale.png", "data/bench/cylinder_b_side_scale.png"),
    ]
    for kind, name, top, side, ts, ss in bench:
        run(
            [
                PY,
                "measure_belt.py",
                "--kind",
                kind,
                "--top",
                top,
                "--side",
                side,
                "--top-scale",
                str(scale_map[ts]),
                "--side-scale",
                str(scale_map[ss]),
                "--out",
                f"results/{name}",
            ]
        )

    run([PY, "compare_results.py"])
    print("done")


if __name__ == "__main__":
    main()