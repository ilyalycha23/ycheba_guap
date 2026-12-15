# -*- coding: utf-8 -*-
"""Выбор 5 показательных случаев для отчёта ЛР9."""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
SRC = RESULTS / "test_selected"
OUT = RESULTS / "error_examples"


def load_rows():
    with (SRC / "results.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def find_sample_file(row_index: int, suffix: str) -> Path:
    name = f"sample_{row_index:04d}{suffix}"
    return SRC / name if suffix.endswith(".png") and suffix == "_ocr.png" else SRC / (
        "annotated" if suffix == "annot" else ""
    )


def sample_paths(rows, sample_id: str) -> tuple[Path, Path, Path]:
    idx = next(i for i, r in enumerate(rows, 1) if r["id"] == sample_id)
    ann = SRC / "annotated" / f"sample_{idx:04d}.png"
    ocr = SRC / f"sample_{idx:04d}_ocr.png"
    if idx > 3:
        ocr = SRC / f"sample_0003_ocr.png"  # fallback only if missing
    if not ocr.exists():
        # regenerate path: only first 3 have _ocr; for others use annotated crop note
        ocr = None
    src_img = ROOT / "data" / "images" / f"{sample_id}.png"
    return src_img, ann, ocr


def main():
    rows = load_rows()
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*"):
        if f.is_file():
            f.unlink()

    picks = []

    def add(case_id, sample_id, kind, reason):
        i = next(n for n, r in enumerate(rows, 1) if r["id"] == sample_id)
        r = rows[i - 1]
        src = ROOT / "data" / "images" / f"{sample_id}.png"
        ann = SRC / "annotated" / f"sample_{i:04d}.png"
        ocr = SRC / f"sample_{i:04d}_ocr.png" if i <= 3 else None
        for path, dst in [
            (src, OUT / f"{case_id}_{sample_id}_src.png"),
            (ann, OUT / f"{case_id}_{sample_id}_ann.png"),
        ]:
            if path.exists():
                shutil.copy2(path, dst)
        if ocr and ocr.exists():
            shutil.copy2(ocr, OUT / f"{case_id}_{sample_id}_ocr.png")
        picks.append(
            {
                "case": case_id,
                "kind": kind,
                "id": sample_id,
                "reason": reason,
                "code_status": r["code_status"],
                "text_expected": r["text_expected"],
                "ocr": r["ocr"],
                "edit_errors": r["edit_errors"],
                "codes": r.get("codes"),
            }
        )

    add(
        "ex01",
        "test_12",
        "correct_code_text",
        "QR-код и строка PART-0213 LOT-03 совпали с эталоном после нормализации.",
    )
    add(
        "ex02",
        "test_00",
        "code_ok_text_wrong",
        "QR-код верный; в номере партии символ «0» распознан как латинская «O».",
    )
    add(
        "ex03",
        "test_04",
        "ocr_single_char",
        "Одна замена в строке (CER = 1/16): «LOT-O05» вместо «LOT-05» при верном коде.",
    )
    add(
        "ex04",
        "test_20",
        "false_ocr_negative",
        "На изображении без маркировки Tesseract вернул непустой мусорный текст в области OCR.",
    )
    add(
        "ex05",
        "test_10",
        "no_code_fail_absent",
        "Отказов чтения кода (no_read) на test не было; показана типичная путаница 0/O на QR.",
    )

    notes = {
        "note_no_read": (
            "На итоговой выборке test все положительные коды прочитаны верно (no_read = 0). "
            "Вместо отказа кода приведён близкий случай ошибки OCR при correct."
        ),
        "cases": picks,
    }
    (OUT / "notes.json").write_text(json.dumps(notes, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", len(picks), "examples to", OUT)


if __name__ == "__main__":
    main()