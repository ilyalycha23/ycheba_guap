# -*- coding: utf-8 -*-
"""Сборка пояснительной записки по официальному бланку ГУАП."""
from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.section import WD_SECTION_START
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from report_diagrams import make_diagrams

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
FIG = DOCS / "figures"
SHOT = ROOT / "evidence" / "screenshots"
OUT = ROOT / "ПЗ_Лаврешин_АИС_учета_платежей.docx"


def set_run_font(run, name="Times New Roman", size=14, bold=False):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    for key in ("ascii", "hAnsi", "eastAsia", "cs"):
        rFonts.set(qn("w:" + key), name)
    half = str(int(size * 2))
    for tag in ("w:sz", "w:szCs"):
        node = rPr.find(qn(tag))
        if node is None:
            node = OxmlElement(tag)
            rPr.append(node)
        node.set(qn("w:val"), half)


def shade_clear(doc):
    for node in doc.element.xpath(".//w:rPr/w:highlight | .//w:rPr/w:shd"):
        node.getparent().remove(node)


def field(paragraph, instruction):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instr, end])


class Report:
    def __init__(self):
        make_diagrams(FIG)
        self.doc = Document(str(DOCS / "templates" / "official_coursework.docx"))
        self.table_no = 0
        self.figure_no = 0
        self.fill_title()
        sec = self.doc.add_section(WD_SECTION_START.NEW_PAGE)
        sec.page_width, sec.page_height = Cm(21), Cm(29.7)
        sec.left_margin, sec.right_margin = Cm(3), Cm(1.5)
        sec.top_margin, sec.bottom_margin = Cm(2), Cm(2)
        sec.footer.is_linked_to_previous = False
        title_pg = sec._sectPr.find(qn("w:titlePg"))
        if title_pg is not None:
            sec._sectPr.remove(title_pg)
        foot = sec.footer.paragraphs[0]
        foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.add_page_field(foot)
        self.setup_styles()

    def add_page_field(self, paragraph):
        run = paragraph.add_run()
        begin = OxmlElement("w:fldChar"); begin.set(qn("w:fldCharType"), "begin")
        instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = " PAGE "
        end = OxmlElement("w:fldChar"); end.set(qn("w:fldCharType"), "end")
        run._r.extend([begin, instr, end])
        set_run_font(run, size=14)

    def setup_styles(self):
        for name in ("Normal", "Heading 1", "Heading 2", "Heading 3"):
            st = self.doc.styles[name]
            st.font.name = "Times New Roman"
            st.font.size = Pt(14)
            st.font.color.rgb = RGBColor(0, 0, 0)
            st.font.bold = name != "Normal"
            st.font.all_caps = False
            pf = st.paragraph_format
            pf.line_spacing = 1.5
            pf.space_before = Pt(0)
            pf.space_after = Pt(0)
            pf.first_line_indent = Cm(1.25)
        self.doc.styles["Normal"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        for name in ("Heading 1", "Heading 2", "Heading 3"):
            st = self.doc.styles[name]
            st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
            st.paragraph_format.keep_with_next = True
            st.paragraph_format.space_before = Pt(8)
            st.paragraph_format.space_after = Pt(6)
            st.paragraph_format.page_break_before = False
            p_pr = st.element.get_or_add_pPr()
            for pb in p_pr.findall(qn("w:pageBreakBefore")):
                p_pr.remove(pb)
        self.doc.styles["Heading 1"].paragraph_format.page_break_before = True
        for name, size in (("ReportTable", 14), ("ReportCode", 10), ("TOC 1", 14), ("TOC 2", 14)):
            if name in self.doc.styles:
                st = self.doc.styles[name]
            else:
                st = self.doc.styles.add_style(name, 1)
            st.font.name = "Times New Roman"
            st.font.size = Pt(size)
            st.font.color.rgb = RGBColor(0, 0, 0)
            st.paragraph_format.line_spacing = 1.0 if name.startswith("TOC") else 1
            st.paragraph_format.space_after = Pt(0)
            st.paragraph_format.first_line_indent = Cm(0)
            st.paragraph_format.left_indent = Cm(0)
            st.paragraph_format.right_indent = Cm(0)
        code = self.doc.styles["ReportCode"]
        code.font.name = "Courier New"
        code.font.size = Pt(10)
        for key in ("ascii", "hAnsi", "eastAsia", "cs"):
            code.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:" + key), "Courier New")
        rpr = code.element.get_or_add_rPr()
        for tag in ("w:sz", "w:szCs"):
            node = rpr.find(qn(tag))
            if node is None:
                node = OxmlElement(tag)
                rpr.append(node)
            node.set(qn("w:val"), "20")

    def fill_title(self):
        replacements = {
            "кАФЕДРА ": "КАФЕДРА ",
            "нАЗВАНИЕ": "№ 42",
            "Название работы (без кавычек)": "Автоматизированная информационная система учета платежей",
            "Название дисциплины (без кавычек)": "Методы и средства проектирования информационных систем и технологий",
        }
        for node in self.doc.element.xpath(".//w:t"):
            if node.text:
                for old, new in replacements.items():
                    if old in node.text:
                        node.text = node.text.replace(old, new)

        def slot(cell, value):
            p = cell.paragraphs[0]
            if p.runs:
                p.runs[0].text = value
                for run in p.runs[1:]:
                    run.text = ""
            else:
                p.add_run(value)

        slot(self.doc.tables[0].cell(0, 0), "доцент, к.т.н.")
        slot(self.doc.tables[0].cell(0, 4), "А.В. Бржезовский")
        slot(self.doc.tables[2].cell(0, 1), "4321")
        slot(self.doc.tables[2].cell(0, 5), "И.А. Лаврешин")
        shade_clear(self.doc)
        for p in self.doc.paragraphs:
            for run in p.runs:
                if run.text == "__":
                    run.text = "26"

    def p(self, text, *, center=False, indent=True, bold=False, size=14, font="Times New Roman", space_before=0):
        para = self.doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.JUSTIFY
        para.paragraph_format.first_line_indent = Cm(0 if center or not indent else 1.25)
        para.paragraph_format.line_spacing = 1.5 if font == "Times New Roman" and size >= 14 else 1
        para.paragraph_format.space_before = Pt(space_before)
        run = para.add_run(text)
        set_run_font(run, font, size, bold)
        return para

    def h1(self, text):
        para = self.doc.add_heading(text, level=1)
        for run in para.runs:
            set_run_font(run, size=14, bold=True)
        return para

    def h2(self, text):
        para = self.doc.add_heading(text, level=2)
        for run in para.runs:
            set_run_font(run, size=14, bold=True)
        return para

    def uc_title(self, text):
        """Подзаголовок UC без стиля Heading 3 (в шаблоне у H3 стоял разрыв страницы)."""
        para = self.p(text, bold=True, indent=True, space_before=6)
        para.paragraph_format.keep_with_next = True
        para.paragraph_format.space_after = Pt(0)
        return para

    def shot(self, filename, title, width=16.5):
        path = SHOT / filename
        if path.exists():
            self.figure(path, title, width=width)

    def code_file(self, path, limit_lines=None):
        raw = Path(path).read_bytes()
        text = None
        for enc in ("utf-8-sig", "utf-8", "cp866", "cp1251"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            text = raw.decode("utf-8", errors="replace")
        if limit_lines:
            lines = text.splitlines()
            if len(lines) > limit_lines:
                text = "\n".join(lines[:limit_lines])
        self.code(text)

    def caption_table(self, title):
        self.table_no += 1
        para = self.doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.LEFT
        para.paragraph_format.first_line_indent = Cm(0)
        para.paragraph_format.line_spacing = 1.5
        para.paragraph_format.space_before = Pt(8)
        para.paragraph_format.space_after = Pt(4)
        para.paragraph_format.keep_with_next = True
        run = para.add_run(f"Таблица {self.table_no} — {title}")
        set_run_font(run, size=14, bold=False)
        return para

    def caption_figure(self, title):
        self.figure_no += 1
        self.p(f"Рисунок {self.figure_no} — {title}", center=True, indent=False)

    def figure(self, path, title, width=16.5, own_page=False):
        if own_page:
            self.doc.add_page_break()
        para = self.doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.first_line_indent = Cm(0)
        para.paragraph_format.keep_with_next = True
        para.paragraph_format.line_spacing = 1
        run = para.add_run()
        run.add_picture(str(path), width=Cm(width))
        self.caption_figure(title)

    def table(self, title, headers, rows, widths=None):
        defaults = {2: (4.6, 11.9), 3: (4.5, 5.7, 6.3), 4: (2.3, 5.0, 5.4, 3.8)}
        widths = list(widths or defaults.get(len(headers), defaults[2]))
        if abs(sum(widths) - 16.5) > 0.06:
            scale = 16.5 / sum(widths)
            widths = [round(w * scale, 2) for w in widths]

        self.caption_table(title)
        tbl = self.doc.add_table(rows=1, cols=len(headers))
        tbl.style = "Table Grid"
        tbl.autofit = False
        for col, w in zip(tbl.columns, widths):
            col.width = Cm(w)
        for cell, value in zip(tbl.rows[0].cells, headers):
            self._fill_table_cell(cell, value, bold=True)
        trpr = tbl.rows[0]._tr.get_or_add_trPr()
        header = OxmlElement("w:tblHeader")
        header.set(qn("w:val"), "true")
        trpr.append(header)
        for row in rows:
            cells = tbl.add_row().cells
            for cell, value in zip(cells, row):
                self._fill_table_cell(cell, value, bold=False)
        for row in tbl.rows:
            pr = row._tr.get_or_add_trPr()
            pr.append(OxmlElement("w:cantSplit"))
            for cell, w in zip(row.cells, widths):
                cell.width = Cm(w)

    def _fill_table_cell(self, cell, value, *, bold):
        cell.text = ""
        para = cell.paragraphs[0]
        para.style = self.doc.styles["ReportTable"]
        para.alignment = WD_ALIGN_PARAGRAPH.LEFT
        para.paragraph_format.first_line_indent = Cm(0)
        para.paragraph_format.line_spacing = 1.15
        para.paragraph_format.space_before = Pt(2)
        para.paragraph_format.space_after = Pt(2)
        text = str(value).replace("_", "_\u200b").replace("/", "/\u200b")
        run = para.add_run(text)
        set_run_font(run, size=14, bold=bold)
        tc = cell._tc
        tcPr = tc.get_or_add_tcPr()
        vAlign = OxmlElement("w:vAlign")
        vAlign.set(qn("w:val"), "center")
        tcPr.append(vAlign)

    def code(self, text):
        import re
        import textwrap

        for line in text.strip("\n").splitlines():
            line = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", line).replace("\t", "    ")
            indent = len(line) - len(line.lstrip(" "))
            chunks = textwrap.wrap(
                line,
                width=66,
                subsequent_indent=(" " * indent) + "    ",
                break_long_words=True,
                break_on_hyphens=False,
            ) or [""]
            for chunk in chunks:
                para = self.doc.add_paragraph()
                para.style = self.doc.styles["ReportCode"]
                para.alignment = WD_ALIGN_PARAGRAPH.LEFT
                para.paragraph_format.first_line_indent = Cm(0)
                para.paragraph_format.left_indent = Cm(0)
                para.paragraph_format.right_indent = Cm(0)
                para.paragraph_format.line_spacing = 1
                run = para.add_run(chunk if chunk else " ")
                set_run_font(run, "Courier New", 10)

    def toc(self):
        self.p("СОДЕРЖАНИЕ", center=True, indent=False, bold=True, space_before=0)
        para = self.doc.add_paragraph()
        para.paragraph_format.first_line_indent = Cm(0)
        para.paragraph_format.line_spacing = 1.5
        para.paragraph_format.space_after = Pt(6)
        para.paragraph_format.line_spacing = 1.0
        field(para, r' TOC \o "1-2" \h \z \u ')

    def build(self):
        self.toc()
        self.h1("ВВЕДЕНИЕ")
        self.p("Курсовая работа выполнена по дисциплине «Методы и средства проектирования информационных систем и технологий». В записке описаны предметная область, модель данных, реализация в PostgreSQL, серверная часть, интерфейс пользователя и результаты проверки — по структуре, принятой в ГУАП [1].")
        self.p(
            "Предметная область и варианты использования UC-1–UC-6 определены в лабораторных работах по дисциплине «Разработка и анализ требований» "
            "(вариант 9 — информационная система учёта платежей) [2], [3]. Методы проектирования баз данных из лабораторного цикла МиСП "
            "(нормализация, ограничения, хранимые процедуры, триггеры, индексы, репликация) применены к сущностям ИСУП [4]."
        )
        self.p(
            "В организации без единой ИС учёт платежей часто ведётся в разрозненных таблицах: бухгалтерия регистрирует документ, "
            "руководитель согласует по почте, казначей отправляет реестр отдельным файлом, сверка с банком выполняется вручную. "
            "Это повышает риск повторной оплаты одного основания и задержки актуального статуса. Разрабатываемая система объединяет "
            "статусы и справочники в PostgreSQL и предоставляет ролевой веб-интерфейс."
        )
        self.p("Цель — спроектировать и реализовать автоматизированную информационную систему учёта платежей: справочники, статусы, согласование, реестр, сверка и отчёт ДДС хранятся в одной базе PostgreSQL; целостность обеспечивают ограничения СУБД и серверные процедуры.")
        self.p("Задачи работы: зафиксировать требования; построить концептуальную и физическую модели; внедрить процедуры, триггеры, индексы и репликацию; создать интерфейс с разграничением ролей; описать порядок работы и проверить контрольные примеры.")
        self.p("Пояснительная записка оформлена по ГОСТ 2.105-2019 и ГОСТ 7.32-2017 и содержит шесть разделов, заключение, список источников и приложения [5], [6].")

        self.h1("1 Описание предметной области")
        self.h2("1.1 Концепция и границы")
        self.p("Организация ведёт входящие и исходящие платежи. Каждый документ имеет контрагента, основание, сумму, статью движения денежных средств, центр финансовой ответственности и статус. Согласование выполняется по маршруту и лимиту. Казначей включает в реестр только платежи «к оплате». Исполнение подтверждается банковской выпиской. Отчёт ДДС строится по отправленным и исполненным платежам.")
        self.p("В систему входят справочники, регистрация платежа, согласование, реестр, фиксация передачи в банк (без подключения реального API), сверка, отчёт ДДС, роли и журнал аудита. За рамками остаются кабинет контрагента, эквайринг, учёт в бухгалтерии организации и юридически значимый ЭДО.")
        self.h2("1.2 Заинтересованные лица и бизнес-требования")
        self.table(
            "Заинтересованные лица и пользователи",
            ["Роль", "Потребность", "Ограничение"],
            [
                ["Руководитель", "Единый статус платежей и сводка ДДС", "Не подменяет операционные роли"],
                ["Бухгалтер по расчётам", "Регистрация и сверка", "Не утверждает платёж и не отправляет реестр"],
                ["Согласующий руководитель", "Очередь и решение по лимиту", "Не ведёт справочники"],
                ["Казначей", "Реестр к оплате", "Не создаёт платёж"],
                ["Главный бухгалтер", "Контроль расхождений сверки", "Не начинает сверку вместо бухгалтера без необходимости"],
                ["Финансист", "Отчёт ДДС за период", "Не меняет статусы оплаты"],
                ["Администратор", "Справочники, роли, аудит", "Не согласовывает платежи"],
            ],
        )
        self.p("БЦ-1: оформление исходящего платежа от регистрации до статуса «к оплате» — не более 15 минут в 80 % случаев за три месяца. БЦ-2: повторная оплата одного основания — не более одного подтверждённого инцидента в месяц. БЦ-3: доля платежей без актуального статуса на конец дня — не более 5 %. Краткий учебный прогон эти долгосрочные пороги не доказывает; он проверяет правила, без которых пороги нельзя измерить.")
        self.h2("1.3 Основные функции и жизненный цикл платежа")
        self.p(
            "Документ проходит цепочку статусов: черновик — на согласовании — к оплате — отправлен — исполнен; отдельно предусмотрен статус «отклонён». "
            "Переходы выполняются только регламентированными операциями: регистрация и отправка на согласование (бухгалтер), решения маршрута (согласующий), "
            "включение в реестр (казначей), сопоставление с выпиской (бухгалтер и главный бухгалтер). Отчёт ДДС строится по документам в статусах «отправлен» и «исполнен»."
        )
        self.p(
            "Банк в модели — внешняя система: фиксируется номер реестра и статус отправки, загружается выписка для сверки. "
            "Обмен с реальным банковским API и формирование бухгалтерских проводок в данной работе не реализуются."
        )
        self.table(
            "Статусы платежа и ответственные роли",
            ["Статус", "Смысл", "Кто меняет"],
            [
                ["черновик", "Реквизиты сохранены без маршрута", "Бухгалтер"],
                ["на согласовании", "Создана задача approval_task", "Бухгалтер (ввод), согласующий (решение)"],
                ["к оплате", "Маршрут завершён утверждением", "Согласующий"],
                ["отправлен", "Включён в реестр, передан в банк (учётно)", "Казначей"],
                ["исполнен", "Подтверждён выпиской", "Бухгалтер / главбух при сверке"],
                ["отклонён", "Документ остановлен", "Согласующий"],
            ],
        )
        self.h1("2 Требования к системе")
        self.h2("2.1 Спецификация вариантов использования")
        self.p(
            "Ниже сохранены идентификаторы UC-1–UC-6 из лабораторных работ по РиАТ (вариант 9). "
            "Общее для изменяющих операций: пользователь аутентифицирован; роль проверяется до вызова процедуры; при ошибке транзакция откатывается целиком."
        )
        self.uc_title("UC-1 Зарегистрировать платёж")
        self.p(
            "Актор — бухгалтер по расчётам. Предусловия: учётная запись активна; контрагент, статья ДДС и ЦФО существуют и действуют. "
            "Основной поток: указать направление (входящий/исходящий), контрагента, текстовое основание (номер счёта, договора), сумму, аналитику ДДС и ЦФО, "
            "срок исполнения, имя файла вложения; подтвердить перевод в согласование. Постусловие: создан платёж с номером PL-…, статус «на согласовании», "
            "сформирована первая задача маршрута по сумме. Альтернатива: сохранить черновик без задачи. "
            "Отказы: пустое основание или нулевая сумма; отсутствует статья ДДС при отправке; нет имени вложения; "
            "пара «основание + сумма» уже занята действующим документом; роль не бухгалтер."
        )
        self.uc_title("UC-2 Согласовать платёж")
        self.p(
            "Актор — согласующий руководитель. Предусловие: в approval_task есть задача со статусом pending. "
            "Поток: открыть очередь, выбрать платёж, утвердить или отклонить; при отклонении комментарий обязателен. "
            "Если сумма превышает лимит уровня маршрута, задача передаётся на следующий уровень (эскалация) без перевода платежа в «к оплате». "
            "После утверждения на последнем требуемом уровне статус платежа — «к оплате». Отказы: решение без комментария при отклонении; платёж не на согласовании."
        )
        self.uc_title("UC-3 Сформировать реестр и отметить передачу в банк")
        self.p(
            "Актор — казначей. Предусловие: есть один или несколько платежей «к оплате». Поток: отметить документы, сформировать реестр RG-…, "
            "подтвердить отправку. Постусловие: строки registry_line связаны с платежами; платежи переведены в «отправлен». "
            "Отказ: в список попал платёж в ином статусе (в том числе «на согласовании») — процедура create_and_send_registry завершается ошибкой."
        )
        self.uc_title("UC-4 Сверить платёж с выпиской")
        self.p(
            "Акторы — бухгалтер (первичное сопоставление) и главный бухгалтер (решение при расхождении). "
            "Предусловие: загружена bank_statement и строки statement_line; платёж «отправлен» или «исполнен». "
            "Поток: выбрать строку выписки и платёж; при равенстве сумм зафиксировать совпадение; при различии — статус mismatch до решения главбуха с комментарием. "
            "Постусловие: запись matching; при принятии расхождения платёж может перейти в «исполнен». "
            "Отказ: попытка закрыть расхождение без полномочий или без комментария."
        )
        self.uc_title("UC-5 Сформировать отчёт ДДС")
        self.p(
            "Актор — финансист (доступ также у главного бухгалтера и администратора для анализа). "
            "Поток: задать период по полю due_date платежа, выполнить отчёт. "
            "Постусловие: таблица с группировкой по коду статьи ДДС, ЦФО, направлению in/out, количеству и сумме. "
            "В отчёт не попадают черновики и документы без фактического движения денег."
        )
        self.uc_title("UC-6 Вести справочники")
        self.p(
            "Актор — администратор. Поток: создать контрагента с ИНН, наименованием, реквизитами счёта; при необходимости деактивировать запись. "
            "Постусловие: изменения в counterparty; событие в audit_log. Отказ: повтор ИНН (ограничение UNIQUE); удаление контрагента, на которого ссылаются платежи — запрещено, используется is_active=false."
        )
        self.h2("2.2 Общие (вспомогательные) требования")
        self.table(
            "Нефункциональные требования прототипа",
            ["Код", "Требование"],
            [
                ["SS-01", "Русскоязычный интерфейс; поля форм подписаны; ошибки показываются текстом, а не кодом HTTP."],
                ["SS-02", "Пароль хранится как bcrypt-хеш; в клиент не передаётся строка подключения к БД."],
                ["SS-03", "Проверка роли на сервере Node.js и повторно в процедуре PostgreSQL."],
                ["SS-04", "Операции изменения выполняются в одной транзакции хранимой функции."],
                ["SS-05", "Развёртывание: PostgreSQL 18, скрипты sql/01–04, запуск Запустить_курсовую.cmd."],
                ["SS-06", "Логическая репликация справочников — отдельные скрипты 05–07 на локальном кластере."],
            ],
        )

        self.h1("3 Концептуальная модель базы данных")
        self.h2("3.1 Сущности и связи")
        self.p(
            "Концептуальная модель описывает учёт платежей организации. Центральная сущность — платёж; он ссылается на контрагента, "
            "договор (опционально), статью движения денежных средств и центр финансовой ответственности. "
            "Отдельно моделируются маршрут согласования (approval_route, approval_level), задачи согласования, реестр к оплате, "
            "банковская выписка и сопоставление строк выписки с платежами. Пользователи и роли задают разграничение доступа; "
            "журнал аудита фиксирует изменения справочников и ключевые события приложения."
        )
        self.figure(FIG / "concept_er.png", "Концептуальная ER-модель ИСУП")
        self.p(
            "Связь «маршрут — уровни» и «реестр — платежи» разрешена сущностями-связками (approval_level, registry_line), "
            "что соответствует нормальной форме и исключает дублирование лимитов в каждом платеже."
        )
        self.h2("3.2 Нормализация и словарь данных")
        self.p(
            "Модель приведена к 3НФ: реквизиты контрагента хранятся один раз; в платеже — только внешний ключ counterparty_id [7]. "
            "Решение по согласованию относится к approval_task, а не к избыточным полям в payment. "
            "Сумма в строке реестра дублируется намеренно как снимок на момент включения и контролируется триггером registry_line_guard."
        )
        self.table(
            "Основные сущности словаря данных",
            ["Сущность", "Идентификатор", "Атрибуты и связи"],
            [
                ["Контрагент", "id, ИНН (уник.)", "наименование, р/с, БИК, is_active"],
                ["Договор", "id", "counterparty_id, номер, дата"],
                ["Статья ДДС", "id, code", "наименование, признак активности"],
                ["ЦФО", "id, code", "наименование подразделения"],
                ["Платёж", "id, number PL-…", "basis, amount, status, due_date, direction, FK на аналитику"],
                ["Вложение", "id", "payment_id, file_name, doc_type"],
                ["Задача согласования", "id", "payment_id, level_id, status, comment"],
                ["Маршрут / уровень", "id", "min/max сумма, limit_amount, role_code"],
                ["Реестр", "id, RG-…", "дата, статус sent"],
                ["Строка выписки", "id", "statement_id, amount, purpose, operation_date"],
                ["Сопоставление", "id", "statement_line_id, payment_id, difference, status"],
                ["Пользователь", "id, login", "full_name, password_hash, роли через user_role"],
            ],
        )

        self.h1("4 Физическая модель базы данных")
        self.h2("4.1 Отображение модели в PostgreSQL")
        self.p(
            "Физическая схема isup содержит 20 таблиц (см. sql/01_schema.sql). Суррогатные первичные ключи serial/identity; "
            "деловые номера PL-… и RG-… выдаются через doc_counter. Расширение pgcrypto подключается для authenticate и хеша пароля [8], [9]."
        )
        self.p(
            "Физическая модель размещена на рисунках 2 и 3: документы с согласованием и блок реестра / банка / доступа. "
            "Полный перечень полей — в таблице состава схемы и в приложении А."
        )
        self.figure(FIG / "physical_core.png", "Физическая ER-модель. Документы и согласование")
        self.figure(FIG / "physical_bank.png", "Физическая ER-модель. Реестр, банк и доступ")
        self.table(
            "Состав таблиц схемы isup",
            ["Группа", "Таблицы"],
            [
                ["Безопасность", "role, app_user, user_role"],
                ["Справочники", "counterparty, contract, cashflow_item, cfo, approval_limit"],
                ["Документы", "payment, attachment, approval_route, approval_level, approval_task"],
                ["Реестр", "registry, registry_line"],
                ["Банк", "bank_statement, statement_line, matching"],
                ["Служебные", "audit_log, doc_counter"],
            ],
        )
        self.h2("4.2 Целостность, процедуры, триггеры и индексы")
        self.table(
            "Серверные механизмы целостности",
            ["Механизм", "Назначение"],
            [
                ("register_payment", "UC-1: проверка реквизитов, дубликата основания, создание задачи маршрута"),
                ("decide_payment", "UC-2: утверждение, отклонение, эскалация по лимиту уровня"),
                ("create_and_send_registry", "UC-3: только статус to_pay, формирование RG-…"),
                ("match_statement_line", "UC-4: exact / mismatch / accepted_diff"),
                ("dds_report", "UC-5: агрегация sent и executed по периоду"),
                ("deactivate_counterparty", "UC-6: деактивация вместо DELETE"),
                ("payment_touch", "Запрет отката sent/executed в черновик"),
                ("registry_line_guard", "Сумма и статус строки реестра"),
                ("audit_counterparty", "Журнал изменений справочника"),
            ],
            widths=(6.8, 9.7),
        )
        self.p(
            "Частичный уникальный индекс payment_basis_amount_active не допускает вторую действующую пару (основание, сумма). "
            "CHECK-ограничения задают допустимые status, direction, положительную amount. Индексы payment_status_idx, "
            "payment_due_idx и др. созданы в sql/04_indexes.sql."
        )
        self.table(
            "Сравнение планов запроса до и после индекса payment_status_idx",
            ["Этап", "План", "Время, мс"],
            [
                ["До индекса, 20 005 строк, status = approval", "Seq Scan по payment", "1,962"],
                ["После CREATE INDEX payment_status_idx", "Index Scan по payment_status_idx", "0,056"],
            ],
            widths=(7.3, 5.9, 3.3),
        )
        self.p(
            "Замер выполнен скриптом sql/07_index_measure.sql на учебной выборке; протокол EXPLAIN сохранён в evidence/index-explain.txt. "
            "На малом демонстрационном наборе Seq Scan допустим; вывод о пользе индекса опирается на план и время на расширенной выборке."
        )
        self.h2("4.3 Репликация")
        self.p(
            "Публикация office распространяет counterparty, cashflow_item, cfo в базу isup_replica (скрипты sql/05–06). "
            "Для approval_limit реализована схема слияния при расхождении версий (office.check_limit_conflict и office.resolve_limit_conflict). "
            "Репликация проверена на одном кластере PostgreSQL с двумя базами [10]."
        )
        self.table(
            "Проверка логической репликации справочников",
            ["Действие", "Ожидание", "Результат"],
            [
                ["UPDATE контрагента ИНН 7817000111 на издателе", "То же наименование на подписчике", "ООО «Реплика-Тест» обновлён"],
                ["INSERT статьи ДДС на издателе", "Строка на подписчике", "Получена без ручного копирования"],
                ["Конфликт approval_limit", "Фиксация и resolve", "merge-resolved.txt в evidence"],
            ],
            widths=(5.0, 5.5, 6.0),
        )

        self.h1("5 Реализация прототипа")
        self.h2("5.1 Архитектура и модули")
        self.p(
            "Трёхзвенная схема: браузер (HTML/CSS/JS), сервер приложения Node.js 24 + Express, СУБД PostgreSQL 18. "
            "Граница доверия проходит по HTTP API: клиент не имеет прямого доступа к таблицам. Сессия пользователя — "
            "cookie isup_session, соответствие token → app_user хранится в памяти процесса server.js."
        )
        self.figure(FIG / "architecture.png", "Архитектура прототипа")
        self.table(
            "Модули программной реализации",
            ["Модуль", "Назначение"],
            [
                ["app/public/app.js", "Экраны по ролям, вызовы fetch к API, отображение справочников и документов"],
                ["app/public/styles.css", "Оформление интерфейса"],
                ["app/server.js", "Маршруты REST, проверка сессии, пул pg, вызов isup.*"],
                ["sql/01_schema.sql", "DDL таблиц и ограничений"],
                ["sql/02_routines.sql", "Функции UC, триггеры, authenticate"],
                ["sql/03_seed.sql", "Начальное наполнение учебной базы"],
                ["install_db.ps1", "Инициализация кластера и прогон скриптов"],
            ],
        )
        self.h2("5.2 Обмен данными и коды ответов")
        self.table(
            "Основные конечные точки API",
            ["Метод и путь", "Назначение"],
            [
                ["POST /api/login", "Аутентификация, установка cookie"],
                ["GET /api/bootstrap", "Справочники, платежи, задачи, выписка для UI"],
                ["POST /api/payments", "UC-1 register_payment"],
                ["POST /api/tasks/:id/decide", "UC-2 decide_payment"],
                ["POST /api/registry/send", "UC-3 create_and_send_registry"],
                ["POST /api/match", "UC-4 match_statement_line"],
                ["GET /api/report/dds", "UC-5 dds_report"],
                ["POST /api/counterparties", "UC-6 создание контрагента"],
            ],
        )
        self.p(
            "Успешная операция возвращает JSON с полем ok: true. Ошибки: 401 — нет сессии; 403 — роль не подходит; "
            "400/409 — нарушение бизнес-правила (текст в message из RAISE EXCEPTION PostgreSQL). "
            "После успешной команды клиент вызывает /api/bootstrap и перерисовывает экран — так достигается единый статус на всех рабочих местах."
        )

        self.h1("6 Описание интерфейса пользователя")
        self.h2("6.1 Формы и граф переходов")
        self.p(
            "Интерфейс построен как одностраничное приложение: после входа отображается боковое меню, зависящее от ролей учётной записи. "
            "Общие элементы — заголовок с ФИО, кнопка выхода и переключатель учётных записей для проверки рабочих мест разных ролей."
        )
        self.figure(FIG / "screen_graph.png", "Граф переходов экранных форм")
        self.p(
            "Цветовые метки статусов (черновик, на согласовании, к оплате и т.д.) одинаковы на всех экранах и соответствуют полю payment.status в базе."
        )
        self.h2("6.2 Руководство пользователя по ролям")
        self.p(
            "Запуск системы: выполнить Запустить_курсовую.cmd в корне поставки; открыть http://127.0.0.1:4319. "
            "Учётные записи перечислены в файле Справка_для_защиты.txt. Экраны сняты в разрешении 1920×1080."
        )
        self.shot("01-login.png", "Экран входа в ИСУП")
        self.p(
            "Бухгалтер (i.lavreshin): на обзоре видны счётчики платежей по статусам. В реестре — список документов; "
            "регистрация открывает форму UC-1; сверка — таблицу строк выписки и кнопку сопоставления с выбранным платежом."
        )
        self.shot("02-dashboard.png", "Обзор рабочего места бухгалтера")
        self.shot("02-payments.png", "Реестр платежей")
        self.shot("04-match.png", "Сверка с банковской выпиской")
        self.p(
            "Согласующий (a.approver): очередь согласования содержит сумму, уровень, лимит и кнопки «Утвердить» / «Отклонить». "
            "Для PL-246 (85 000 ₽) достаточно одного утверждения в пределах лимита первого уровня."
        )
        self.shot("05-approval.png", "Очередь согласования")
        self.p(
            "Казначей (t.treasurer): экран реестра показывает чекбоксы у платежей «к оплате», блок ранее отправленных реестров и кнопку отправки в банк."
        )
        self.shot("03-registry.png", "Формирование реестра казначеем")
        self.p(
            "Финансист (f.finance): отчёт ДДС — выбор периода и таблица группировок по статье и ЦФО с итогами поступлений и списаний."
        )
        self.shot("07-report.png", "Отчёт о движении денежных средств")
        self.p(
            "Администратор (admin): справочник контрагентов с формой ввода ИНН и кнопкой деактивации; журнал аудита доступен отдельным пунктом меню."
        )
        self.shot("06-admin.png", "Справочник контрагентов")
        self.h2("6.3 Контрольные примеры и результаты проверки")
        self.p(
            "Сквозной сценарий run_demo.mjs дополнительно создаёт платёж, проходит согласование и строит отчёт; протокол сохранён в evidence/demo-flow.json. "
            "Показатели БЦ-1–БЦ-3 за короткий период испытаний не измерялись."
        )
        self.table(
            "Контрольные примеры",
            ["Код", "Действие", "Ожидаемый результат", "Факт"],
            [
                ["TC-1.1", "Регистрация с полным набором реквизитов", "Статус «на согласовании»", "Выполнено"],
                ["TC-1.2", "Повтор основания и суммы", "Отказ", "Выполнено"],
                ["TC-1.3", "Без статьи ДДС", "Отказ", "Выполнено"],
                ["TC-2.1", "Утверждение PL-246", "«к оплате»", "Выполнено"],
                ["TC-2.2", "Отклонение без комментария", "Отказ", "Выполнено"],
                ["TC-3.1", "Реестр по утверждённым", "«отправлен»", "Выполнено"],
                ["TC-3.2", "Платёж «на согласовании» в реестре", "Отказ", "Выполнено"],
                ["TC-4.1", "Расхождение 119 500 / 120 000", "Решение главбуха", "Выполнено"],
                ["TC-6.2", "Повтор ИНН контрагента", "Отказ", "Выполнено"],
            ],
        )
        self.table(
            "Результаты автоматической проверки (app/tests/api.test.js)",
            ["Показатель", "Значение"],
            [
                ["Число тестовых сценариев", "8"],
                ["Успешно", "8"],
                ["Проверяемые UC", "UC-1 … UC-4, UC-6, отчёт ДДС"],
                ["Условие", "Чистая база после install_db.ps1, сервер на порту 4319"],
            ],
        )
        self.h1("ЗАКЛЮЧЕНИЕ")
        self.p(
            "В курсовой работе спроектирована и реализована автоматизированная информационная система учёта платежей. "
            "Исходные требования варианта 9 дисциплины «Разработка и анализ требований» уточнены и оформлены как спецификации "
            "вариантов использования UC-1–UC-6 и вспомогательных требований SS-01–SS-06. Зафиксированы границы системы: "
            "справочники, регистрация платежа, согласование по маршруту и лимиту, реестр к оплате, сверка с банковской выпиской, "
            "отчёт о движении денежных средств, роли и журнал аудита. Обмен с реальным банковским API и бухгалтерские проводки "
            "оставлены за рамками прототипа."
        )
        self.p(
            "Построена концептуальная ER-модель и словарь данных; модель приведена к третьей нормальной форме. "
            "Физическая схема isup в PostgreSQL содержит двадцать таблиц, ограничения CHECK и UNIQUE, частичный уникальный индекс "
            "по паре «основание + сумма», хранимые функции вариантов использования и триггеры, запрещающие недопустимый откат статуса "
            "и расхождение суммы строки реестра. На учебной выборке из 20 005 строк показано изменение плана запроса после создания "
            "индекса payment_status_idx: последовательный просмотр 1,962 мс, индексный доступ 0,056 мс. Логическая репликация "
            "справочников и слияние версий approval_limit проверены на двух базах одного кластера."
        )
        self.p(
            "Прототип выполнен по трёхзвенной схеме: браузерный интерфейс, сервер Node.js и Express, СУБД PostgreSQL. "
            "Клиент не обращается к таблицам напрямую; роль проверяется на сервере и повторно в процедуре базы данных. "
            "Для бухгалтера, согласующего, казначея, финансиста, главного бухгалтера и администратора подготовлены рабочие экраны. "
            "Контрольные примеры TC-1.1–TC-6.2 и восемь автоматических сценариев API завершились успешно: система принимает корректную "
            "регистрацию и согласование, отклоняет повтор основания, неполные реквизиты, включение несогласованного платежа в реестр "
            "и повтор ИНН контрагента."
        )
        self.p(
            "Поставленные задачи выполнены: требования зафиксированы, модели построены, серверная часть базы данных и ролевой "
            "интерфейс реализованы, порядок работы описан, контрольные примеры пройдены. Учебный прогон подтверждает соблюдение "
            "правил целостности, но не измеряет долгосрочные бизнес-цели БЦ-1–БЦ-3. Дальнейшее развитие может включать обмен "
            "с банковским API, печатные формы реестра и выписки, а также развёртывание репликации между независимыми узлами."
        )

        self.h1("СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ")
        sources = [
            "Методы и средства проектирования информационных систем и технологий. Требования к содержанию пояснительной записки к курсовому проекту (работе). Санкт-Петербург: ГУАП, 2024. 4 с.",
            "Лаврешин И.А. Разработка и анализ требований: отчёты по лабораторным работам № 1–8. Вариант 9. Информационная система учёта платежей. Санкт-Петербург: ГУАП, 2026.",
            "Богословская Н.В., Бржезовский А.В., Семененко Т.В. Разработка и анализ требований: средства прототипирования: учебно-методическое пособие. Санкт-Петербург: ГУАП, 2022. 70 с.",
            "Лаврешин И.А. Методы и средства проектирования информационных систем и технологий: отчёты по лабораторным работам № 1–4. Санкт-Петербург: ГУАП, 2026.",
            "ГОСТ 2.105-2019. Единая система конструкторской документации. Общие требования к текстовым документам. Москва: Стандартинформ, 2019.",
            "ГОСТ 7.32-2017. Система стандартов по информации, библиотечному и издательскому делу. Отчёт о научно-исследовательской работе. Структура и правила оформления. Москва: Стандартинформ, 2017.",
            "Богословская Н.В., Бржезовский А.В. Системы баз данных. Часть 1: учебное пособие. Санкт-Петербург: ГУАП, 2021. 83 с.",
            "Богословская Н.В., Бржезовский А.В. Системы баз данных. Часть 2: учебно-методическое пособие. Санкт-Петербург: ГУАП, 2024. 35 с.",
            "PostgreSQL 18 Documentation: [сайт]. URL: https://www.postgresql.org/docs/18/ (дата обращения: 23.12.2026).",
            "Богословская Н.В., Бржезовский А.В. Системы баз данных: репликация: учебно-методическое пособие. Санкт-Петербург: ГУАП, 2025. 44 с.",
        ]
        for i, src in enumerate(sources, start=1):
            para = self.p(f"{i}. {src}", indent=False)
            para.paragraph_format.left_indent = Cm(1.25)
            para.paragraph_format.first_line_indent = Cm(-1.25)

        self.h1("ПРИЛОЖЕНИЕ А")
        self.p("Скрипты создания объектов базы данных", center=True, indent=False, bold=True)
        self.p("Ниже приведены скрипты схемы, хранимых функций, начального наполнения и индексов. Сценарии репликации размещены в каталоге sql поставки.")
        self.p("А.1 Схема isup (sql/01_schema.sql)", bold=True, indent=False)
        self.code_file(ROOT / "sql" / "01_schema.sql")
        self.p("А.2 Хранимые функции и триггеры (sql/02_routines.sql)", bold=True, indent=False)
        self.code_file(ROOT / "sql" / "02_routines.sql")
        self.p("А.3 Начальное наполнение (sql/03_seed.sql)", bold=True, indent=False)
        self.code_file(ROOT / "sql" / "03_seed.sql")
        self.p("А.4 Индексы (sql/04_indexes.sql)", bold=True, indent=False)
        self.code_file(ROOT / "sql" / "04_indexes.sql")

        self.h1("ПРИЛОЖЕНИЕ Б")
        self.p("Тексты программ", center=True, indent=False, bold=True)
        self.p("Б.1 Сервер приложения (app/server.js)", bold=True, indent=False)
        self.code_file(ROOT / "app" / "server.js")
        self.p("Б.2 Клиентский интерфейс (app/public/app.js)", bold=True, indent=False)
        self.code_file(ROOT / "app" / "public" / "app.js")

        update = OxmlElement("w:updateFields")
        update.set(qn("w:val"), "true")
        self.doc.settings.element.append(update)
        self.doc.save(OUT)
        print(OUT)


if __name__ == "__main__":
    Report().build()
