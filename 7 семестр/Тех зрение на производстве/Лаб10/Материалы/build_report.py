# -*- coding: utf-8 -*-
"""Отчёт ЛР10 по ГОСТ 7.32 (оформление как ЛР6)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from gost_docx import add_fig, add_h, add_p, add_table, init_gost_doc

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
OUT = ROOT.parent / "ЛР10_ТЕХ_Лаврешин.docx"


def fmt(x, nd=3):
    if x is None:
        return "—"
    return f"{x:.{nd}f}"


def main():
    analysis = json.loads((RESULTS / "analysis.json").read_text(encoding="utf-8"))
    scales = json.loads((RESULTS / "scales.json").read_text(encoding="utf-8"))
    plate = analysis["plate"]
    bench = analysis["bench"]
    thr = analysis["threshold_cylinders"]

    doc = init_gost_doc()
    for t in ["ГУАП", "КАФЕДРА № 42"]:
        add_p(doc, t, center=True, bold=True, first_line=False)
    add_p(doc, "", first_line=False)
    add_p(doc, "ОТЧЕТ", center=True, bold=True, size=16, first_line=False)
    add_p(doc, "по лабораторной работе №10", center=True, bold=True, first_line=False)
    add_p(
        doc,
        "«Бесконтактный контроль размеров продукции и измерение их параметров на конвейере»",
        center=True,
        bold=True,
        first_line=False,
    )
    add_p(doc, "", first_line=False)
    add_p(doc, "ЗАЩИЩЕН С ОЦЕНКОЙ ПРЕПОДАВАТЕЛЬ", center=True, first_line=False)
    add_p(doc, "", first_line=False)
    add_p(doc, "", first_line=False)
    add_p(doc, "РАБОТУ ВЫПОЛНИЛ", center=True, first_line=False)
    add_p(doc, "", first_line=False)
    add_p(doc, "", first_line=False)
    add_p(doc, "", first_line=False)
    add_p(doc, "Санкт-Петербург 2026", center=True, first_line=False)

    add_h(doc, "ВВЕДЕНИЕ")
    add_p(
        doc,
        "В лабораторных работах №5–9 по варианту 9 рассматривался складской инструмент "
        "(wrench, hammer, pliers) и сопутствующая маркировка. В настоящей работе решается "
        "смежная производственная задача: по оптическим изображениям определить габариты, "
        "объём, положение и ориентацию изделий на конвейере — в том числе тары и заготовок, "
        "сопровождающих инструмент при хранении и сортировке.",
    )

    add_h(doc, "1 Цель работы и вариант задания")
    add_p(
        doc,
        "Цель работы — освоить измерение параметров продукции по контуру с одной и двух "
        "камер, перевод пиксельных координат в миллиметры, расчёт объёма по геометрической "
        "модели и переход к учебной системе координат робота.",
    )
    add_p(
        doc,
        "Вариант 9: производственный контекст — инструмент на складе; объект контроля — "
        "габариты и положение изделий на ленте конвейера Tablesort и в учебной постановке "
        "двух ракурсов (коробка, цилиндрическая тара). Измерения выполнены на ПК по архиву "
        "LR10_materials с использованием программ silhouettes.py, plate.py и measure_belt.py.",
    )

    add_h(doc, "2 Средства и калибровка масштаба")
    add_p(
        doc,
        "Среда: Python 3.12, NumPy, SciPy, Pillow; каталог LR10_2D. Масштаб определён по "
        "кадрам *_scale.png: измерено расстояние между центрами синих крестов на "
        "measure_pixels.html (альтернатива — автоматическое выделение крестов), длина "
        "80 мм разделена на расстояние в пикселях. Для пластины получено s = 0,25 мм/пикс "
        "(320 пикс между крестами). Для пары камер bench использованы отдельные масштабы "
        "верхнего и бокового ракурсов (см. таблицу 1).",
    )
    add_table(
        doc,
        ["Файл масштаба", "Отрезок, пикс", "s, мм/пикс"],
        [[i["path"].split("/")[-1], fmt(i["distance_px"], 1), fmt(i["scale_mm_px"], 5)] for i in scales],
        caption="Таблица 1 − Калибровочные масштабы",
    )

    add_h(doc, "3 Одна камера: кадры Tablesort")
    add_p(
        doc,
        "Выполнены команды silhouettes.py balls, cylinders и cylinders с порогом 135. "
        "Для серии Tablesort принят приближённый масштаб 0,056 мм/пикс. Порог сегментации "
        "по умолчанию — 120. Координаты рамки и центра относятся к исходному кадру; в PNG "
        "показан фрагмент с локальной рамкой (синий), центром (красный), измерительной "
        "границей (жёлтый) и контуром маски (бирюзовый).",
    )
    add_p(
        doc,
        "Проверка центра шарика № 1: u₁ = 1414, u₂ = 1485, v₁ = 328, v₂ = 401 пикс; "
        "u_c = (1414 + 1485)/2 = 1449,5; v_c = (328 + 401)/2 = 364,5 — совпадает с журналом. "
        "Аналогично для цилиндра № 1: u_c = 515,5, v_c = 172,5. Площадь шарика A = 13,23 мм², "
        "диаметр D = 2√(A/π) ≈ 4,10 мм, объём V = πD³/6 ≈ 36,2 мм³.",
    )
    add_fig(doc, RESULTS / "balls" / "balls_1.png", "Рисунок 1 − Шарик на конвейере (локализация и контур)", width_cm=11)
    add_fig(doc, RESULTS / "cylinders" / "cylinders_1.png", "Рисунок 2 − Цилиндр при пороге 120", width_cm=11)
    add_p(
        doc,
        f"Для цилиндра № 1 при пороге 120: L ≈ 7,76 мм, D ≈ 3,25 мм, угол θ ≈ {fmt(thr[0]['angle_120'], 1)}° "
        "(знак соответствует наклону длинной стороны минимального прямоугольника), "
        f"объём V = πD²L/4 ≈ {fmt(thr[0]['volume_120'], 1)} мм³.",
    )
    add_table(
        doc,
        ["№", "S₁₂₀, мм²", "S₁₃₅, мм²", "V₁₂₀, мм³", "V₁₃₅, мм³"],
        [
            [
                row["object_id"],
                fmt(row["area_120"], 2),
                fmt(row["area_135"], 2),
                fmt(row["volume_120"], 1),
                fmt(row["volume_135"], 1),
            ]
            for row in thr
        ],
        caption="Таблица 2 − Влияние порога на цилиндрические детали",
    )
    add_p(
        doc,
        "При повышении порога до 135 маска расширяется за счёт фона, площадь и расчётный "
        "объём завышаются (например, у объекта 1 объём с 64,4 до 111,0 мм³). Вывод: порог "
        "яркости критичен; для сравнения режимов следует фиксировать порог 120.",
    )

    add_h(doc, "4 Пластина с двумя отверстиями")
    add_p(
        doc,
        "Запуск: plate.py --scale 0,25 --out result/plate. Ручная проверка расстояния C между "
        f"центрами отверстий: C = s·√((u₂−u₁)²+(v₂−v₁)²) = {fmt(plate['center_distance_manual_mm'], 3)} мм; "
        f"в журнале C = {fmt(plate['center_distance_mm']['measured'], 3)} мм. Отклонение от "
        f"эталона {fmt(plate['center_distance_mm']['reference'], 0)} мм: Δ = "
        f"{fmt(plate['center_distance_mm']['abs'], 3)} мм ({fmt(plate['center_distance_mm']['rel_pct'], 3)} %).",
    )
    add_fig(doc, RESULTS / "plate" / "plate_measurement.png", "Рисунок 3 − Пластина: контур, отверстия и отрезок C", width_cm=13)
    add_table(
        doc,
        ["Параметр", "Измерено", "Эталон", "Δ", "δ, %"],
        [
            [
                "C, мм",
                fmt(plate["center_distance_mm"]["measured"], 3),
                fmt(plate["center_distance_mm"]["reference"], 0),
                fmt(plate["center_distance_mm"]["abs"], 3),
                fmt(plate["center_distance_mm"]["rel_pct"], 3),
            ],
            [
                "L, мм",
                fmt(plate["length_mm"]["measured"], 2),
                fmt(plate["length_mm"]["reference"], 0),
                fmt(plate["length_mm"]["abs"], 2),
                fmt(plate["length_mm"]["rel_pct"], 2),
            ],
            [
                "W, мм",
                fmt(plate["width_mm"]["measured"], 2),
                fmt(plate["width_mm"]["reference"], 0),
                fmt(plate["width_mm"]["abs"], 2),
                fmt(plate["width_mm"]["rel_pct"], 2),
            ],
        ],
        caption="Таблица 3 − Пластина: сравнение с plate_reference.csv",
    )

    add_h(doc, "5 Две камеры: bench (коробка и цилиндр)")
    add_p(
        doc,
        "Обработаны комплекты box_a, box_b, cylinder_a, cylinder_b. По верхнему виду — центр "
        "рамки, габариты или диаметр; по боковому — высота H. Объём: V_кор = LWH/1000, "
        "V_цил = πD²H/4000 см³. На выходных PNG проверены измерительные границы.",
    )
    add_fig(doc, RESULTS / "box_a" / "top_measurement.png", "Рисунок 4 − Коробка box_a, вид сверху", width_cm=12)
    add_fig(doc, RESULTS / "box_a" / "side_measurement.png", "Рисунок 5 − Коробка box_a, вид сбоку", width_cm=12)
    add_p(
        doc,
        "Габариты L и W коробки совпадают с эталоном с относительной погрешностью менее 0,4 %. "
        "Высота H по боковому контуру завышена (~61 мм вместо 46 мм) из‑за захвата тени под "
        "изделием, поэтому объём завышен (≈ 35 % к bench_reference.csv). Координаты xr, yr "
        "при измеренных масштабах совпадают с эталоном с точностью до 0,15 мм.",
    )

    add_h(doc, "6 Координаты и ориентация в системе робота")
    add_p(
        doc,
        "Использован data/workspace.json: начало (330, 225) пикс, поворот +90° вокруг Z, "
        "перенос t = (500, 150, 20) мм. Ручной расчёт для box_a: X = s·(u_c−330) = "
        "0,2667·(300−330) = −8,0 мм; Y = s·(225−v_c) = 0,2667·(225−230) = −1,33 мм; "
        "Z = H. X_r = 500 − Y = 501,33 мм; Y_r = 150 + X = 142,0 мм; Z_r = 20 + Z. "
        "Значения совпадают со столбцами xr_mm, yr_mm в measurements.csv. Угол в кадре "
        f"θ ≈ {fmt(bench['box_a']['measured'].get('angle_deg', 0), 2)}°; рабочий угол "
        "θ_раб = −θ_кадр (с приведением к [−90°; 90°)), θ_роб = θ_раб + 90°.",
    )
    add_table(
        doc,
        ["Изделие", "Параметр", "Измерено", "Эталон", "Δ"],
        [
            [
                "Пластина",
                "C, мм",
                fmt(plate["center_distance_mm"]["measured"], 3),
                fmt(plate["center_distance_mm"]["reference"], 0),
                fmt(plate["center_distance_mm"]["abs"], 3),
            ],
            [
                "Коробка, положение a",
                "V, см³",
                fmt(bench["box_a"]["measured"]["volume_cm3"], 2),
                fmt(bench["box_a"]["reference"]["volume_cm3"], 2),
                fmt(bench["box_a"]["delta"]["volume_cm3"]["abs"], 2),
            ],
            [
                "Коробка, положение b",
                "X_r, мм",
                fmt(bench["box_b"]["measured"]["xr_mm"], 2),
                fmt(bench["box_b"]["reference"]["xr_mm"], 2),
                fmt(bench["box_b"]["delta"]["xr_mm"]["abs"], 2),
            ],
            [
                "Цилиндр b",
                "D, мм",
                fmt(bench["cylinder_b"]["measured"]["diameter_mm"], 2),
                fmt(bench["cylinder_b"]["reference"]["diameter_mm"], 0),
                fmt(bench["cylinder_b"]["delta"]["diameter_mm"]["abs"], 2),
            ],
        ],
        caption="Таблица 4 − Сравнение с эталоном (фрагмент)",
    )

    add_h(doc, "7 Выводы")
    add_p(
        doc,
        "По одной камере получены положение, габариты и объём проекции на реальных кадрах "
        "Tablesort и на учебной пластине; диаметры отверстий и расстояние C согласуются с "
        "эталоном с долями процента. Порог сегментации существенно влияет на площадь и объём "
        "цилиндров на конвейере. Для объёма тары и координат робота потребовался боковой "
        "ракурс; при переходе к системе робота меняется знак рабочего угла из‑за направления "
        "оси Y вверх и поворота рабочей системы на 90°. Для производственного внедрения на "
        "складе (вариант 9) необходимы калибровка камер на месте, учёт тени и кромок при "
        "высоте, а также независимая проверка объёма эталонными средствами.",
    )

    doc.save(OUT)
    shutil.copy2(OUT, ROOT / "ЛР10_ТЕХ_Лаврешин.docx")
    print("saved", OUT)


if __name__ == "__main__":
    main()