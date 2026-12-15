"""Измерения по открытым кадрам конвейера Tablesort."""

import argparse
import csv
from math import atan2, cos, degrees, pi, sin, sqrt
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import ConvexHull

from geometry import axial_angle, bounding_box, draw_box_center


SOURCES = {
    'balls': ('example_image_balls_01.png', [(1450, 366), (1800, 355), (465, 1297), (1170, 1355)], 74),
    'cylinders': ('example_image_cylinders_01.png', [(514, 174), (767, 320), (1358, 908), (1656, 1295)], 98),
}


def segment(crop, threshold, fill_holes=True):
    gray = ndimage.gaussian_filter(crop.astype(float), 1.6)
    labels, _ = ndimage.label(gray < threshold, structure=np.ones((3, 3)))
    counts = np.bincount(labels.ravel())
    if len(counts) == 1:
        raise ValueError('При данном пороге объект не найден')
    selected = 1 + np.argmax(counts[1:])
    mask = labels == selected
    if fill_holes:
        mask = ndimage.binary_fill_holes(mask)
    if (mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any()):
        raise ValueError('Маска касается края фрагмента. Измените порог')
    return mask


def perimeter(mask, scale):
    framed = np.pad(mask, 1)
    crossings_x = np.count_nonzero(framed[:, 1:] != framed[:, :-1])
    crossings_y = np.count_nonzero(framed[1:, :] != framed[:-1, :])
    diag_a = np.count_nonzero(framed[1:, 1:] != framed[:-1, :-1])
    diag_b = np.count_nonzero(framed[1:, :-1] != framed[:-1, 1:])
    return scale * pi / 8 * (crossings_x + crossings_y + (diag_a + diag_b) / sqrt(2))


def minimum_rectangle(mask):
    edges = mask & ~ndimage.binary_erosion(mask)
    row, col = np.nonzero(edges)
    grid = np.column_stack((col, row)).astype(float)
    offsets = np.array([[-0.5, -0.5], [-0.5, 0.5], [0.5, -0.5], [0.5, 0.5]])
    corners = (grid[:, None, :] + offsets).reshape(-1, 2)
    hull = corners[ConvexHull(corners).vertices]
    vectors = np.roll(hull, -1, axis=0) - hull
    angles = np.unique(np.mod(np.arctan2(vectors[:, 1], vectors[:, 0]), pi / 2))
    best = None
    for angle in angles:
        along = np.array([cos(angle), sin(angle)])
        across = np.array([-sin(angle), cos(angle)])
        u, v = hull @ along, hull @ across
        a, b = np.ptp(u), np.ptp(v)
        if best is None or a * b < best[0]:
            bound = np.array([[u.min(), v.min()], [u.max(), v.min()],
                              [u.max(), v.max()], [u.min(), v.max()]])
            direction = along if a >= b else across
            theta = axial_angle(degrees(atan2(direction[1], direction[0])))
            best = a * b, max(a, b), min(a, b), theta, bound @ np.stack((along, across))
    _, length, width, angle, outline = best
    return length, width, angle, outline


def measure(source, out, threshold, scale):
    path, centers, size = SOURCES[source]
    src = Path(__file__).parent / 'data' / path
    out.mkdir(parents=True, exist_ok=True)
    values = []
    with Image.open(src) as frame:
        for i, (x, y) in enumerate(centers, 1):
            image = frame.crop((x - size, y - size, x + size, y + size)).convert('L')
            mask = segment(np.asarray(image), threshold)
            area = mask.sum() * scale**2
            offset = (x - size, y - size)
            box = bounding_box(mask, offset)
            record = {'object_id': i, **box, 'area_mm2': area, 'perimeter_mm': perimeter(mask, scale)}
            preview = image.convert('RGB')
            draw = ImageDraw.Draw(preview)
            if source == 'balls':
                diameter = 2 * sqrt(area / pi)
                record.update(diameter_mm=diameter, volume_mm3=pi * diameter**3 / 6)
                radius = diameter / (2 * scale)
                cx, cy = box['uc_px'] - offset[0], box['vc_px'] - offset[1]
                draw.ellipse((cx-radius, cy-radius, cx+radius, cy+radius), outline='#ffdb75', width=2)
            else:
                length, width, theta, outline = minimum_rectangle(mask)
                length_mm = length * scale
                diameter_mm = width * scale
                record.update(length_mm=length_mm, diameter_mm=diameter_mm, angle_deg=theta,
                              volume_mm3=pi * diameter_mm**2 * length_mm / 4)
                polygon = [tuple(point) for point in outline]
                draw.line(polygon + polygon[:1], fill='#ffdb75', width=2)
            edge = mask & ~ndimage.binary_erosion(mask)
            ys, xs = np.nonzero(edge)
            draw.point(list(zip(xs, ys)), fill='#6ee7d3')
            draw_box_center(draw, box, offset)
            preview.save(out / f'{source}_{i}.png')
            values.append(record)
    with (out / 'measurements.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=values[0].keys(), delimiter=';')
        writer.writeheader()
        for record in values:
            writer.writerow({k: f'{v:.4f}' if k != 'object_id' else v for k, v in record.items()})
    print(out / 'measurements.csv')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', choices=SOURCES)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--threshold', type=int, default=120)
    parser.add_argument('--scale', type=float, default=0.056, help='мм/пиксель')
    args = parser.parse_args()
    if not 1 <= args.threshold <= 254 or not np.isfinite(args.scale) or args.scale <= 0:
        parser.error('Укажите порог 1–254 и положительный масштаб.')
    measure(args.source, args.out, args.threshold, args.scale)


if __name__ == '__main__':
    main()
