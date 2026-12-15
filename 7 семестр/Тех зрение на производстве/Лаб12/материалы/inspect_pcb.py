import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np


DATA = Path(__file__).resolve().parent / "data"
IOU_THRESHOLD = 0.33
BOX_MARGIN = 8
PREDICTION_COLOR = (0, 140, 255)
ANNOTATION_COLOR = (255, 220, 0)


def read_gray(path):
    image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError(f"Не удалось прочитать изображение {path}")
    return image


def save_png(path, image):
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise ValueError(f"Не удалось сохранить изображение {path}")
    encoded.tofile(path)


def binary(gray):
    return cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY_INV)[1]


def additional_masks(reference, inspected):
    """Верните словарь с двумя направленными масками (задание 3)."""
    # Избыток меди на проверяемом кадре и недостаток относительно эталона.
    extra = cv2.subtract(inspected, reference)
    missing = cv2.subtract(reference, inspected)
    return {"extra_copper": extra, "missing_copper": missing}


def difference(reference, inspected, tolerance):
    if tolerance == 0:
        return cv2.absdiff(inspected, reference)
    size = 2 * tolerance + 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    extra = cv2.subtract(inspected, cv2.dilate(reference, kernel))
    missing = cv2.subtract(reference, cv2.dilate(inspected, kernel))
    return cv2.bitwise_or(extra, missing)


def locate(diff, min_area):
    count, labels, stats, _ = cv2.connectedComponentsWithStats(diff, connectivity=8)
    kept = stats[:, cv2.CC_STAT_AREA] >= min_area
    kept[0] = False
    filtered = kept[labels].astype(np.uint8) * 255
    boxes = []
    height, width = diff.shape
    for component in range(1, count):
        if kept[component]:
            x, y, box_width, box_height, area = map(int, stats[component])
            boxes.append((
                max(0, x - BOX_MARGIN), max(0, y - BOX_MARGIN),
                min(width, x + box_width + BOX_MARGIN), min(height, y + box_height + BOX_MARGIN), area,
            ))
    return filtered, boxes


def read_labels(path):
    return [tuple(map(int, line.split())) for line in path.read_text().splitlines() if line.strip()]


def iou(left, right):
    ax1, ay1, ax2, ay2, _ = left
    bx1, by1, bx2, by2, _ = right
    intersection = max(0, min(ax2, bx2) - max(ax1, bx1)) * max(0, min(ay2, by2) - max(ay1, by1))
    union = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - intersection
    return intersection / union


def compare_boxes(boxes, labels):
    candidates = []
    for prediction_id, prediction in enumerate(boxes):
        for label_id, label in enumerate(labels):
            overlap = iou(prediction, label)
            if overlap > IOU_THRESHOLD:
                candidates.append((overlap, prediction_id, label_id))
    matched_boxes, matched_labels = set(), set()
    for _, prediction_id, label_id in sorted(candidates, reverse=True):
        if prediction_id not in matched_boxes and label_id not in matched_labels:
            matched_boxes.add(prediction_id)
            matched_labels.add(label_id)
    tp = len(matched_boxes)
    return tp, len(boxes) - tp, len(labels) - tp


def draw_boxes(image, boxes, color):
    for x1, y1, x2, y2, _ in boxes:
        cv2.rectangle(image, (x1, y1), (x2 - 1, y2 - 1), color, 1)


def inspect_pair(pair, out, min_area, tolerance):
    reference = binary(read_gray(pair / "temp.jpg"))
    photographed = read_gray(pair / "test.jpg")
    inspected = binary(photographed)
    diff = difference(reference, inspected, tolerance)
    filtered, boxes = locate(diff, min_area)
    labels = read_labels(pair / "labels.txt")
    tp, fp, fn = compare_boxes(boxes, labels)

    out.mkdir(parents=True, exist_ok=True)
    save_png(out / "diff.png", diff)
    save_png(out / "filtered.png", filtered)
    for name, mask in additional_masks(reference, inspected).items():
        save_png(out / f"{name}.png", mask)

    marked = cv2.cvtColor(photographed, cv2.COLOR_GRAY2BGR)
    draw_boxes(marked, boxes, PREDICTION_COLOR)
    save_png(out / "detections.png", marked)
    draw_boxes(marked, labels, ANNOTATION_COLOR)
    save_png(out / "comparison.png", marked)
    with (out / "boxes.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("x1", "y1", "x2", "y2", "area_px"))
        writer.writerows(boxes)

    return {
        "image_id": pair.name, "scenario": "control" if pair.name.startswith("control_") else "defective",
        "labels": len(labels), "detections": len(boxes), "tp": tp, "fp": fp, "fn": fn,
        "decision": "deviation_detected" if boxes else "no_deviation_detected",
    }


def ratio(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def evaluate(pairs, out, min_area, tolerance):
    rows = [inspect_pair(pair, out / pair.name, min_area, tolerance) for pair in pairs]
    with (out / "summary.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    tp, fp, fn = (sum(row[key] for row in rows) for key in ("tp", "fp", "fn"))
    controls = [row for row in rows if row["scenario"] == "control"]
    results = {
        "min_area_px": min_area, "tolerance_px": tolerance,
        "iou_threshold": IOU_THRESHOLD, "images": len(rows),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn),
        "f1": ratio(2 * tp, 2 * tp + fp + fn),
        "control_pairs": len(controls),
        "controls_with_false_alarms": sum(row["detections"] > 0 for row in controls),
        "defective_pairs_without_detections": sum(row["scenario"] == "defective" and not row["detections"] for row in rows),
    }
    report = json.dumps(results, indent=2)
    (out / "metrics.json").write_text(report + "\n", encoding="utf-8")
    print(report)


def shift_demo(pair, out, min_area):
    reference = binary(read_gray(pair / "temp.jpg"))
    height, width = reference.shape
    shift = np.float32([[1, 0, 5], [0, 1, 3]])
    shifted = cv2.warpAffine(reference, shift, (width, height), flags=cv2.INTER_NEAREST)
    corrected = cv2.warpAffine(shifted, cv2.invertAffineTransform(shift), (width, height), flags=cv2.INTER_NEAREST)
    # One common crop excludes the outer bands affected by padding.
    region = np.s_[8:-8, 8:-8]
    out.mkdir(parents=True, exist_ok=True)
    for name, image in (("shifted", shifted), ("corrected", corrected)):
        diff = cv2.absdiff(image[region], reference[region])
        filtered, boxes = locate(diff, min_area)
        save_png(out / f"{name}.png", filtered)
        print(f"{name}: {len(boxes)}")


def main():
    parser = argparse.ArgumentParser(description="Контроль печатных плат по паре изображений")
    parser.add_argument("--split", choices=("tune", "test"), required=True)
    parser.add_argument("--min-area", type=int, required=True)
    parser.add_argument("--tolerance", type=int, choices=(0, 1, 2), default=0)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--shift-demo", action="store_true", help="Опыт с известным сдвигом контрольной пары")
    args = parser.parse_args()
    if args.min_area < 1:
        parser.error("--min-area должен быть не меньше 1")
    pairs = sorted(pair for pair in (DATA / args.split).iterdir() if pair.is_dir())
    if args.shift_demo:
        control = next(pair for pair in pairs if pair.name.startswith("control_"))
        shift_demo(control, args.out, args.min_area)
    else:
        evaluate(pairs, args.out, args.min_area, args.tolerance)


if __name__ == "__main__":
    main()
