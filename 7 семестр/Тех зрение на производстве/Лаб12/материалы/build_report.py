# -*- coding: utf-8 -*-
"""Отчёт ЛР12 по ГОСТ 7.32."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from gost_docx import add_fig, add_h, add_p, add_table, init_gost_doc

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
DATA = ROOT / "data"
OUT = ROOT.parent / "ЛР12_ТЕХ_Лаврешин.docx"


def fmt(x, nd=4):
    return f"{float(x):.{nd}f}"


def main():
    analysis = json.loads((RESULTS / "analysis.json").read_text(encoding="utf-8"))
    sel = analysis["selected"]
    base = analysis["test_baseline"]
    test = analysis["test_selected"]

    doc = init_gost_doc()
    for t in ["ГУАП", "КАФЕДРА № 42"]:
        add_p(doc, t, center=True, bold=True, first_line=False)
    add_p(doc, "", first_line=False)
    add_p(doc, "ОТЧЕТ", center=True, bold=True, size=16, first_line=False)
    add_p(doc, "по лабораторной работе №12", center=True, bold=True, first_line=False)
    add_p(
        doc,
        "«Автоматический контроль качества изготовления печатных плат»",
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
        "В работах по варианту 9 рассматривался складской инструмент и сопутствующий "
        "контроль изделий. Печатные платы — элемент электронной оснастки инструмента "
        "и измерительной техники; в лабораторной работе выполняется сравнение "
        "проверяемого рисунка меди с эталоном для обнаружения видимых дефектов.",
    )

    add_h(doc, "1 Цель работы и вариант задания")
    add_p(
        doc,
        "Цель — научиться строить маску различий эталона и проверяемого изображения, "
        "локализовать связные области, оценить влияние min-area и tolerance на TP/FP/FN.",
    )
    add_p(
        doc,
        "Вариант 9: производственный контекст — инструмент на складе; объект — плата "
        "640×640 с разметкой class_id 1–6 (разрыв, перемычка, выемка, выступ, лишняя медь, "
        "пустота). IoU порог сопоставления рамок — 0,33.",
    )

    add_h(doc, "2 Подготовка данных и исходный запуск")
    add_p(
        doc,
        "В паре data/tune/00041000: разрыв дорожки — класс 1 (рамка 539, 259, 592, 316); "
        "перемычка между проводниками — класс 2 (454, 300, 493, 396). Исходный запуск "
        "tune_a1_t0: min-area = 1, tolerance = 0. На comparison.png оранжевые рамки — "
        "программа, голубые — разметка.",
    )
    add_fig(
        doc,
        RESULTS / "tune_a1_t0" / "00041000" / "comparison.png",
        "Рисунок 1 − Сопоставление рамок на 00041000",
        width_cm=11,
    )

    add_h(doc, "3 Направленные маски extra_copper и missing_copper")
    add_p(
        doc,
        "В inspect_pcb.py реализована функция additional_masks: cv2.subtract(inspected, "
        "reference) формирует избыток меди (перемычка, лишняя медь), cv2.subtract(reference, "
        "inspected) — недостаток (разрыв, пустота). Разрыв проявляется в missing_copper, "
        "перемычка — в extra_copper, так как на проверяемом кадре меди больше эталона в "
        "области перемычки и меньше в месте разрыва.",
    )
    add_p(
        doc,
        "Фрагмент кода:\n"
        "extra = cv2.subtract(inspected, reference)\n"
        "missing = cv2.subtract(reference, inspected)\n"
        "return {\"extra_copper\": extra, \"missing_copper\": missing}",
        first_line=False,
    )
    add_fig(
        doc,
        RESULTS / "tune_a1_t0" / "00041000" / "extra_copper.png",
        "Рисунок 2 − Маска избытка меди (перемычка класса 2)",
        width_cm=10,
    )
    add_fig(
        doc,
        RESULTS / "tune_a1_t0" / "00041000" / "missing_copper.png",
        "Рисунок 3 − Маска недостатка меди (разрыв класса 1)",
        width_cm=10,
    )

    add_h(doc, "4 Подбор параметров на tune")
    add_table(
        doc,
        ["Опыт", "min-area", "tolerance", "TP", "FP", "FN", "P", "R", "F1"],
        [
            [
                i + 1,
                e["min_area"],
                e["tolerance"],
                e["tp"],
                e["fp"],
                e["fn"],
                fmt(e["precision"]),
                fmt(e["recall"]),
                fmt(e["f1"]),
            ]
            for i, e in enumerate(analysis["tune_experiments"])
        ],
        caption="Таблица 1 − Пять настроечных опытов",
    )
    add_p(
        doc,
        f"Выбраны min-area = {sel['min_area']} пикс, tolerance = {sel['tolerance']} пикс "
        f"(максимальный F1 = {fmt(analysis['tune_experiments'][4]['f1'])} на tune). "
        "Рост min-area и tolerance снижает FP за счёт отсечения мелких областей и "
        "допуска смещения контуров, но уменьшает полноту (FN растёт).",
    )

    add_h(doc, "5 Проверка на test")
    add_table(
        doc,
        ["Запуск", "min-area", "tolerance", "TP", "FP", "FN", "P", "R", "F1", "Ложн. на control", "Пропуски"],
        [
            [
                "исходный",
                1,
                0,
                base["tp"],
                base["fp"],
                base["fn"],
                fmt(base["precision"]),
                fmt(base["recall"]),
                fmt(base["f1"]),
                base["controls_with_false_alarms"],
                base["defective_pairs_without_detections"],
            ],
            [
                "выбранный",
                sel["min_area"],
                sel["tolerance"],
                test["tp"],
                test["fp"],
                test["fn"],
                fmt(test["precision"]),
                fmt(test["recall"]),
                fmt(test["f1"]),
                test["controls_with_false_alarms"],
                test["defective_pairs_without_detections"],
            ],
        ],
        caption="Таблица 2 − Два запуска на test",
    )
    add_p(
        doc,
        "Контрольные пары control_* без ложных срабатываний в обоих запусках. Исходный "
        "режим даёт FP = 1900 (мелкие полосы вдоль контуров); выбранный — FP = 29, "
        "F1 вырос с 0,037 до 0,400.",
    )

    add_h(doc, "6 Примеры локализации и ошибок на test")
    add_p(
        doc,
        "12100001: TP = 3, FP = 0 — три рамки совпали с разметкой (верная локализация). "
        "12100003: TP = 5, FP = 22 — множество мелких ложных областей вдоль трасс "
        "(остаточное несовпадение контуров при tolerance = 2). 12100000: только 1 из 7 "
        "дефектов сопоставлен (FN = 6) — мелкие дефекты отфильтрованы min-area = 60.",
    )
    add_fig(
        doc,
        RESULTS / "test_a60_t2" / "12100001" / "comparison.png",
        "Рисунок 4 − Верная локализация (12100001)",
        width_cm=11,
    )
    add_fig(
        doc,
        RESULTS / "test_a60_t2" / "12100003" / "comparison.png",
        "Рисунок 5 − Ложные срабатывания (12100003)",
        width_cm=11,
    )
    add_fig(
        doc,
        RESULTS / "test_a60_t2" / "12100000" / "comparison.png",
        "Рисунок 6 − Пропуски мелких дефектов (12100000)",
        width_cm=11,
    )

    add_h(doc, "7 Опыт со сдвигом изображения")
    add_p(
        doc,
        "shift-demo: сдвиг эталона на (5, 3) пикс и обратная коррекция. Во внутренней "
        "области кадра при min-area = 25: до коррекции 24 рамки (shifted.png), после — 0 "
        "(corrected.png). Смещение без выравнивания даёт длинные полосы разности вдоль "
        "дорожек; коррекция устраняет ложные срабатывания в учебном опыте.",
    )
    add_fig(doc, RESULTS / "shift" / "shifted.png", "Рисунок 7 − diff после сдвига (24 области)", width_cm=10)
    add_fig(doc, RESULTS / "shift" / "corrected.png", "Рисунок 8 − diff после обратного сдвига", width_cm=10)

    add_h(doc, "8 Выводы")
    add_p(
        doc,
        "По изображению поверхности платы можно заключить о наличии отклонений рисунка "
        "меди относительно эталона, но не о внутренних дефектах под маской. Для варианта 9 "
        "на производстве необходимы точное совмещение кадров, подбор min-area/tolerance "
        "по tune и анализ направленных масок для разделения избытка и недостатка меди. "
        "Компромисс: повышение порогов улучшает точность на test, но увеличивает риск "
        "пропуска мелких дефектов.",
    )

    doc.save(OUT)
    shutil.copy2(OUT, ROOT / "ЛР12_ТЕХ_Лаврешин.docx")
    print("saved", OUT)


if __name__ == "__main__":
    main()