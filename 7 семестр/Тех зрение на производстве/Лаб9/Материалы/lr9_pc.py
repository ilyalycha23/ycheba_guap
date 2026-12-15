"""Read product codes and printed labels on a PC; save results and metrics."""
import argparse
import csv
import json
import platform
import re
import time
import unicodedata
from importlib.metadata import version
from pathlib import Path

import cv2
import numpy as np
import pytesseract
import zxingcpp


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def edit_distance(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            curr.append(min(curr[-1] + 1, prev[j] + 1,
                            prev[j-1] + (ca != cb)))
        prev = curr
    return prev[-1]


def load_image(path):
    image = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Cannot read image: " + str(path))
    return image


def save_image(path, image):
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise RuntimeError("Cannot encode " + str(path))
    encoded.tofile(path)


def crop(image, row, prefix):
    x, y, w, h = [int(row[prefix + k]) for k in ("x", "y", "w", "h")]
    ih, iw = image.shape[:2]
    if min(x, y) < 0 or min(w, h) <= 0 or x+w > iw or y+h > ih:
        raise ValueError("ROI is outside image: " + row["id"])
    return image[y:y+h, x:x+w], (x, y, w, h)


def degrade(image, a):
    result = image.copy()
    if a.resolution != 1:
        h, w = result.shape[:2]
        small = cv2.resize(result, (max(1, round(w*a.resolution)),
                                   max(1, round(h*a.resolution))),
                           interpolation=cv2.INTER_AREA)
        result = cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
    if a.brightness != 1:
        result = np.clip(result.astype(np.float32)*a.brightness,
                         0, 255).astype(np.uint8)
    if a.blur:
        result = cv2.GaussianBlur(result, (a.blur, a.blur), 0)
    if a.jpeg:
        ok, buf = cv2.imencode(".jpg", result,
                               [cv2.IMWRITE_JPEG_QUALITY, a.jpeg])
        if not ok:
            raise RuntimeError("JPEG encoding failed")
        result = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    return result


def prepare_ocr(roi, mode):
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=2, fy=2,
                      interpolation=cv2.INTER_CUBIC)
    if mode == "otsu":
        return cv2.threshold(gray, 0, 255,
                             cv2.THRESH_BINARY+cv2.THRESH_OTSU)[1]
    if mode == "adaptive":
        return cv2.adaptiveThreshold(gray, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11)
    return gray


def recognize(image, row, a):
    t0 = time.perf_counter()
    image = degrade(image, a)
    code_input, offset = (image, (0, 0, image.shape[1], image.shape[0]))
    if a.code_area == "roi":
        code_input, offset = crop(image, row, "code_")
    barcodes = zxingcpp.read_barcodes(code_input)
    codes = sorted({b.text for b in barcodes})
    t1 = time.perf_counter()
    roi, rect = crop(image, row, "ocr_")
    prepared = prepare_ocr(roi, a.mode)
    raw_text = pytesseract.image_to_string(
        prepared, lang=a.lang, config=f"--psm {a.psm} --oem 1")
    t2 = time.perf_counter()
    annotated = image.copy()
    for b in barcodes:
        points = [b.position.top_left, b.position.top_right,
                  b.position.bottom_right, b.position.bottom_left]
        polygon = np.array([(p.x+offset[0], p.y+offset[1])
                            for p in points], dtype=np.int32)
        cv2.polylines(annotated, [polygon], True, (0, 170, 0), 2)
    x, y, w, h = rect
    cv2.rectangle(annotated, (x, y), (x+w, y+h), (0, 0, 220), 2)
    return {"codes": codes, "formats": sorted({str(b.format) for b in barcodes}),
            "ocr_raw": raw_text, "ocr": normalize(raw_text),
            "ocr_format_valid": bool(re.fullmatch(
                r"PART-[0-9]{4} LOT-[0-9]{2}", normalize(raw_text))),
            "code_ms": (t1-t0)*1000, "ocr_ms": (t2-t1)*1000,
            "recognition_ms": (t2-t0)*1000}, annotated, prepared


def score(pred, row):
    expected = row["code_expected"]
    actual = pred["codes"]
    code_status = ("correct" if actual == [expected] else
                   "no_read" if not actual else "wrong") if expected else (
                   "false_read" if actual else "true_negative")
    ref = normalize(row["text_expected"])
    text = pred["ocr"]
    return {"code_expected": expected, "text_expected": ref,
            "code_status": code_status, "ocr_exact": text == ref,
            "ocr_positive": bool(ref),
            "ocr_false_read": bool(text) and not ref,
            "edit_errors": edit_distance(ref, text) if ref else 0,
            "ref_chars": len(ref)}


def summary(results):
    pos = [r for r in results if r["code_expected"]]
    neg = [r for r in results if not r["code_expected"]]
    text_pos = [r for r in results if r["ocr_positive"]]
    text_neg = [r for r in results if not r["ocr_positive"]]
    chars = sum(r["ref_chars"] for r in text_pos)
    times = [r["pipeline_ms"] for r in results]
    ratio = lambda n, d: n/d if d else None
    return {"samples": len(results), "code_positive_n": len(pos),
        "code_correct_rate": ratio(sum(r["code_status"] == "correct" for r in pos), len(pos)),
        "code_no_read_n": sum(r["code_status"] == "no_read" for r in pos),
        "code_wrong_n": sum(r["code_status"] == "wrong" for r in pos),
        "code_negative_n": len(neg),
        "code_false_read_n": sum(r["code_status"] == "false_read" for r in neg),
        "ocr_positive_n": len(text_pos),
        "ocr_exact_rate": ratio(sum(r["ocr_exact"] for r in text_pos), len(text_pos)),
        "ocr_cer": ratio(sum(r["edit_errors"] for r in text_pos), chars),
        "ocr_negative_n": len(text_neg),
        "ocr_false_read_n": sum(r["ocr_false_read"] for r in text_neg),
        "pipeline_median_ms": float(np.median(times)) if times else None,
        "pipeline_p95_ms": float(np.percentile(times, 95)) if times else None}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--manifest", required=True)
    p.add_argument("--split", choices=["val", "test"], default="test")
    p.add_argument("--video")
    p.add_argument("--step", type=int, default=5)
    p.add_argument("--mode", choices=["raw", "otsu", "adaptive"], default="raw")
    p.add_argument("--psm", type=int, choices=[6, 7, 11], default=7)
    p.add_argument("--lang", default="eng")
    p.add_argument("--tesseract")
    p.add_argument("--brightness", type=float, default=1)
    p.add_argument("--blur", type=int, choices=[0, 3, 7], default=0)
    p.add_argument("--resolution", type=float, default=1)
    p.add_argument("--jpeg", type=int, default=0)
    p.add_argument("--code-area", choices=["full", "roi"], default="full")
    p.add_argument("--out", required=True)
    a = p.parse_args(argv)
    if a.step < 1 or not 0 < a.resolution <= 1 or a.brightness <= 0:
        p.error("Invalid step, resolution or brightness")
    if a.jpeg and not 1 <= a.jpeg <= 100:
        p.error("JPEG quality must be 1..100, or 0 to disable")
    if a.tesseract:
        pytesseract.pytesseract.tesseract_cmd = a.tesseract
    available = set(pytesseract.get_languages(config=""))
    if not set(a.lang.split("+")).issubset(available):
        p.error("Missing OCR language data: " + a.lang)
    manifest = Path(a.manifest)
    with manifest.open(encoding="utf-8-sig", newline="") as f:
        records = list(csv.DictReader(f))
    if not a.video:
        records = [r for r in records if r["split"] == a.split]
    if not records:
        p.error("No records selected")
    if len({r["id"] for r in records}) != len(records):
        p.error("Duplicate sample ids")
    out = Path(a.out)
    if out.exists():
        p.error("Output directory already exists; choose a new name")
    out.mkdir(parents=True)
    (out / "annotated").mkdir()
    results = []

    def process(frame, row, start):
        pred, annotated, prepared = recognize(frame, row, a)
        end = time.perf_counter()
        result = {"id": row["id"], "frame": row.get("frame", ""),
                  "group": row.get("group", ""), **pred,
                  "pipeline_ms": (end-start)*1000, **score(pred, row)}
        results.append(result)
        safe_name = f"sample_{len(results):04d}"
        save_image(out/"annotated"/(safe_name+".png"), annotated)
        if len(results) <= 3:
            save_image(out/(safe_name+"_ocr.png"), prepared)

    if not a.video:
        first = load_image(manifest.parent / records[0]["file"])
        recognize(first, records[0], a)  # Warm-up, not scored or timed.
        for row in records:
            start = time.perf_counter()
            image = load_image(manifest.parent / row["file"])
            process(image, row, start)
    else:
        by_frame = {int(r["frame"]): r for r in records}
        if len(by_frame) != len(records):
            p.error("Duplicate frame numbers")
        cap = cv2.VideoCapture(a.video)
        if not cap.isOpened():
            p.error("Cannot open video")
        index = 0
        try:
            while True:
                start = time.perf_counter()
                ok, frame = cap.read()
                if not ok:
                    break
                if index % a.step == 0:
                    if index not in by_frame:
                        raise ValueError(f"No ground truth for frame {index}")
                    process(frame, by_frame[index], start)
                index += 1
        finally:
            cap.release()
        expected = {i for i in by_frame if i % a.step == 0}
        observed = {int(r["frame"]) for r in results}
        if expected != observed:
            raise ValueError("Video ended before all labelled sample frames were read")
    if not results:
        raise ValueError("No samples processed")
    report = {"parameters": vars(a), "python": platform.python_version(),
              "opencv": cv2.__version__, "zxing_cpp": version("zxing-cpp"),
              "tesseract": str(pytesseract.get_tesseract_version()),
              **summary(results),
              "by_group": {g: summary([r for r in results if r["group"] == g])
                           for g in sorted({r["group"] for r in results})}}
    with (out/"results.csv").open("w", encoding="utf-8-sig", newline="") as f:
        fields = list(results[0])
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for r in results:
            writer.writerow({k: json.dumps(v, ensure_ascii=False)
                             if isinstance(v, list) else v for k, v in r.items()})
    (out/"summary.json").write_text(json.dumps(report, ensure_ascii=False,
                                              indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
