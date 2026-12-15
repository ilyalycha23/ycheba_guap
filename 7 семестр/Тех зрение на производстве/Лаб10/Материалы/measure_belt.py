"""Измерение коробки или вертикального цилиндра по двум фотографиям."""

import argparse
import csv
from math import isfinite, pi, sqrt
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps
from scipy import ndimage

from geometry import bounding_box, draw_box_center, load_workspace, map_coordinates
from silhouettes import minimum_rectangle, perimeter, segment


def load_view(path, threshold, polarity):
    with Image.open(path) as original:
        image = ImageOps.exif_transpose(original).convert('L')
    gray = np.asarray(image)
    if polarity == 'light':
        gray = 255 - gray
    try:
        mask = segment(gray, threshold)
    except ValueError as exc:
        raise ValueError(f'{path.name}: {exc}') from exc
    return image, mask


def mark_mask(image, mask):
    annotated = image.convert('RGB')
    drawing = ImageDraw.Draw(annotated)
    edge = mask & ~ndimage.binary_erosion(mask)
    rows, cols = np.nonzero(edge)
    drawing.point(list(zip(cols, rows)), fill='#6ee7d3')
    return annotated, drawing


def measure(top, side, top_mask, side_mask, kind, top_scale, side_scale, workspace):
    top_image, draw_top = mark_mask(top, top_mask)
    side_image, draw_side = mark_mask(side, side_mask)
    side_rows = np.flatnonzero(side_mask.any(axis=1))
    height = (np.ptp(side_rows) + 1) * side_scale
    part_area = top_mask.sum() * top_scale**2
    box = bounding_box(top_mask)
    values = {
        'shape': kind,
        'top_scale_mm_px': top_scale,
        'side_scale_mm_px': side_scale,
        'height_mm': height,
        'area_mm2': part_area,
        'perimeter_mm': perimeter(top_mask, top_scale),
        **box,
    }
    color = '#ffdb75'
    y1, y2 = int(side_rows.min()), int(side_rows.max())
    draw_side.line((0, y1, side_image.width - 1, y1), fill=color, width=2)
    draw_side.line((0, y2, side_image.width - 1, y2), fill=color, width=2)
    if kind == 'box':
        a, b, theta, rectangle = minimum_rectangle(top_mask)
        length, width = a * top_scale, b * top_scale
        points = [tuple(point) for point in rectangle]
        draw_top.line(points + points[:1], fill=color, width=2)
        values.update(length_mm=length, width_mm=width, angle_deg=theta,
                      volume_cm3=length * width * height / 1000)
    else:
        diameter = 2 * sqrt(part_area / pi)
        cx, cy = box['uc_px'], box['vc_px']
        radius = diameter / (2 * top_scale)
        draw_top.ellipse((cx-radius, cy-radius, cx+radius, cy+radius), outline=color, width=2)
        values.update(diameter_mm=diameter, volume_cm3=pi * diameter**2 * height / 4000)
    draw_box_center(draw_top, box)
    values.update(map_coordinates(box, top_scale, height, values.get('angle_deg'), workspace))
    return values, top_image, side_image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind', required=True, choices=['box', 'cylinder'])
    parser.add_argument('--top', type=Path, required=True)
    parser.add_argument('--side', type=Path, required=True)
    parser.add_argument('--top-scale', type=float, required=True, help='мм/пиксель для снимка сверху')
    parser.add_argument('--side-scale', type=float, required=True, help='мм/пиксель для снимка сбоку')
    parser.add_argument('--top-threshold', type=int, default=120)
    parser.add_argument('--side-threshold', type=int, default=120)
    parser.add_argument('--top-polarity', choices=['dark', 'light'], default='dark')
    parser.add_argument('--side-polarity', choices=['dark', 'light'], default='dark')
    parser.add_argument('--workspace', type=Path, default=Path(__file__).parent / 'data/workspace.json')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if any(not isfinite(s) or s <= 0 for s in (args.top_scale, args.side_scale)):
        parser.error('Масштабы должны быть положительными числами.')
    if not all(1 <= t <= 254 for t in (args.top_threshold, args.side_threshold)):
        parser.error('Пороги яркости должны быть в диапазоне 1–254.')
    try:
        top, top_mask = load_view(args.top, args.top_threshold, args.top_polarity)
        side, side_mask = load_view(args.side, args.side_threshold, args.side_polarity)
        workspace = load_workspace(args.workspace, top.size)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    values, top_image, side_image = measure(top, side, top_mask, side_mask, args.kind,
                                           args.top_scale, args.side_scale, workspace)
    args.out.mkdir(parents=True, exist_ok=True)
    top_image.save(args.out / 'top_measurement.png')
    side_image.save(args.out / 'side_measurement.png')
    target = args.out / 'measurements.csv'
    with target.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=values.keys(), delimiter=';')
        writer.writeheader()
        writer.writerow({k: (v if isinstance(v, str) else f'{v:.5f}') for k, v in values.items()})
    print(target)


if __name__ == '__main__':
    main()
