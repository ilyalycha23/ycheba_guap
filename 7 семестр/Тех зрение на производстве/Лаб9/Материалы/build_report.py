# -*- coding: utf-8 -*-
"""Отчёт ЛР9 по ГОСТ 7.32."""
from __future__ import annotations

import json
import shutil
import statistics as st
from pathlib import Path

from gost_docx import add_fig, add_h, add_p, add_table, init_gost_doc

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
OUT = ROOT.parent / "ЛР9_ТЕХ_Лаврешин.docx"


def fmt(x, nd=3):
    if x is None:
        return "—"
    return f"{x:.{nd}f}"


def pct(num, den):
    if not den:
        return "—"
    return f"{num}/{den} ({100 * num / den:.1f} %)"


def rate_cell(summary, key_num, key_den):
  s = summary
  den = s.get(key_den) or 0
  if key_num == "code_correct_rate":
    num = round((s.get(key_num) or 0) * den) if den else 0
    return pct(num, den)
  if key_num == "ocr_exact_rate":
    num = round((s.get(key_num) or 0) * den) if den else 0
    return pct(num, den)
  return "—"


def val_row(mode, s):
  npos = s["ocr_positive_n"]
  return [
    mode,
    pct(round((s.get("code_correct_rate") or 0) * s["code_positive_n"]), s["code_positive_n"]),
    pct(round((s.get("ocr_exact_rate") or 0) * npos), npos),
    fmt(s.get("ocr_cer"), 4),
    f"код {s['code_false_read_n']}/{s['code_negative_n']}, OCR {s['ocr_false_read_n']}/{s['ocr_negative_n']}",
  ]


def code_ms_median(run_dir: Path) -> str:
  import csv

  rows = list(csv.DictReader((run_dir / "results.csv").open(encoding="utf-8-sig")))
  vals = [float(r["code_ms"]) for r in rows if r.get("code_expected")]
  return fmt(st.median(vals), 1) if vals else "—"


def main():
  env = json.loads((RESULTS / "environment.json").read_text(encoding="utf-8"))
  sel = json.loads((RESULTS / "selected_mode.json").read_text(encoding="utf-8"))
  test = json.loads((RESULTS / "test_selected" / "summary.json").read_text(encoding="utf-8"))
  video = json.loads((RESULTS / "video_selected" / "summary.json").read_text(encoding="utf-8"))
  v9 = json.loads((RESULTS / "variant9_code_area.json").read_text(encoding="utf-8"))
  timings = json.loads((RESULTS / "timing_runs.json").read_text(encoding="utf-8"))
  examples = json.loads((RESULTS / "error_examples" / "notes.json").read_text(encoding="utf-8"))
  mode = sel["mode"]

  doc = init_gost_doc()
  for t in ["ГУАП", "КАФЕДРА № 42"]:
    add_p(doc, t, center=True, bold=True, first_line=False)
  add_p(doc, "", first_line=False)
  add_p(doc, "ОТЧЕТ", center=True, bold=True, size=16, first_line=False)
  add_p(doc, "по лабораторной работе №9", center=True, bold=True, first_line=False)
  add_p(
    doc,
    "«Машинное чтение кодов и распознавание текста»",
    center=True,
    bold=True,
    first_line=False,
  )
  add_p(doc, "", first_line=False)
  add_p(doc, "ЗАЩИЩЕН С ОЦЕНКОЙ ПРЕПОДАВАТЕЛЬ", center=True, first_line=False)
  add_p(doc, "", first_line=False)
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
    "В лабораторных работах №5–7 выполнялось обнаружение инструментов на складе "
    "(wrench, hammer, pliers) по варианту 9. В настоящей работе рассматривается "
    "следующий этап прослеживаемости: чтение QR-кода или Code 128 и печатной строки "
    "маркировки формата PART-XXXX LOT-XX на учебных этикетках с заданными областями OCR.",
  )

  add_h(doc, "1 Цель работы, вариант и производственная задача")
  add_p(
    doc,
    "Цель работы — освоить декодирование штриховых кодов и OCR печатного текста "
    "на изображениях и видеокадрах, сравнить режимы предобработки, оценить "
    "показатели качества и время обработки на ПК.",
  )
  add_p(
    doc,
    "Вариант 9: производственный контекст — инструмент на складе; индивидуальное "
    "исследование — сравнение CODE_AREA = «full» и «roi» при фиксированных "
    "остальных параметрах: оценить медиану времени code_ms, качество декодирования "
    "и ограничения, накладываемые известной областью поиска кода.",
  )

  add_h(doc, "2 Характеристики вычислительной среды")
  add_p(
    doc,
    f"ОС: {env['os']}. Процессор: Intel Core (Family 6). Python {env['python']}, "
    f"OpenCV {env['opencv']}, NumPy, zxing-cpp {env['zxing_cpp']}, pytesseract "
    f"{env['pytesseract']}, Tesseract {env['tesseract']} ({env['tesseract_executable']}). "
    f"Язык OCR: eng (присутствует в списке {', '.join(env['languages'][:6])}…). "
    "Обработка выполнялась на CPU в Windows; среда проверена через run_lr9.py "
    "(CHECK_ONLY = True).",
  )

  add_h(doc, "3 Учебный набор данных и области интереса")
  add_p(
    doc,
    "Использован готовый синтетический набор из комплекта ЛР9: 15 изображений val "
    "(10 с кодом и текстом, 5 без маркировки), 25 изображений test (20 положительных, "
    "5 отрицательных), QR и Code 128 представлены поровну в положительных примерах. "
    "Файл ground_truth.csv задаёт эталонные строки кода и текста, координаты области "
    "кода (code_x, code_y, code_w, code_h) и области OCR (ocr_*). Эталон в декодер "
    "не передаётся.",
  )
  add_p(
    doc,
    "Видеоролик demo.avi: 100 кадров, 10 кадр/с, 8 сцен с разными этикетками и "
    "2 сцены без маркировки; каждая сцена повторена в 10 кадрах. Эталон — video_truth.csv.",
  )

  add_h(doc, "4 Алгоритм обработки и параметры распознавания")
  add_p(
    doc,
    "Последовательность (lr9_pc.py): опциональные искажения кадра (яркость, размытие, "
    "масштаб, JPEG) → поиск штриховых кодов zxing-cpp на полном кадре или в ROI → "
    "вырезание области OCR → увеличение ×2 → предобработка MODE (raw — серый кадр; "
    "otsu — бинаризация Отсу; adaptive — адаптивный порог) → Tesseract OCR (PSM = 7, "
    "LANG = eng, OEM = 1). Нормализация текста: NFC и свёртка пробелов; регистр и "
    "символы сохраняются. Метрики: доля верных кодов, точные совпадения OCR, CER, "
    "число ложных непустых ответов на отрицательных изображениях.",
  )

  add_h(doc, "5 Сравнение режимов предобработки на val")
  add_table(
    doc,
    ["Режим MODE", "Верный код / N+", "OCR точно / N+", "CER", "Ложный ответ (код / OCR)"],
    [val_row(m, sel["val"][m]) for m in ("raw", "otsu", "adaptive")],
    caption="Таблица 1 − Сравнение режимов на выборке val",
  )
  add_p(
    doc,
    "На val для raw и otsu совпали основные показатели (коды 10/10, OCR 8/10, "
    f"CER = {fmt(sel['val']['raw']['ocr_cer'], 4)}), ложные OCR на отрицательных — 5/5 у всех режимов. "
    "Режим adaptive ухудшил точное OCR до 6/10. Зафиксирован MODE = raw: при равном "
    "качестве с otsu он даёт меньшую медиану pipeline_ms на val "
    f"({fmt(sel['val']['raw']['pipeline_median_ms'], 1)} против "
    f"{fmt(sel['val']['otsu']['pipeline_median_ms'], 1)} мс). Выбор сделан до просмотра test.",
  )
  add_fig(
    doc,
    RESULTS / "val_raw" / "sample_0001_ocr.png",
    "Рисунок 1 − Участок OCR после предобработки (MODE = raw, val)",
    width_cm=12,
  )

  add_h(doc, "6 Результаты итоговой проверки test и измерение времени")
  add_p(
    doc,
    f"На test при MODE = {mode}: коды — {pct(20, 20)} correct, отказов no_read и ошибок wrong нет; "
    f"OCR точно — {pct(14, 20)}; CER = {fmt(test['ocr_cer'], 4)}; ложные непустые OCR на "
    f"отрицательных — {test['ocr_false_read_n']}/{test['ocr_negative_n']}. "
    f"По группам: Code128 OCR 10/10, QR OCR 4/10 — основная ошибка путаницы «0» и «O» в партии.",
  )
  add_table(
    doc,
    ["Запуск", "Число образцов", "Медиана pipeline_ms", "p95 pipeline_ms"],
    [
      [str(i + 1), t["samples"], fmt(t["pipeline_median_ms"], 1), fmt(t["pipeline_p95_ms"], 1)]
      for i, t in enumerate(timings)
    ],
    caption="Таблица 2 − Измерение времени выбранного режима (test, три повтора)",
  )
  add_p(
    doc,
    "Первый образец в серии изображений прогревается и не включается в оценку времени "
    "отдельно; в повторах time_1…time_3 медиана pipeline_ms снизилась с 463,6 до 394,8 мс "
    "за счёт прогрева кэша Tesseract. p95 остаётся около 500–580 мс.",
  )

  add_h(doc, "7 Видеопроверка")
  add_p(
    doc,
    f"VIDEO = data/demo.avi, STEP = 5, MODE = {mode}, RUN_NAME = video_selected. "
    "Обработано 20 кадров (номера 0, 5, …, 95): 16 положительных и 4 отрицательных. "
    f"Коды: {pct(16, 16)} correct; OCR точно — {pct(8, 16)}; CER = {fmt(video['ocr_cer'], 4)}; "
    f"ложные OCR на отрицательных кадрах — {video['ocr_false_read_n']}/4. "
    "Повторные кадры одной этикетки (10 кадров на сцену) не считаются независимыми изделиями.",
  )
  add_fig(
    doc,
    RESULTS / "video_selected" / "annotated" / "sample_0005.png",
    "Рисунок 2 − Кадр видео с рамками кода (зелёная) и OCR (красная)",
    width_cm=14,
  )

  add_h(doc, "8 Индивидуальное исследование (вариант 9, CODE_AREA)")
  add_table(
    doc,
    ["CODE_AREA", "Верный код / 10", "Медиана code_ms", "Медиана pipeline_ms"],
    [
      [
        "full (весь кадр)",
        pct(10, 10),
        code_ms_median(RESULTS / "var9_val_code_full"),
        fmt(v9["full"]["pipeline_median_ms"], 1),
      ],
      [
        "roi (известная область)",
        pct(10, 10),
        code_ms_median(RESULTS / "var9_val_code_roi"),
        fmt(v9["roi"]["pipeline_median_ms"], 1),
      ],
    ],
    caption="Таблица 3 − Сравнение области поиска кода на val (MODE = raw)",
  )
  add_p(
    doc,
    "При ограничении поиска кода ROI медиана code_ms снизилась примерно с 15,6 до 10,2 мс "
    "(ускорение декодирования ~35 %), доля верных кодов осталась 10/10. Ограничение ROI "
    "требует заранее заданных координат code_* в эталоне: при смещении этикетки на "
    "производстве область нужно пересчитывать, иначе возможны отказы no_read. "
    "Полный кадр устойчивее к смещению, но дороже по времени.",
  )
  add_fig(
    doc,
    RESULTS / "var9_val_code_full" / "annotated" / "sample_0002.png",
    "Рисунок 3 − Декодирование при CODE_AREA = full",
    width_cm=14,
  )
  add_fig(
    doc,
    RESULTS / "var9_val_code_roi" / "annotated" / "sample_0002.png",
    "Рисунок 4 − То же изображение при CODE_AREA = roi",
    width_cm=14,
  )

  add_h(doc, "9 Разбор показательных случаев (не менее пяти)")
  add_p(doc, examples["note_no_read"])
  fig_n = 5
  for ex in examples["cases"]:
    ann = RESULTS / "error_examples" / f"{ex['case']}_{ex['id']}_ann.png"
    if ann.exists():
      add_fig(
        doc,
        ann,
        f"Рисунок {fig_n} − {ex['id']}: {ex['kind']}",
        width_cm=13,
      )
      fig_n += 1
    add_p(
      doc,
      f"{ex['id']}: {ex['reason']} Эталон: «{ex['text_expected']}», ответ OCR: «{ex['ocr']}», "
      f"статус кода: {ex['code_status']}, ошибок редактирования: {ex['edit_errors']}.",
    )

  add_h(doc, "10 Программная реализация и файлы результатов")
  add_p(
    doc,
    "Использованы run_lr9.py (настройки опытов), lr9_pc.py (обработка), run_batch.py "
    "(пакетный запуск по методичке). Результаты каждого опыта: каталог results/<RUN_NAME> "
    "с files results.csv, summary.json, annotated/*.png, sample_0001_ocr.png … для первых трёх образцов.",
  )
  add_p(
    doc,
    "Основные каталоги: val_raw, val_otsu, val_adaptive; test_selected; video_selected; "
    "var9_val_code_full, var9_val_code_roi; time_1…time_3.",
  )

  add_h(doc, "11 Выводы и ограничения")
  add_p(
    doc,
    f"Зафиксирован режим MODE = {mode} (PSM = 7, CODE_AREA = full для основной ветви). "
    "На test штриховые коды прочитаны без ошибок; OCR точен на 70 % положительных "
    "примеров, основные сбои — замена цифры 0 латинской O в поле LOT на QR-этикетках. "
    "На отрицательных изображениях Tesseract стабильно возвращает ложный непустой текст "
    "в заданной области OCR без проверки «пустого» шаблона. Медиана времени обработки "
    "кадра на test — около 400–460 мс, что не подтверждает режим реального конвейера без "
    "отдельного измерения полной задержки.",
  )
  add_p(
    doc,
    "Ограничения: синтетические этикетки, один шаблон и шрифт, известные ROI, "
    "латиница/цифры, отсутствие опыта с реальной камерой склада. Для производства "
    "инструментов (вариант 9) потребуются реальные фото этикеток, калибровка ROI, "
    "правила отсечения ложного OCR и, при необходимости, ограничение CODE_AREA = roi "
    "после привязки к положению этикетки.",
  )

  add_h(doc, "12 Ответы на контрольные вопросы")
  qa = [
    (
      "Чем декодирование QR/Code 128 отличается от OCR?",
      "Коды — по стандарту модулей и контрольных сумм (zxing-cpp); OCR — посимвольное "
      "распознавание глифов Tesseract без гарантии формата.",
    ),
    (
      "Почему строка по шаблону может быть неверной?",
      "Поле ocr_format_valid проверяет только вид PART-#### LOT-##; номер изделия "
      "может быть прочитан с ошибкой (0/O).",
    ),
    (
      "Зачем отрицательные изображения?",
      "Оценить ложные срабатывания false_read при отсутствии маркировки.",
    ),
    (
      "Отказ, неверное чтение и ложный ответ?",
      "no_read — пустой ответ при эталоне; wrong — иной код; false_read — код при пустом эталоне.",
    ),
    (
      "Почему область OCR задаётся заранее?",
      "Программа не ищет произвольный текст на сцене; сравнение режимов должно быть при одной ROI.",
    ),
    (
      "Чем различаются raw, otsu и adaptive?",
      "Только подготовка серого OCR-фрагмента; декодер кодов не меняется.",
    ),
    (
      "Связь PSM и геометрии текста?",
      "PSM = 7 — одна строка; 6 — блок; 11 — разреженный текст.",
    ),
    (
      "Пустые ответы OCR и CER?",
      "Пустой ответ при непустом эталоне — ошибка вне CER; пустые эталоны оцениваются отдельно.",
    ),
    (
      "CER больше 1?",
      "Да, при большом числе вставок относительно короткого эталона.",
    ),
    (
      "Кириллица и латиница?",
      "Визуально похожие символы не объединяются — иначе скрывались бы ошибки маркировки.",
    ),
    (
      "Повторные кадры этикетки?",
      "Это повторные измерения одного изделия, а не независимая статистика партии.",
    ),
    (
      "Ограничения измерений времени?",
      "Не включают захват камеры, пропуск кадров видео и полный цикл MES; первый кадр видео без прогрева.",
    ),
  ]
  for q, a in qa:
    add_p(doc, q, bold=True, first_line=False)
    add_p(doc, a)

  add_h(doc, "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ")
  for i, src in enumerate(
    [
      "Методические указания к лабораторной работе №9 «Машинное чтение кодов и распознавание текста».",
      "Документация Tesseract OCR: https://tesseract-ocr.github.io/tessdoc/",
      "Комплект LR9_PC: run_lr9.py, lr9_pc.py, README.txt.",
    ],
    1,
  ):
    add_p(doc, f"{i}. {src}", first_line=False)

  doc.save(OUT)
  shutil.copy2(OUT, ROOT / "ЛР9_ТЕХ_Лаврешин.docx")
  print("saved", OUT)


if __name__ == "__main__":
  main()