# -*- coding: utf-8 -*-
import fitz
from pathlib import Path
from docx import Document

out_dir = Path(r"D:\ycheba_guap\7 семестр\МиспИСИТ\Курсовая\_study")
out_dir.mkdir(exist_ok=True)

pdfs = [
    Path(r"D:\ycheba_guap\7 семестр\МиспИСИТ\Курсовая\Материалы и т.п\МИСПИСИТКП(Р).pdf"),
    Path(r"D:\ycheba_guap\7 семестр\МиспИСИТ\Курсовая\Материалы и т.п\МИСПИСИТВопросы7102024.pdf"),
]
for pdf in pdfs:
    doc = fitz.open(pdf)
    parts = [f"PAGES {doc.page_count}\n"]
    for i, p in enumerate(doc):
        parts.append(f"\n========== PAGE {i+1} ==========\n")
        parts.append(p.get_text())
    (out_dir / (pdf.stem + ".txt")).write_text("".join(parts), encoding="utf-8")
    print("wrote", pdf.stem, "pages", doc.page_count)

docs = [
    Path(r"D:\ycheba_guap\7 семестр\МиспИСИТ\lab1\ЛР1_Отчет_Лаврешин_МиСП.docx"),
    Path(r"D:\ycheba_guap\7 семестр\МиспИСИТ\lab2\ЛР2_Отчет_Лаврешин_МиСП.docx"),
    Path(r"D:\ycheba_guap\7 семестр\МиспИСИТ\lab3\ЛР3_Отчет_Лаврешин_МиСП.docx"),
    Path(r"D:\ycheba_guap\7 семестр\МиспИСИТ\lab4\ЛР4_Отчет_Лаврешин_МиСП.docx"),
    Path(r"D:\ycheba_guap\7 семестр\Разработка и анализ требований\lab1\Отчет_ЛР1_Лаврешин_РиАТ.docx"),
    Path(r"D:\ycheba_guap\7 семестр\Разработка и анализ требований\lab2\Отчет_ЛР2_Лаврешин_РиАТ.docx"),
    Path(r"D:\ycheba_guap\7 семестр\Разработка и анализ требований\lab3\Отчет_ЛР3_Лаврешин_РиАТ.docx"),
    Path(r"D:\ycheba_guap\7 семестр\Разработка и анализ требований\lab4\Отчет_ЛР4_Лаврешин_РиАТ.docx"),
    Path(r"D:\ycheba_guap\7 семестр\Разработка и анализ требований\lab5\Отчет_ЛР5_Лаврешин_РиАТ.docx"),
    Path(r"D:\ycheba_guap\7 семестр\Разработка и анализ требований\lab6\Отчет_ЛР6_Лаврешин_РиАТ.docx"),
    Path(r"D:\ycheba_guap\7 семестр\Разработка и анализ требований\lab7\Отчет_ЛР7_Лаврешин_РиАТ.docx"),
    Path(r"D:\ycheba_guap\7 семестр\Разработка и анализ требований\lab8\Отчет_ЛР8_Лаврешин_РиАТ.docx"),
    Path(r"D:\ycheba_guap\7 семестр\МиспИСИТ\Курсовая\Примеры\Пример 2 (Трубачев)\ПЗ_курсовая_Трубачев_АИС_Невская_мебельная_фабрика.docx"),
]
for f in docs:
    d = Document(str(f))
    parts = []
    for p in d.paragraphs:
        t = p.text.strip()
        if t:
            parts.append(t)
    parts.append("\n===== TABLES =====")
    for ti, table in enumerate(d.tables):
        parts.append(f"\n--- TABLE {ti} ---")
        for row in table.rows:
            parts.append(" | ".join(c.text.strip().replace("\n", " ") for c in row.cells))
    dest = out_dir / (f.stem + ".txt")
    dest.write_text("\n".join(parts), encoding="utf-8")
    print("wrote", dest.name, "paras", len(d.paragraphs), "tables", len(d.tables))
