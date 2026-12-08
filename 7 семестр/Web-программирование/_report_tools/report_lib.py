# -*- coding: utf-8 -*-
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


def fmt_para(p, indent: bool = True) -> None:
    pf = p.paragraph_format
    pf.line_spacing = 1.15
    pf.space_after = Pt(6)
    if indent:
        pf.first_line_indent = Cm(1.25)


def set_run_font(run, bold: bool = False, size: int = 14) -> None:
    run.bold = bold
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")


class Report:
    def __init__(self, lab: int, subtitle: str, *, title_style: str = "classic") -> None:
        self.lab = lab
        self.subtitle = subtitle.upper() if title_style == "classic" else subtitle
        self.title_style = title_style
        self.root = Path(r"D:\ycheba_guap\7 семестр\Web-программирование")
        self.assets = self.root / f"lab{lab}" / "report_assets"
        self.src = self.root / f"lab{lab}" / "signalboard"
        self.out = self.root / f"lab{lab}" / f"ЛР{lab}_Веб_Лаврешин.docx"
        self.doc = Document()
        self.fig = 0
        if title_style == "portrait":
            self._title_page_portrait()
        else:
            self._title_page()

    def _title_page_portrait(self) -> None:
        for line in ("ГУАП", "", "КАФЕДРА № 42", "", "", "ОТЧЕТ", "ЗАЩИЩЕН С ОЦЕНКОЙ ПРЕПОДАВАТЕЛЬ"):
            p = self.doc.add_paragraph()
            if line:
                run = p.add_run(line)
                set_run_font(run, bold=line in {"ГУАП", "ОТЧЕТ"})
            fmt_para(p, indent=False)
            if line == "ГУАП":
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER

        t0 = self.doc.add_table(rows=2, cols=5)
        t0.rows[0].cells[0].text = "ассистент"
        t0.rows[0].cells[4].text = "В. В. Жукалин"
        t0.rows[1].cells[0].text = "должность, уч. степень, звание"
        t0.rows[1].cells[2].text = "подпись, дата"
        t0.rows[1].cells[4].text = "инициалы, фамилия"

        for _ in range(2):
            self.doc.add_paragraph()

        p_sub = self.doc.add_paragraph()
        p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run_sub = p_sub.add_run(f"ОТЧЕТ О ЛАБОРАТОРНОЙ РАБОТЕ №{self.lab}")
        set_run_font(run_sub, bold=True)

        p_name = self.doc.add_paragraph()
        p_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run_font(p_name.add_run(self.subtitle), bold=True)

        for _ in range(2):
            self.doc.add_paragraph()

        p_course = self.doc.add_paragraph()
        p_course.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run_font(p_course.add_run("по курсу: Web-программирование"))

        self.doc.add_paragraph()
        p_work = self.doc.add_paragraph()
        p_work.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run_font(p_work.add_run("РАБОТУ ВЫПОЛНИЛ"), bold=True)

        t2 = self.doc.add_table(rows=2, cols=4)
        t2.rows[0].cells[0].text = "СТУДЕНТ гр. №"
        t2.rows[0].cells[1].text = "\t4321\t"
        t2.rows[0].cells[3].text = "\tИ.А. Лаврешин\t"
        t2.rows[1].cells[2].text = "подпись, дата"
        t2.rows[1].cells[3].text = "инициалы, фамилия"

        for _ in range(3):
            self.doc.add_paragraph()

        p_city = self.doc.add_paragraph()
        p_city.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run_font(p_city.add_run("Санкт-Петербург 2026"))

        self.page_break()

    def _title_page(self) -> None:
        for line in ("ГУАП", "", "КАФЕДРА № 42", "", "", "", "ОТЧЕТ", "ЗАЩИЩЕН С ОЦЕНКОЙ ПРЕПОДАВАТЕЛЬ"):
            p = self.doc.add_paragraph()
            if line:
                run = p.add_run(line)
                set_run_font(run, bold=line in {"ГУАП", "ОТЧЕТ"})
            fmt_para(p, indent=False)
            if line == "ГУАП":
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER

        t0 = self.doc.add_table(rows=2, cols=5)
        t0.rows[0].cells[0].text = "ассистент"
        t0.rows[0].cells[4].text = "В. В. Жукалин"
        t0.rows[1].cells[0].text = "должность, уч. степень, звание"
        t0.rows[1].cells[2].text = "подпись, дата"
        t0.rows[1].cells[4].text = "инициалы, фамилия"

        self.page_break()
        t1 = self.doc.add_table(rows=3, cols=1)
        t1.rows[0].cells[0].text = (
            f"ОТЧЕТ О ЛАБОРАТОРНОЙ РАБОТЕ №{self.lab}\n\n{self.subtitle}"
        )
        t1.rows[1].cells[0].text = "\n\n\nпо курсу: Web-программирование"

        self.page_break()
        t2 = self.doc.add_table(rows=2, cols=4)
        t2.rows[0].cells[0].text = "СТУДЕНТ гр. №"
        t2.rows[0].cells[1].text = "\t4321\t"
        t2.rows[0].cells[3].text = "\tИ.А. Лаврешин\t"
        t2.rows[1].cells[2].text = "подпись, дата"
        t2.rows[1].cells[3].text = "инициалы, фамилия"

        self.page_break()

    def nxt(self, step: int = 1) -> int:
        self.fig += step
        return self.fig

    def page_break(self) -> None:
        p = self.doc.add_paragraph()
        run = p.add_run()
        br = OxmlElement("w:br")
        br.set(qn("w:type"), "page")
        run._element.append(br)

    def heading(self, num: str, title: str, *, page_break: bool = True) -> None:
        if page_break:
            self.page_break()
        p = self.doc.add_paragraph(f"{num} {title}")
        fmt_para(p, indent=False)
        set_run_font(p.runs[0], bold=True)

    def heading2(self, num: str, title: str) -> None:
        p = self.doc.add_paragraph(f"{num} {title}")
        fmt_para(p, indent=False)
        set_run_font(p.runs[0], bold=True)

    def toc(self, entries: list[tuple[str, str]]) -> None:
        self.center("СОДЕРЖАНИЕ", bold=True)
        for left, right in entries:
            p = self.doc.add_paragraph()
            p.add_run(f"{left} {'.' * max(3, 60 - len(left))} {right}")
            fmt_para(p, indent=False)
        self.page_break()

    def bibliography(self, items: list[str]) -> None:
        self.page_break()
        p = self.doc.add_paragraph("СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ")
        fmt_para(p, indent=False)
        set_run_font(p.runs[0], bold=True)
        for i, item in enumerate(items, 1):
            p = self.doc.add_paragraph(f"{i}. {item}")
            fmt_para(p, indent=False)

    def appendix(self, letter: str, title: str, body_text: str, figure_name: str, figure_caption: str) -> None:
        self.page_break()
        p = self.doc.add_paragraph(f"ПРИЛОЖЕНИЕ {letter}")
        fmt_para(p, indent=False)
        set_run_font(p.runs[0], bold=True)
        p2 = self.doc.add_paragraph(title)
        fmt_para(p2, indent=False)
        set_run_font(p2.runs[0], bold=True)
        self.body(body_text)
        self.picture(figure_name, figure_caption, width=16)

    def body(self, text: str) -> None:
        for chunk in text.split("\n\n"):
            p = self.doc.add_paragraph(chunk.strip())
            fmt_para(p)

    def center(self, text: str, bold: bool = False, size: int = 14) -> None:
        p = self.doc.add_paragraph(text)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fmt_para(p, indent=False)
        set_run_font(p.runs[0], bold=bold, size=size)

    def table(self, headers: list[str], rows: list[list[str]]) -> None:
        tbl = self.doc.add_table(rows=1 + len(rows), cols=len(headers))
        tbl.style = "Table Grid"
        for i, h in enumerate(headers):
            tbl.rows[0].cells[i].text = h
        for ri, row in enumerate(rows):
            for ci, cell in enumerate(row):
                tbl.rows[ri + 1].cells[ci].text = cell

    def picture(self, name: str, caption: str, width: float = 15) -> None:
        path = self.assets / name
        if path.exists():
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run()
            run.add_picture(str(path), width=Cm(width))
        cap = self.doc.add_paragraph(caption)
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fmt_para(cap, indent=False)
        set_run_font(cap.runs[0], size=12)

    def questions(self, num: str, pairs: list[tuple[str, str]]) -> None:
        """Контрольные вопросы в отчёт не включаются."""

    def save(self, pdf: bool = True) -> None:
        self.doc.save(str(self.out))
        print("saved", self.out)
        if pdf:
            export_pdf(self.out)


def export_pdf(docx_path: Path) -> None:
    pdf_path = docx_path.with_suffix(".pdf")
    try:
        import win32com.client  # type: ignore

        word = win32com.client.Dispatch("Word.Application")
        word.Visible = False
        doc = word.Documents.Open(str(docx_path))
        doc.SaveAs(str(pdf_path), FileFormat=17)
        doc.Close()
        word.Quit()
        print("pdf", pdf_path)
    except Exception as exc:
        print("pdf skipped:", exc)


def strip_code_comments(text: str, rel: str = "") -> str:
    ext = Path(rel).suffix.lower()
    text = re.sub(r"/\*[\s\S]*?\*/", "", text)
    lines: list[str] = []
    for line in text.splitlines():
        if line.lstrip().startswith("//"):
            continue
        if ext in {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}:
            if re.match(r"^\s*//", line):
                continue
        lines.append(line)
    return "\n".join(lines)