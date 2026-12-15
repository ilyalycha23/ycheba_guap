"""Положение рамки и переход между учебными системами координат."""

import json
from math import cos, isfinite, radians, sin

import numpy as np


def bounding_box(mask, offset=(0, 0)):
    rows, columns = np.nonzero(mask)
    u0, v0 = offset
    u1, u2 = int(columns.min()) + u0, int(columns.max()) + u0
    v1, v2 = int(rows.min()) + v0, int(rows.max()) + v0
    return {'u1_px': u1, 'v1_px': v1, 'u2_px': u2, 'v2_px': v2,
            'uc_px': (u1 + u2) / 2, 'vc_px': (v1 + v2) / 2}


def draw_box_center(drawing, box, offset=(0, 0)):
    u0, v0 = offset
    drawing.rectangle((box['u1_px']-u0, box['v1_px']-v0,
                       box['u2_px']-u0, box['v2_px']-v0), outline='#77b8ff', width=1)
    u, v = box['uc_px']-u0, box['vc_px']-v0
    drawing.line((u-6,v,u+6,v), fill='#ff6557', width=2)
    drawing.line((u,v-6,u,v+6), fill='#ff6557', width=2)


def axial_angle(angle_deg):
    return (angle_deg + 90) % 180 - 90


def load_workspace(path, image_size):
    data = json.loads(path.read_text(encoding='utf-8'))
    if tuple(data['image_size_px']) != image_size:
        raise ValueError('Размер верхнего изображения отличается от указанного в системе координат.')
    u0,v0 = data['origin_px']
    tx,ty,tz = data['translation_mm']
    angle = data['rotation_z_deg']
    if not all(isfinite(q) for q in (u0,v0,tx,ty,tz,angle)):
        raise ValueError('Координаты и угол преобразования должны быть конечными числами.')
    return data


def map_coordinates(box, scale, height_mm, angle_deg, workspace):
    u0, v0 = workspace['origin_px']
    phi_deg = workspace['rotation_z_deg']
    tx, ty, tz = workspace['translation_mm']
    x = scale * (box['uc_px'] - u0)
    y = scale * (v0 - box['vc_px'])
    z = height_mm
    phi = radians(phi_deg)
    result = {'x_mm': x, 'y_mm': y, 'z_mm': z,
              'xr_mm': cos(phi)*x - sin(phi)*y + tx,
              'yr_mm': sin(phi)*x + cos(phi)*y + ty,
              'zr_mm': z + tz}
    if angle_deg is not None:
        result['theta_work_deg'] = axial_angle(-angle_deg)
        result['theta_robot_deg'] = axial_angle(result['theta_work_deg'] + phi_deg)
    return result
