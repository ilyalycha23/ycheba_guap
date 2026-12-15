# -*- coding: utf-8 -*-
"""Пакетный запуск опытов ЛР9 (как run_lr9.py, без перезаписи папок)."""
from __future__ import annotations

import json
import platform
import shutil
import sys
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def tesseract_exe() -> str:
    p = Path(TESSERACT_PATH)
    if p.is_file():
        return str(p)
    found = shutil.which("tesseract")
    if not found:
        raise FileNotFoundError("Tesseract не найден")
    return found


def env_info(executable: str) -> dict:
    import cv2
    import numpy as np
    import pytesseract

    pytesseract.pytesseract.tesseract_cmd = executable
    return {
        "python": platform.python_version(),
        "python_executable": sys.executable,
        "os": platform.platform(),
        "opencv": cv2.__version__,
        "numpy": np.__version__,
        "zxing_cpp": version("zxing-cpp"),
        "pytesseract": version("pytesseract"),
        "tesseract": str(pytesseract.get_tesseract_version()),
        "tesseract_executable": executable,
        "languages": pytesseract.get_languages(config=""),
    }


def run_one(
    run_name: str,
    *,
    split: str = "val",
    mode: str = "raw",
    video: str = "",
    code_area: str = "full",
    psm: int = 7,
) -> dict:
    from lr9_pc import main as process

    out = ROOT / "results" / run_name
    if out.exists():
        raise FileExistsError(out)
    manifest = "video_truth.csv" if video else "ground_truth.csv"
    arguments = [
        "--manifest",
        str(ROOT / "data" / manifest),
        "--split",
        split,
        "--mode",
        mode,
        "--psm",
        str(psm),
        "--lang",
        "eng",
        "--tesseract",
        tesseract_exe(),
        "--step",
        "5",
        "--brightness",
        "1.0",
        "--blur",
        "0",
        "--resolution",
        "1.0",
        "--jpeg",
        "0",
        "--code-area",
        code_area,
        "--out",
        str(out),
    ]
    if video:
        arguments += ["--video", str(ROOT / video)]
    process(arguments)
    return json.loads((out / "summary.json").read_text(encoding="utf-8"))


def pick_mode(summaries: dict[str, dict]) -> tuple[str, str]:
    """Выбор MODE по val: code_correct_rate, ocr_exact_rate, ocr_cer, ложные OCR."""
    order = ["raw", "otsu", "adaptive"]

    def key(m: str):
        s = summaries[m]
        return (
            -(s.get("code_correct_rate") or 0),
            -(s.get("ocr_exact_rate") or 0),
            s.get("ocr_cer") if s.get("ocr_cer") is not None else 999,
            s.get("ocr_false_read_n") or 0,
            s.get("code_false_read_n") or 0,
        )

    best = min(order, key=key)
    notes = (
        f"На val выбран MODE={best!r}: приоритет — доля верных кодов, затем точное "
        f"OCR, минимальный CER и число ложных непустых ответов на отрицательных примерах."
    )
    return best, notes


def main():
    exe = tesseract_exe()
    info = env_info(exe)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "environment.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    val_modes = {}
    for mode, name in [("raw", "val_raw"), ("otsu", "val_otsu"), ("adaptive", "val_adaptive")]:
        print("RUN", name)
        val_modes[mode] = run_one(name, split="val", mode=mode)

    chosen, rationale = pick_mode(val_modes)
    selection = {"mode": chosen, "rationale": rationale, "val": val_modes}
    (ROOT / "results" / "selected_mode.json").write_text(
        json.dumps(selection, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("RUN test_selected mode=", chosen)
    test = run_one("test_selected", split="test", mode=chosen)
    (ROOT / "results" / "test_selected_summary.json").write_text(
        json.dumps(test, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("RUN video_selected")
    video = run_one(
        "video_selected",
        mode=chosen,
        video="data/demo.avi",
    )

    print("RUN variant9 CODE_AREA")
    v9_full = run_one("var9_val_code_full", split="val", mode=chosen, code_area="full")
    v9_roi = run_one("var9_val_code_roi", split="val", mode=chosen, code_area="roi")
    variant9 = {
        "variant": 9,
        "context": "Инструмент на складе",
        "factor": "CODE_AREA",
        "mode_fixed": chosen,
        "full": v9_full,
        "roi": v9_roi,
    }
    (ROOT / "results" / "variant9_code_area.json").write_text(
        json.dumps(variant9, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    timings = []
    for i in range(1, 4):
        name = f"time_{i}"
        print("RUN", name)
        timings.append(run_one(name, split="test", mode=chosen))
    (ROOT / "results" / "timing_runs.json").write_text(
        json.dumps(timings, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("DONE mode=", chosen)
    print(json.dumps({"test": test, "video": video}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()