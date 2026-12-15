"""Измерение габаритов пластины, диаметров отверстий и межцентрового расстояния."""

import argparse
import csv
from math import dist, isfinite, pi, sqrt
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from geometry import bounding_box, draw_box_center
from silhouettes import minimum_rectangle, segment


def measure_plate(source, scale, threshold):
    material = segment(np.asarray(source), threshold, fill_holes=False)
    plate = ndimage.binary_fill_holes(material)
    labels, _ = ndimage.label(plate & ~material)
    areas = np.bincount(labels.ravel())
    holes = []
    for component in np.flatnonzero(areas[1:] >= 25) + 1:
        ys, xs = np.nonzero(labels == component)
        holes.append((float(xs.mean()), float(ys.mean()), float(len(xs))))
    if len(holes) != 2:
        raise ValueError(f'Ожидалось два отверстия, найдено {len(holes)}.')
    holes.sort(key=lambda hole: hole[0])
    u1,v1,n1 = holes[0]
    u2,v2,n2 = holes[1]
    length, width, angle, outline = minimum_rectangle(plate)
    box = bounding_box(plate)
    values = {**box, 'length_mm': scale*length, 'width_mm': scale*width,
              'angle_deg': angle, 'hole1_u_px': u1, 'hole1_v_px': v1,
              'hole2_u_px': u2, 'hole2_v_px': v2, 'hole1_d_mm': 2*scale*sqrt(n1/pi),
              'hole2_d_mm': 2*scale*sqrt(n2/pi), 'center_distance_mm': scale*dist((u1,v1),(u2,v2))}
    result = source.convert('RGB')
    drawing = ImageDraw.Draw(result)
    outline = [tuple(point) for point in outline]
    drawing.line(outline + outline[:1], fill='#ffdb75', width=2)
    drawing.line((u1,v1,u2,v2), fill='#77b8ff', width=2)
    for u,v,area in holes:
        radius = sqrt(area/pi)
        drawing.ellipse((u-radius,v-radius,u+radius,v+radius), outline='#6ee7d3', width=2)
        drawing.ellipse((u-3,v-3,u+3,v+3), fill='#ee544f')
    draw_box_center(drawing, box)
    return values, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scale', type=float, required=True, help='мм/пиксель')
    parser.add_argument('--threshold', type=int, default=120)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if not isfinite(args.scale) or args.scale <= 0 or not 1 <= args.threshold <= 254:
        parser.error('Укажите положительный масштаб и порог 1–254.')
    try:
        with Image.open(Path(__file__).parent / 'data/plate_top.png') as image:
            record, preview = measure_plate(image.convert('L'), args.scale, args.threshold)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    args.out.mkdir(parents=True, exist_ok=True)
    preview.save(args.out / 'plate_measurement.png')
    path = args.out / 'measurements.csv'
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=record.keys(), delimiter=';')
        writer.writeheader()
        writer.writerow({key:f'{value:.5f}' for key,value in record.items()})
    print(path)


if __name__ == '__main__':
    main()
