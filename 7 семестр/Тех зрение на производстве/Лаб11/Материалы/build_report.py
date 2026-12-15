# -*- coding: utf-8 -*-
"""Отчёт ЛР11 по ГОСТ 7.32."""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

from gost_docx import add_fig, add_h, add_p, add_table, init_gost_doc

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
DATA = ROOT / "data"
OUT = ROOT.parent / "ЛР11_ТЕХ_Лаврешин.docx"


def fmt(x, nd=4):
    if x is None or x == "":
        return "—"
    return f"{float(x):.{nd}f}"


def main():
    analysis = json.loads((RESULTS / "analysis.json").read_text(encoding="utf-8"))
    val_rows = analysis["val_comparison"]
    thr = analysis["selected_threshold"]
    test = analysis["test_metrics"]
    dual = analysis["dual_defects"]
    err = analysis["error_defect"][0]
    conf = list(csv.DictReader((RESULTS / "test" / "confusion.csv").open(encoding="utf-8-sig")))

    doc = init_gost_doc()
    for t in ["ГУАП", "КАФЕДРА № 42"]:
        add_p(doc, t, center=True, bold=True, first_line=False)
    add_p(doc, "", first_line=False)
    add_p(doc, "ОТЧЕТ", center=True, bold=True, size=16, first_line=False)
    add_p(doc, "по лабораторной работе №11", center=True, bold=True, first_line=False)
    add_p(
        doc,
        "«Выявление дефектов изделий, локализация и их интеллектуальный анализ»",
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
        "В предыдущих работах по варианту 9 рассматривался складской инструмент и "
        "сопутствующий контроль маркировки и габаритов. В настоящей работе объектом "
        "является плоская металлическая пластина — типичная заготовка или оснастка "
        "при хранении и подготовке инструмента; выполняется обнаружение дефектов "
        "поверхности, их локализация, классификация и учебное решение о сортировке.",
    )

    add_h(doc, "1 Цель работы и вариант задания")
    add_p(
        doc,
        "Цель — освоить разностный контроль по опорному кадру, выделение областей "
        "порогом, оценку обнаружения по IoU, классификацию Random Forest и правило "
        "PASS / REVIEW / REJECT по геометрии дефекта.",
    )
    add_p(
        doc,
        "Вариант 9: производственный контекст — инструмент на складе; контроль качества "
        "плоских металлических пластин фиксированной установки камеры. Масштаб "
        "s = 0,20 мм/пикс; зона контроля задана data/roi.png.",
    )

    add_h(doc, "2 Исходные данные и метод")
    add_p(
        doc,
        "Набор LR11: 108 кадров 320×224 (train 48, val 24, test 36), классы scratch, pit, "
        "stain. Алгоритм inspect_defects.py: разность яркости с reference.png, медианная "
        "компенсация сдвига, сглаживание Гаусса, порог T, маркировка связных областей "
        "(минимум 12 пикс). Сопоставление с эталонной маской при IoU ≥ 0,50. Классификатор "
        "обучается на train при T = 24; для val/test меняется только порог обнаружения.",
    )

    add_h(doc, "3 Подбор порога на проверочной выборке")
    add_table(
        doc,
        ["T", "Компенсация", "TP", "FP", "FN", "P", "R", "F1", "Ложн. тревоги на исправных"],
        [
            [
                r["T"],
                "да" if r["normalize"] else "нет",
                r["tp"],
                r["fp"],
                r["fn"],
                fmt(r["precision"]),
                fmt(r["recall"]),
                fmt(r["f1"]),
                r["false_alarm_frames"],
            ]
            for r in val_rows
        ],
        caption="Таблица 1 − Сравнение четырёх запусков на val",
    )
    add_p(
        doc,
        f"Выбран порог T = {thr}: максимальный F1 = {fmt(val_rows[0]['f1'])} при компенсации "
        "(TP = 18, FN = 0). У T = 24 F1 ниже (0,8947) и одна пропущенная область; при T = 36 "
        "полнота падает до 0,5556. Без компенсации (val_raw) F1 = 0,7805 и две ложные тревоги "
        "на исправных кадрах вместо одной.",
    )
    add_p(
        doc,
        "Кадр val_018.png (offset, исправная пластина): при T = 24 и компенсации областей "
        "нет (PASS); без компенсации ложная область на почти всей пластине (FP = 1, REJECT). "
        "Кадр val_013.png (glare, без эталонного дефекта): программа выделяет область по блику "
        "(FP = 1), эталонная маска пуста — блик принят за дефект на этапе обнаружения.",
    )
    add_fig(
        doc,
        RESULTS / "val_24" / "mask" / "val_018.png",
        "Рисунок 1 − val_018.png, маска при T = 24 с компенсацией (пустая)",
        width_cm=10,
    )
    add_fig(
        doc,
        RESULTS / "val_raw" / "mask" / "val_018.png",
        "Рисунок 2 − val_018.png, маска без компенсации (ложная область)",
        width_cm=10,
    )
    add_fig(
        doc,
        RESULTS / "val_24" / "overlay" / "val_013.png",
        "Рисунок 3 − val_013.png: блик (glare) и ложное обнаружение",
        width_cm=11,
    )
    add_fig(
        doc,
        RESULTS / "val_24" / "overlay" / "val_021.png",
        "Рисунок 4 − Пример локализации на val_021.png (T = 24)",
        width_cm=11,
    )

    add_h(doc, "4 Контрольная выборка test")
    add_p(
        doc,
        f"Запуск: inspect_defects.py --split test --threshold {thr}. "
        f"TP = {test['tp']}, FP = {test['fp']}, FN = {test['fn']}; "
        f"P = {fmt(test['precision'])}, R = {fmt(test['recall'])}, F1 = {fmt(test['f1'])}. "
        f"Доля верных классов среди сопоставленных областей "
        f"class_accuracy_matched = {fmt(test['class_accuracy_matched'])} "
        "(31/32 на главной диагонали confusion.csv). Исправных кадров с ложной тревогой: "
        f"{test['false_alarm_frames']} из {test['good_frames']}.",
    )
    add_table(
        doc,
        ["Эталон \\ прогноз", "scratch", "pit", "stain"],
        [[c["reference_class"], c["scratch"], c["pit"], c["stain"]] for c in conf],
        caption="Таблица 2 − Матрица ошибок классификации (test)",
    )

    add_h(doc, "5 Локализация и сортировка (кадр с двумя дефектами)")
    add_p(
        doc,
        "Кадр test_008.png: два эталонных дефекта класса pit, обнаружены обе области "
        "(TP = 2). Решение REVIEW: площади 1,52 и 7,44 мм² и длины 1,81 и 3,25 мм ниже "
        "порогов браковки (8,0 мм² и 8,0 мм для царапины).",
    )
    add_fig(doc, DATA / "masks" / "test_008.png", "Рисунок 5 − Эталонная маска test_008.png", width_cm=10)
    add_fig(doc, RESULTS / "test" / "overlay" / "test_008.png", "Рисунок 6 − Разметка программы test_008.png", width_cm=11)
    add_table(
        doc,
        ["№", "Рамка (u₁,v₁,u₂,v₂)", "Центр (u_c,v_c)", "Площадь, мм²", "Длина, мм", "IoU", "Класс"],
        [
            [
                d["id"],
                f"({d['u1']},{d['v1']},{d['u2']},{d['v2']})",
                f"({d['uc']},{d['vc']})",
                d["area_mm2"],
                d["length_mm"],
                d["iou"],
                d["predicted_class"],
            ]
            for d in dual
        ],
        caption="Таблица 3 − Области test_008.png (defects.csv)",
    )
    add_p(
        doc,
        "Ручная проверка области 1: A_пикс = 38, A_мм² = 38·(0,20)² = 1,52 мм²; "
        "L_мм = 9,03·0,20 = 1,81 мм — совпадает с журналом.",
    )

    add_h(doc, "6 Разбор ошибки на test")
    add_p(
        doc,
        "test_010.png: дефект pit сопоставлен с IoU = 1,0, но классифицирован как stain "
        "(ошибка Random Forest на этапе классификации). Обнаружение корректное. "
        "Решение остаётся REVIEW, так как площадь 2,68 мм² и длина 2,2 мм не достигают "
        "порогов REJECT — ошибка класса не изменила сортировку.",
    )
    add_fig(doc, RESULTS / "test" / "overlay" / "test_010.png", "Рисунок 7 − Ошибка класса test_010.png", width_cm=11)
    add_fig(doc, DATA / "masks" / "test_010.png", "Рисунок 8 − Эталонная маска test_010.png", width_cm=10)

    add_h(doc, "7 Выводы")
    add_p(
        doc,
        "Компенсация медианой снижает ложные тревоги при общем сдвиге яркости (offset); "
        "локальный блик может остаться в карте разности и дать FP даже на исправной "
        "пластине. Оптимальный порог на val — T = 12 (F1 = 0,923); на test F1 = 0,928 при "
        "полной полноте обнаружения. Основные риски для производства (вариант 9): блики "
        "и пограничные размеры дефектов — решение REVIEW требует повторного контроля; "
        "ошибки класса при малых площадях не всегда влияют на браковку, но критичны для "
        "учёта вида дефекта.",
    )

    doc.save(OUT)
    shutil.copy2(OUT, ROOT / "ЛР11_ТЕХ_Лаврешин.docx")
    print("saved", OUT)


if __name__ == "__main__":
    main()