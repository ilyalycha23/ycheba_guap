"""ЛР № 11. Выявление, локализация и классификация дефектов поверхности."""

import argparse
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from sklearn.ensemble import RandomForestClassifier

DATA = Path(__file__).resolve().parent / "data"
CLASSES = ("scratch", "pit", "stain")
COLORS = {"scratch": "#08b7ed", "pit": "#ffae25", "stain": "#e164a6"}
SCALE_MM_PER_PX = 0.20
MIN_AREA_PX = 12
TRAIN_THRESHOLD = 24
IOU_THRESHOLD = 0.50
REJECT_AREA_MM2 = 8.0
REJECT_SCRATCH_LENGTH_MM = 8.0


@dataclass
class Region:
    mask: np.ndarray
    area: int
    center: tuple[float, float]
    bbox: tuple[int, int, int, int]
    length: float
    features: tuple[float, ...]


def read_gray(path):
    with Image.open(path) as image:
        return np.array(image.convert("L"))


def read_table(path):
    with path.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def write_table(path, columns, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def difference_map(image, reference, roi, normalize):
    # Вычитаем вещественные значения, чтобы сохранить знак разности яркостей.
    signed_difference = image.astype(np.float32) - reference
    if normalize:
        signed_difference -= np.median(signed_difference[roi])
    smoothed = ndi.gaussian_filter(signed_difference, sigma=0.7)
    return np.where(roi, np.abs(smoothed), 0.0)


def describe_region(mask, difference):
    v, u = np.nonzero(mask)
    center = (float(u.mean()), float(v.mean()))
    bbox = (int(u.min()), int(v.min()), int(u.max()), int(v.max()))
    points = np.column_stack((u, v)) - center
    # Главная ось маски задаёт направление измерения длины.
    variance, vectors = np.linalg.eigh(points.T @ points / len(points))
    length = float(np.ptp(points @ vectors[:, -1]) + 1)
    elongation = float(np.sqrt((variance[-1] + 0.25) / (variance[0] + 0.25)))
    u1, v1, u2, v2 = bbox
    fill = len(points) / ((u2 - u1 + 1) * (v2 - v1 + 1))
    mean_contrast = float(difference[mask].mean())
    rim = ndi.binary_dilation(mask, iterations=2) & ~mask
    contrast_drop = mean_contrast - float(difference[rim].mean())
    features = (float(len(points)), elongation, fill, mean_contrast, contrast_drop)
    return Region(mask, len(points), center, bbox, length, features)


def detect(difference, threshold):
    labels, _ = ndi.label(difference >= threshold, structure=np.ones((3, 3)))
    regions = []
    sizes = np.bincount(labels.ravel())
    for label in np.flatnonzero(sizes[1:] >= MIN_AREA_PX) + 1:
        regions.append(describe_region(labels == label, difference))
    return regions


def load_truth(name, annotations):
    with Image.open(DATA / "masks" / name) as image:
        labels = np.array(image)
    return {index: (labels == index, kind) for index, kind in annotations[name]}


def match_regions(regions, truth):
    pairs = []
    for index, region in enumerate(regions):
        for label, (mask, _) in truth.items():
            overlap = np.count_nonzero(region.mask & mask)
            union = region.area + np.count_nonzero(mask) - overlap
            iou = overlap / union
            if iou >= IOU_THRESHOLD:
                pairs.append((iou, index, label))
    # Маска дефекта и найденная область могут входить только в одну пару.
    matches = {}
    used_labels = set()
    for iou, index, label in sorted(pairs, reverse=True):
        if index not in matches and label not in used_labels:
            matches[index] = (label, iou)
            used_labels.add(label)
    return matches


def train_model(manifest, annotations, reference, roi):
    features, targets = [], []
    for row in manifest:
        if row["split"] != "train":
            continue
        name = row["image"]
        image = read_gray(DATA / "images" / name)
        difference = difference_map(image, reference, roi, normalize=True)
        regions = detect(difference, TRAIN_THRESHOLD)
        truth = load_truth(name, annotations)
        for index, (label, _) in match_regions(regions, truth).items():
            features.append(regions[index].features)
            targets.append(truth[label][1])
    if set(targets) != set(CLASSES):
        raise RuntimeError("The training sample must contain all three defect classes.")
    model = RandomForestClassifier(n_estimators=120, random_state=11)
    model.fit(features, targets)
    return model, Counter(targets)


def inspect_image(regions, predictions):
    if not regions:
        return "PASS"
    for region, kind in zip(regions, predictions):
        area_mm2 = region.area * SCALE_MM_PER_PX ** 2
        length_mm = region.length * SCALE_MM_PER_PX
        if area_mm2 + 1e-9 >= REJECT_AREA_MM2:
            return "REJECT"
        if kind == "scratch" and length_mm >= REJECT_SCRATCH_LENGTH_MM:
            return "REJECT"
    return "REVIEW"


def save_visuals(out, name, image, difference, regions, predictions):
    gray = Image.fromarray(image)
    overlay = gray.convert("RGB")
    draw = ImageDraw.Draw(overlay)
    mask = np.zeros_like(image, dtype=np.uint8)
    for index, (region, kind) in enumerate(zip(regions, predictions), 1):
        mask[region.mask] = 255
        u1, v1, u2, v2 = region.bbox
        color = COLORS[kind]
        draw.rectangle((u1 - 2, v1 - 2, u2 + 2, v2 + 2), outline=color, width=2)
        u, v = map(round, region.center)
        draw.line((u - 3, v, u + 3, v), fill=color)
        draw.line((u, v - 3, u, v + 3), fill=color)
        position = (u1, max(v1 - 15, 0))
        draw.text(position, f"{index} {kind}", fill=color, stroke_width=1, stroke_fill="black")
    Image.fromarray(mask).save(out / "mask" / name)
    Image.fromarray(np.clip(np.rint(difference), 0, 255).astype(np.uint8)).save(out / "difference" / name)
    overlay.save(out / "overlay" / name)


def ratio(num, den):
    return num / den if den else 0.0


def evaluate(rows, args, annotations, reference, roi, model, train_counts):
    totals = Counter()
    confusion = Counter()
    image_rows, defect_rows = [], []
    for dirname in ("mask", "difference", "overlay"):
        (args.out / dirname).mkdir(parents=True, exist_ok=True)
    for row in rows:
        name = row["image"]
        image = read_gray(DATA / "images" / name)
        difference = difference_map(image, reference, roi, normalize=not args.no_normalize)
        regions = detect(difference, args.threshold)
        predicted = model.predict([region.features for region in regions]) if regions else []
        decision = inspect_image(regions, predicted)
        save_visuals(args.out, name, image, difference, regions, predicted)

        # Разметка проверочного или контрольного кадра используется при оценке.
        truth = load_truth(name, annotations)
        matches = match_regions(regions, truth)
        tp, fp, fn = len(matches), len(regions) - len(matches), len(truth) - len(matches)
        totals.update(tp=tp, fp=fp, fn=fn, good_frames=int(not truth),
                      false_alarm_frames=int(not truth and bool(regions)))
        image_rows.append({
            "image": name, "illumination": row["illumination"], "reference_n": len(truth),
            "detected_n": len(regions), "tp": tp, "fp": fp, "fn": fn, "decision": decision,
        })
        for index, (region, kind) in enumerate(zip(regions, predicted)):
            ref_id, iou = matches.get(index, (None, None))
            true_kind = truth[ref_id][1] if ref_id is not None else ""
            if true_kind:
                confusion[true_kind, kind] += 1
            u1, v1, u2, v2 = region.bbox
            u, v = region.center
            defect_rows.append({
                "image": name, "id": index + 1, "predicted_class": kind,
                "u1": u1, "v1": v1, "u2": u2, "v2": v2, "uc": round(u, 2), "vc": round(v, 2),
                "area_px": region.area, "area_mm2": round(region.area * SCALE_MM_PER_PX ** 2, 2),
                "length_px": round(region.length, 2), "length_mm": round(region.length * SCALE_MM_PER_PX, 2),
                "reference_id": "" if ref_id is None else ref_id, "reference_class": true_kind,
                "iou": "" if iou is None else round(iou, 4),
            })

    tp, fp, fn = (totals[key] for key in ("tp", "fp", "fn"))
    stats = {
        "split": args.split, "threshold": args.threshold, "normalized": int(not args.no_normalize),
        "frames": len(rows), "reference_defects": tp + fn, "tp": tp, "fp": fp, "fn": fn,
        "precision": round(ratio(tp, tp + fp), 4), "recall": round(ratio(tp, tp + fn), 4),
        "f1": round(ratio(2 * tp, 2 * tp + fp + fn), 4),
        "class_accuracy_matched": round(ratio(sum(confusion[c, c] for c in CLASSES), tp), 4) if tp else "",
        "good_frames": totals["good_frames"], "false_alarm_frames": totals["false_alarm_frames"],
    }
    write_table(args.out / "metrics.csv", list(stats), [stats])
    write_table(args.out / "images.csv", list(image_rows[0]), image_rows)
    defect_columns = ("image", "id", "predicted_class", "u1", "v1", "u2", "v2", "uc", "vc",
                      "area_px", "area_mm2", "length_px", "length_mm", "reference_id",
                      "reference_class", "iou")
    write_table(args.out / "defects.csv", defect_columns, defect_rows)
    write_table(args.out / "confusion.csv", ["reference_class", *CLASSES], [
        {"reference_class": actual, **{c: confusion[actual, c] for c in CLASSES}}
        for actual in CLASSES
    ])
    write_table(args.out / "training.csv", ["class", "matched_regions"], [
        {"class": kind, "matched_regions": train_counts[kind]} for kind in CLASSES
    ])
    print(f"{args.split}: TP={tp}, FP={fp}, FN={fn}, F1={stats['f1']:.4f}")
    print(f"Results: {args.out.resolve()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("val", "test"), default="val")
    parser.add_argument("--threshold", type=int, default=24)
    parser.add_argument("--no-normalize", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.threshold <= 255:
        parser.error("--threshold must be between 1 and 255")

    manifest = read_table(DATA / "manifest.csv")
    annotations = defaultdict(list)
    for row in read_table(DATA / "instances.csv"):
        annotations[row["image"]].append((int(row["id"]), row["class"]))
    reference = read_gray(DATA / "reference.png")
    roi = read_gray(DATA / "roi.png") > 0
    model, counts = train_model(manifest, annotations, reference, roi)
    rows = [row for row in manifest if row["split"] == args.split]
    evaluate(rows, args, annotations, reference, roi, model, counts)


if __name__ == "__main__":
    main()
