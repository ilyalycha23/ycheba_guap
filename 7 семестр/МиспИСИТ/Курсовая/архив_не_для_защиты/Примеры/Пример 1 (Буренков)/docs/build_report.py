"""Build the compact coursework report from retained official title and project sources.

Run with Python containing python-docx, lxml and Pillow; then render_word.ps1 -Update.
Only writes docs/** and the final DOCX at project root.
"""
from pathlib import Path
import hashlib
from datetime import datetime, timezone, timedelta
import json
import re
import textwrap
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION_START
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from report_diagrams import make_diagrams

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
OUTPUT = ROOT / 'ПЗ_Буренков_АИС_железной_дороги_обновлено.docx'


def load_json(name):
    path = ROOT / 'evidence' / name
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else None


def field(paragraph, instruction):
    run = paragraph.add_run()
    begin = OxmlElement('w:fldChar'); begin.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText'); instr.set(qn('xml:space'), 'preserve'); instr.text = instruction
    end = OxmlElement('w:fldChar'); end.set(qn('w:fldCharType'), 'end')
    run._r.extend([begin, instr, end])


def style_font(style, size=14):
    style.font.name = 'Times New Roman'; style.font.size = Pt(size)
    style.font.color.rgb = RGBColor(0, 0, 0)
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for key in ('ascii', 'hAnsi', 'eastAsia', 'cs'): fonts.set(qn('w:' + key), 'Times New Roman')
    for key in list(fonts.attrib):
        if 'Theme' in key: del fonts.attrib[key]


class Report:
    def __init__(self):
        template = DOCS / 'templates' / 'official_coursework.docx'
        if not template.exists():
            from prepare_template import prepare
            template = prepare()
        self.doc = Document(template)
        self.figures = make_diagrams(DOCS / 'figures')
        self.table_no = 0
        self.figure_no = 0
        self.fill_title()
        sec = self.doc.add_section(WD_SECTION_START.NEW_PAGE)
        sec.page_width, sec.page_height = Cm(21), Cm(29.7)
        sec.left_margin, sec.right_margin = Cm(3), Cm(1.5)
        sec.top_margin, sec.bottom_margin = Cm(2), Cm(2)
        sec.header_distance = sec.footer_distance = Cm(1)
        sec.different_first_page_header_footer = False
        sec.footer.is_linked_to_previous = False
        for el in sec._sectPr.findall(qn('w:pgNumType')): sec._sectPr.remove(el)
        foot = sec.footer.paragraphs[0]; foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
        field(foot, ' PAGE ')
        for name in ('Normal', 'Heading 1', 'Heading 2', 'Heading 3', 'Caption'):
            style = self.doc.styles[name]; style_font(style)
            pf = style.paragraph_format
            pf.line_spacing = 1.5; pf.space_before = Pt(0); pf.space_after = Pt(0)
            pf.first_line_indent = Cm(1.25)
            pf.widow_control = True
        self.doc.styles['Normal'].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        for name in ('Heading 1', 'Heading 2', 'Heading 3'):
            st = self.doc.styles[name]; st.font.bold = True
            st.font.all_caps = False
            st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
            st.paragraph_format.keep_with_next = True
            st.paragraph_format.space_before = Pt(8); st.paragraph_format.space_after = Pt(6)
            st.paragraph_format.page_break_before = name == 'Heading 1'
        self.doc.styles['Heading 1'].paragraph_format.page_break_before = True
        for name, size in (('ReportTable', 12), ('ReportCode', 10), ('TOC 1', 14), ('TOC 2', 14)):
            st = self.doc.styles.add_style(name, 1) if name not in self.doc.styles else self.doc.styles[name]
            style_font(st, size); st.paragraph_format.line_spacing = 1
            st.paragraph_format.space_after = Pt(0); st.paragraph_format.first_line_indent = Cm(0)
        self.doc.styles['ReportCode'].paragraph_format.keep_with_next = False
        self.doc.styles['ReportCode'].paragraph_format.keep_together = False
        self.doc.styles['ReportCode'].paragraph_format.widow_control = False
        code = self.doc.styles['ReportCode']
        code.font.name = 'Courier New'
        for key in ('ascii', 'hAnsi', 'eastAsia', 'cs'):
            code.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:' + key), 'Courier New')

    def fill_title(self):
        # Replace text nodes in place: retained run/paragraph properties stay intact.
        replacements = {
            'кАФЕДРА ': 'КАФЕДРА ', 'нАЗВАНИЕ': '42',
            'Название работы (без кавычек)': 'Автоматизированная информационная система железной дороги',
            'Название дисциплины (без кавычек)': 'Методы и средства проектирования информационных систем и технологий',
        }
        for node in self.doc.element.xpath('.//w:t'):
            for old, new in replacements.items():
                if old in node.text: node.text = node.text.replace(old, new)
        def slot(cell, value):
            p = cell.paragraphs[0]
            if p.runs:
                p.runs[0].text = value
                for run in p.runs[1:]: run.text = ''
            else: p.add_run(value)
        slot(self.doc.tables[0].cell(0, 0), 'доцент, к.т.н.')
        slot(self.doc.tables[0].cell(0, 4), 'А.В. Бржезовский')
        slot(self.doc.tables[2].cell(0, 1), '4321')
        slot(self.doc.tables[2].cell(0, 5), 'Г.В. Буренков')
        # Signature and grade areas intentionally remain blank on the official form.
        for table in (self.doc.tables[0], self.doc.tables[2]):
            for cell in table.rows[0].cells:
                if cell.text == 'подпись, дата': slot(cell, '')
        for node in self.doc.element.xpath('.//w:rPr/w:highlight | .//w:rPr/w:shd'):
            node.getparent().remove(node)
        p = self.doc.paragraphs[-1]
        for run in p.runs:
            if run.text == '__': run.text = '26'

    def insert_concept_er(self):
        self.figure('concept_transport', 'Рисунок 1а — Концептуальная ER-модель перевозки')
        self.figure('concept_operations', 'Рисунок 1б — Концептуальная ER-модель станционного контура')

    def insert_physical_er(self):
        for key, suffix, title in (
            ('physical_transport', 'а', 'перевозка'),
            ('physical_operations', 'б', 'билеты и работа станции'),
            ('physical_identity', 'в', 'профили и аудит'),
        ): self.figure(key, f'Рисунок 2{suffix} — Физическая ER-модель: {title}')
        self.para('Технический архив legacy_records хранится отдельно от 17 таблиц новой модели. Он содержит исходные JSON-записи и не участвует в связях действующих билетов; включение архива не увеличивает число предметных сущностей концептуальной модели.')

    def insert_live_schema(self):
        self.para('Карта действующих внешних ключей представлена на рисунке 6. Она получена запросом к pg_catalog проекта Supabase PostgreSQL, а не только из проектного DDL. На дату снимка в схеме coursework обнаружено 18 таблиц, включая технический архив, и 34 ограничения FK; повторные связи между парой таблиц отмечены числом справа. У audit и legacy_records внешних ключей нет. Концептуальные и физические ER-модели на предыдущих рисунках объясняют структуру; эта карта подтверждает фактически созданные связи.')
        self.figure(DOCS / 'figures' / 'live_schema.png', 'Рисунок 6 — Карта внешних ключей действующей базы Supabase PostgreSQL', width=16.0)

    def insert_cashier_story(self):
        self.para(f'Сквозной сценарий кассового рабочего места показан на рисунке {self.figure_no + 1}: в контексте дежурного открыто обслуживание станции, затем в контексте кассира — личная смена. Через это рабочее место выбран опубликованный рейс № 001А и свободное место, оформлена бронь на имя пассажира и проверена запись в журнале. Возврат изменил статус той же записи на «Отменена». Действия выполнены под одной учебной учётной записью с назначенными ролями; в PostgreSQL сохранены канал cashier, ссылка на смену, цена оформления и время отмены. Отдельная банковская оплата и возврат денег не выполнялись.')
        self.figure(DOCS / 'figures' / 'cashier_story.png', 'Рисунок 19 — Сквозной сценарий оформления и возврата билета в кассе', width=14.8)

    def insert_architecture(self):
        self.figure('architecture', 'Рисунок 3 — Архитектура прототипа')

    def insert_screen_graph(self):
        self.figure('screen_graph', 'Рисунок 4 — Граф экранных состояний')

    def insert_data_dictionary(self):
        self.table('Ключевые поля и связи таблиц действующей модели',
            ['Таблица', 'PK', 'FK', 'Поля и типы', 'Условия'], [
            ('profiles', 'id uuid', '—', 'email, name text NN; created_at timestamptz NN', 'ID из Auth; FK в auth.users нет'),
            ('user_roles', '(user_id uuid, role text)', 'user_id, assigned_by → profiles', 'assigned_at timestamptz NN', 'role CHECK'),
            ('stations', 'id uuid', '—', 'code, name text NN', 'code UNIQUE и CHECK формата'),
            ('routes', 'id uuid', '—', 'name text NN; created_at timestamptz NN', 'name CHECK длины'),
            ('route_stops', '(route_id uuid, position integer)', 'route_id → routes; station_id → stations', 'station_id uuid NN', '(route_id, station_id) UNIQUE; position > 0'),
            ('schemes', 'id uuid', '—', 'name text NN', 'name UNIQUE'),
            ('scheme_seats', 'id uuid', 'scheme_id → schemes', 'carriage integer NN; number, class text NN', '(scheme_id, carriage, number) UNIQUE'),
            ('trips', 'id uuid', 'route_id → routes; scheme_id → schemes; departure_station_id, arrival_station_id → stations; created_by → profiles', 'train_number, status text NN; departure_at, arrival_at timestamptz NN; stops jsonb NN; price numeric(12,2) NN', '(train_number, departure_at) UNIQUE; arrival > departure; price > 0'),
            ('seats', 'id uuid', 'trip_id → trips', 'carriage integer NN; number, class text NN', '(trip_id, carriage, number) UNIQUE; (id, trip_id) UNIQUE'),
            ('bookings', 'id uuid', 'trip_id → trips; (seat_id, trip_id) → seats; owner_id, created_by, boarded_by → profiles; shift_id → shifts', 'passenger_name, channel, status text NN; price numeric(12,2) NN; created_at, cancelled_at, boarded_at timestamptz', 'Частичный UNIQUE активного места; цена > 0; channel/shift CHECK'),
            ('service_days', 'id uuid', 'station_id → stations; opened_by → profiles', 'service_date date NN; checklist jsonb NN; opened_at timestamptz NN; closed_at timestamptz NULL', '(station_id, service_date) UNIQUE; четыре флага готовности'),
            ('shifts', 'id uuid', 'user_id → profiles; station_id → stations; service_day_id → service_days', 'role text NN; opened_at timestamptz NN; closed_at timestamptz NULL', 'Одна открытая смена на сотрудника'),
            ('drafts', 'id uuid', 'shift_id → shifts; user_id → profiles', 'content jsonb NN; status text NN; created_at timestamptz NN', 'status CHECK'),
            ('assets', 'id uuid', 'station_id → stations', 'code, name text NN; quantity integer NN', '(station_id, code) UNIQUE; quantity ≥ 0'),
            ('repairs', 'id uuid', 'asset_id, station_id → assets; station_id → stations; created_by, closed_by → profiles', 'description, status text NN; resolution text NULL; created_at, closed_at timestamptz', 'Составной FK объекта; status CHECK'),
            ('inventories', 'id uuid', 'asset_id, station_id → assets; station_id → stations; created_by → profiles', 'inventory_date date NN; expected_quantity, actual_quantity integer NN; discrepancy integer GENERATED', '(station_id, asset_id, inventory_date) UNIQUE; количества ≥ 0'),
            ('audit', 'id bigint IDENTITY', '—', 'actor_id uuid NULL; role text NULL; action, entity text NN; before_data, after_data jsonb; created_at timestamptz NN', 'Индекс по created_at; actor_id без FK'),
        ], widths=(2.4, 2.5, 4.3, 4.4, 2.9))

    def insert_sql_inventory(self):
        sql = (ROOT / 'sql/schema.sql').read_text(encoding='utf-8-sig')
        tables = re.findall(r'CREATE TABLE IF NOT EXISTS (\w+)', sql)
        funcs = re.findall(r'CREATE OR REPLACE FUNCTION coursework\.(\w+)', sql)
        procedures = re.findall(r'CREATE OR REPLACE PROCEDURE coursework\.(\w+)', sql)
        self.para(f'Основной DDL определяет {len(tables)} таблиц, {len(funcs)} функций и {len(procedures)} процедуру. Облачная инвентаризация от 09.12.2026 показывает 18 таблиц: 17 таблиц модели и legacy_records. Восстановление резервной копии в отдельную локальную БД подтвердило 18 таблиц, 42 рейса, 986 мест и 50 архивных записей; это проверка восстановления, а не тест отказоустойчивости облака.')

    def insert_sql_mechanisms(self):
        self.table('Серверные механизмы целостности', ['Механизм', 'Реализация и назначение'], [
            ('book, cancel_booking', 'Хранимые функции: проверка контекста и владения, блокировка рейс → место → билет, тариф из рейса. Один активный билет защищён bookings_active_seat.'),
            ('cancel_trip', 'Хранимая процедура: причина отмены, блокировка рейса и мест, перевод активных билетов в trip_cancelled.'),
            ('assert_context, require_shift', 'Проверяют личность, назначенную роль, открытое обслуживание и собственную смену. Контекст аудита задаётся локально на транзакцию.'),
            ('protect_trip, protect_seat', 'BEFORE-триггеры защищают структуру опубликованного рейса и его фонд мест; изменение тарифа не переписывает уже выданные билеты.'),
            ('audit_change', 'AFTER-триггеры на 15 таблицах сохраняют автора, роль и снимки до/после. Откат команды откатывает и аудит.'),
            ('Индексы', 'Частичные UNIQUE активной брони и смены; trips_public_search для поиска; bookings_owner_created для кабинета; audit_created для журнала.'),
            ('Изоляция схемы', 'RLS на таблицах; отзыв прав PUBLIC на таблицы, последовательности и подпрограммы. Прикладная схема не выставлена в клиентский Data API.'),
        ])
        ev = load_json('index-performance-local.json')
        if ev:
            self.para(f'На локальном PostgreSQL 17.11, {ev["rows"]:,} строках и одинаковом селективном запросе получены Execution Time {ev["before"]["Execution Time"]} мс до индекса и {ev["after"]["Execution Time"]} мс после. План изменился с Seq Scan + Sort на Index Scan; возвращены 83 строки. Это единичный локальный прогон, стоимость создания индекса исключена; результат не переносится на облачную задержку API.'.replace('100,000', '100 000'))
            self.para('Запрос измерения из демонстрации E; до и после индекса условия и временная таблица одинаковы:')
            source = (ROOT / 'sql/demoE.sql').read_text(encoding='utf-8-sig')
            query = re.search(r'EXPLAIN \(ANALYZE, BUFFERS, FORMAT JSON\).*?;', source, re.S).group(0)
            self.code(query)
            before, after = ev['before'], ev['after']
            scan = before['Plan']['Plans'][0]
            self.para('Выдержки полей сохранённого JSON-плана EXPLAIN (время — мс, буферы — блоки):')
            self.code(f'''ДО ИНДЕКСА
Sort: Actual Rows={before['Plan']['Actual Rows']}
  Seq Scan: Actual Rows={scan['Actual Rows']}
  Rows Removed by Filter={scan['Rows Removed by Filter']}
  Local Read Blocks={scan['Local Read Blocks']}
Planning Time={before['Planning Time']}
Execution Time={before['Execution Time']}

ПОСЛЕ ИНДЕКСА
Index Scan: {after['Plan']['Index Name']}
Actual Rows={after['Plan']['Actual Rows']}
Local Hit Blocks={after['Plan']['Local Hit Blocks']}
Local Read Blocks={after['Plan']['Local Read Blocks']}
Planning Time={after['Planning Time']}
Execution Time={after['Execution Time']}''')
        demos = load_json('sql-demos-local.json')
        if demos:
            self.para('Пример поиска доступного рейса: JOIN подставляет названия конечных станций, EXISTS / NOT EXISTS проверяет наличие незанятого места. Запрос и результат взяты из демонстрации B на локальной БД:')
            source = (ROOT / 'sql/demoB.sql').read_text(encoding='utf-8-sig')
            query = re.search(r'SELECT t\.id.*?;', source, re.S).group(0)
            self.code(query)
            demo = next(x for x in demos['demos'] if x['demo'] == 'B')
            data = demo['blocks'][0]['rows']
            self.table('Результат SQL-поиска, первые две из пяти строк', ['Рейс и маршрут', 'Отправление и тариф'], [
                (r['train_number'] + ': ' + r['departure'] + ' → ' + r['arrival'], datetime.fromisoformat(r['departure_at'].replace('Z', '+00:00')).astimezone(timezone(timedelta(hours=3))).strftime('%d.%m.%Y %H:%M') + ' МСК; ' + str(r['price']) + ' руб.') for r in data[:2]
            ])

    def insert_verification_limits(self):
        ev = load_json('legacy-import.json')
        if ev:
            total = sum(x['archive_count'] for x in ev['counts'])
            self.para(f'Протокол legacy-import.json от 09.12.2026 подтверждает архивирование {total} исходных строк: 1 рейс, 3 билета, 36 мест, 1 смена, 1 маршрут, 3 станции, 1 схема, 2 остановки, 1 ремонт и 1 обслуживание. В legacy_records сохранены исходные raw JSON; станции дополнительно нормализованы. Владельцы старых билетов не назначались предположительно. Это сохранение исторического архива, а не завершённая нормализованная миграция документов.')
        rep = load_json('replication-local.json')
        if rep:
            self.para('В протоколе replication-local.json зафиксированы два изолированных локальных кластера PostgreSQL: начальная синхронизация пустой таблицы, перенос INSERT, UPDATE и DELETE станции и состояние streaming. Начальная синхронизация непустого набора и численная задержка отдельно не измерены. Репликация из облачного Supabase на подписчика этим опытом не подтверждается.')

    def insert_module_inventory(self):
        self.table('Модули прототипа', ['Модуль', 'Ответственность'], [
            ('React-компоненты и lib/api.ts', 'Формы, экранные состояния, Bearer-токен, JSON-запрос, таймаут, русские сообщения об ошибке.'),
            ('server/app.js', 'Express API, проверка HTTP-запросов, аутентификация и преобразование ошибок PostgreSQL в HTTP.'),
            ('server/auth.js', 'Supabase Auth getUser(token), разрешённые контексты и проверка назначенных ролей.'),
            ('server/service.js', 'Проверка полей, публикация, оформление, смены, обслуживание, ремонт, инвентаризация и сводки.'),
            ('server/db.js', 'Пул pg, проверяемый TLS, параметры соединения, BEGIN / COMMIT / ROLLBACK.'),
            ('PostgreSQL coursework', 'DDL, FK/CHECK/UNIQUE, хранимые команды, блокировки и аудит.'),
        ])
        self.para('Действующий backend — Node.js с Express и драйвером pg, подключённый к Supabase PostgreSQL; Supabase Auth подтверждает сессию. Сохранённая Edge Function является вспомогательным отключённым bootstrap и в основной маршрут запросов не входит.')

    def insert_control_examples(self):
        self.table('Контрольные примеры и трассировка', ['Требование', 'Действие и ожидаемый результат'], [
            ('FR-01; SS-02', 'Гость ищет рейс; получает только открытые будущие отправления. 20 запросов на ≥30 рейсах: p95 ≤ 2 с.'),
            ('FR-02; SS-04', 'Отсутствующий/поддельный токен → 401; чужая роль или чужая бронь → отказ без изменения данных.'),
            ('FR-03–05; SS-03', '10 пар конкурентных оформлений: один успех в каждой; отмена своей брони освобождает место; чужая отмена запрещена.'),
            ('FR-06–07', 'Публикация создаёт снимок остановок и мест; отмена переводит связанные активные билеты в trip_cancelled.'),
            ('FR-08–09', 'Касса требует смену; посадка однократна и относится к выбранному рейсу; возврат после посадки запрещён.'),
            ('FR-10', 'Повтор кода/места и отрицательный тариф отклоняются; изменение справочника не меняет исторический снимок.'),
            ('FR-11–14', 'Черновик запрещает закрытие смены; смена запрещает закрытие обслуживания; повтор ремонта/акта отклоняется.'),
            ('FR-15–16', 'Сводки согласованы с билетами; назначение роли доступно только привилегированному контексту.'),
            ('SS-03–06', 'Ошибка внутри транзакции не оставляет объекта/аудита; репликация INSERT/UPDATE/DELETE проверяется на отдельном подписчике.'),
        ])

    def insert_evidence_results(self):
        rows = []
        local_name = 'backend-integration-fixes-local.json' if load_json('backend-integration-fixes-local.json') else 'backend-integration-local.json'
        for name, title in ((local_name, 'Локальная интеграция'), ('api-tests.json', 'API + облачная БД')):
            ev = load_json(name)
            if ev:
                tests = ev.get('results', [])
                rows.append((title, f'{sum(x.get("passed") is True for x in tests)}/{len(tests)} проверок пройдено; ' + ('реальная локальная БД, тестовые идентичности Auth.' if name.startswith('backend') else 'гостевой доступ, токены, роли, владение и 10 пар конкурентных броней.')))
        ev = load_json('staff-tests.json')
        if ev:
            steps = ev.get('steps', [])
            rows.append(('Операции персонала', f'{sum(s["status"] == s["expected"] for s in steps)}/{len(steps)} ответов соответствуют ожиданиям: справочники, маршрут, публикация, обслуживание, смена, касса, посадка, ремонт, инвентаризация, отмена. Отказы 400/409 входят в успешный контроль.'))
        ev = load_json('search-performance.json')
        if ev:
            rows.append(('SS-02: SQL-поиск → облачная БД', f'{len(ev["samples_ms"])} последовательных фильтрованных GET /api/search; p95 {ev["p95_ms"]:.2f} мс, медиана {ev["median_ms"]:.2f} мс; цель {ev["target_ms"]} мс выполнена. Первый прогрев исключён; найдено {len(ev["result"]["trips"])} отправление. В исходной облачной инвентаризации 42 рейса, в предшествующем замере — 40 будущих.'))
        ev = load_json(local_name)
        if ev:
            rows.append(('Локальное время HTTP', f'20 гостевых запросов, p95 {ev["benchmark"]["p95Ms"]:.2f} мс. Исключает облачную сеть и задержку Supabase Auth.'))
        ev = load_json('db-inventory.json')
        if ev: rows.append(('Изоляция Data API', f'Запрос схемы coursework отклонён: HTTP {ev["data_api_private_schema"]["status"]}, PGRST106. Наличие RLS и закрытых PUBLIC-прав дополнительно проверено локально.'))
        ev = load_json('browser-tests.json')
        if ev:
            rows.append(('Браузер, реальный API', f'{len(ev["checks"])} проверок: поиск, сохранение брони и перечитывание после перезагрузки, контексты диспетчера/дежурного/ремонта/суперпользователя, отсутствие горизонтального переполнения при 320 px. Ошибок в протоколе: {len(ev.get("errors", []))}; команда оформления получила HTTP 200 и confirmed.'))
        ev = load_json('browser-shift-test.json')
        if ev:
            rows.append(('Закрытие через интерфейс', f'{len(ev["checks"])} проверки; результат ' + ('успешный' if ev.get('passed') else 'неуспешный') + ': открытая смена определяется по closed_at = NULL; кнопками закрыты смена и обслуживание станции.'))
        self.table('Фактические результаты протоколов 08–09.12.2026', ['Проверка', 'Результат и границы доказательства'], rows)
        self.para(f'Источники результатов: {local_name}, api-tests.json, staff-tests.json, browser-tests.json, browser-shift-test.json, search-performance.json, db-inventory.json, index-performance-local.json, replication-local.json и backup-restore.json. Замеры относятся к указанным стендам и моменту испытания; они не устанавливают SLA и устойчивость при промышленной нагрузке.')
        ev = load_json('search-performance.json')
        if ev:
            self.para('Фильтры измеренного поиска: Санкт-Петербург → Москва, 10.12.2026, номер 001А. Сохранённый ответ поиска представлен ниже; это снимок доступности на момент измерения.')
            self.table('Фактический результат фильтрованного GET /api/search', ['Рейс', 'Сохранённые значения ответа'], [
                (r['train_number'], datetime.fromisoformat(r['departure_at'].replace('Z', '+00:00')).astimezone(timezone(timedelta(hours=3))).strftime('%d.%m.%Y %H:%M') + f' МСК; тариф {r["price"]} руб.; мест {r["total_seats"]}, свободно {r["available_seats"]}; статус {r["status"]}.') for r in ev['result']['trips']
            ])

    def insert_screenshots(self):
        folder = ROOT / 'evidence/screenshots'
        files = sorted(p for p in folder.glob('*') if p.suffix.lower() in ('.png', '.jpg', '.jpeg') and re.match(r'^\d', p.name)) if folder.exists() else []
        # A compact selection, with files recorded in the build manifest.
        selected = files[:10]
        selected.sort(key=lambda p: ('mobile' in p.stem, p.name))
        self.screenshot_files = [str(p.relative_to(ROOT)) for p in selected]
        if selected:
            numbers = f'рисунке {self.figure_no + 1}' if len(selected) == 1 else f'рисунках {self.figure_no + 1}–{self.figure_no + len(selected)}'
            self.para(f'Фактические экранные формы текущего прототипа представлены на {numbers}. Снимки показывают состояние интерфейса; результаты серверных команд оцениваются по протоколам.')
            labels = {'search': 'Поиск и расписание', 'seat': 'Выбор места в рейсе', 'confirmed': 'Подтверждённая бронь', 'my-bookings': 'Собственные брони', 'dispatcher': 'Рабочее место диспетчера', 'station': 'Обслуживание станции', 'repair': 'Заявки на ремонт', 'mobile': 'Мобильный интерфейс, ширина 320 px', 'summary': 'Сводка', 'shift': 'Закрытие смены и обслуживания станции', 'cancel': 'Отмена брони'}
            for i, path in enumerate(selected, 5):
                stem = re.sub(r'^\d+[-_ ]*', '', path.stem)
                label = next((v for k, v in labels.items() if k in stem.lower()), stem.replace('_', ' ').replace('-', ' '))
                self.figure(path, f'Рисунок {i} — ' + label, width=6.0 if 'mobile' in stem else 15.5)

    def appendices(self):
        self.heading('ПРИЛОЖЕНИЕ А')
        self.para('Скрипты создания объектов базы данных').alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.para('Приведён основной DDL новой прикладной модели: таблицы, индексы, функции, процедура, триггеры и права. Скрипт выполняется владельцем схемы; учётные записи и секреты в листинг не включены. Технический архив legacy_records создаётся отдельно при переносе исторических raw-записей.')
        self.code((ROOT / 'sql/schema.sql').read_text(encoding='utf-8-sig'))
        self.para('Дополнительный DDL технического архива (из программы переноса исторических данных):')
        importer = (ROOT / 'app/tools/import-legacy.mjs').read_text(encoding='utf-8-sig')
        archive_ddl = re.search(r'await c\.query\(`(create table if not exists coursework\.legacy_records.*?)`\)', importer, re.S)
        if archive_ddl: self.code(archive_ddl.group(1).replace('; ', ';\n'))
        self.heading('ПРИЛОЖЕНИЕ Б')
        self.para('Тексты собственных программ').alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.para('Полностью приведены четыре выбранных собственных модуля: главный компонент интерфейса, слой соединений и транзакций, аутентификация и клиентский HTTP-обмен. Импорты показывают их связи с остальными частями приложения. Тексты сторонних библиотек и сгенерированные файлы не включены.')
        self.module_sources = []
        for label, path in (
            ('Б.1 Главный компонент интерфейса (src/App.tsx)', 'app/src/App.tsx'),
            ('Б.2 Слой доступа к данным (server/db.js)', 'app/server/db.js'),
            ('Б.3 Аутентификация и роли (server/auth.js)', 'app/server/auth.js'),
            ('Б.4 HTTP-обмен клиента (src/lib/api.ts)', 'app/src/lib/api.ts'),
        ):
            p = self.para(label)
            p.runs[0].bold = True
            p.paragraph_format.keep_with_next = True
            content = (ROOT / path).read_text(encoding='utf-8-sig')
            self.module_sources.append(path)
            self.code(content)

    def para(self, text, style=None):
        return self.doc.add_paragraph(text, style)

    def heading(self, text, level=1):
        p = self.doc.add_paragraph(text, 'Heading ' + str(level))
        if level == 1 and not re.match(r'^\d', text):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.first_line_indent = Cm(0)
        return p

    def table(self, title, headers, rows, widths=None):
        self.table_no += 1
        p = self.para(f'Таблица {self.table_no} — {title}')
        p.paragraph_format.first_line_indent = Cm(0); p.paragraph_format.line_spacing = 1
        p.paragraph_format.space_after = Pt(6); p.paragraph_format.keep_with_next = True
        t = self.doc.add_table(rows=1, cols=len(headers)); t.style = 'Table Grid'
        t.autofit = False
        widths = widths or (4.1, 12.4)
        assert len(widths) == len(headers) and abs(sum(widths)-16.5)<.05
        for col, width in zip(t.columns, widths): col.width = Cm(width)
        for c, value in zip(t.rows[0].cells, headers): c.text = str(value)
        trpr = t.rows[0]._tr.get_or_add_trPr(); trpr.append(OxmlElement('w:tblHeader'))
        for row in rows:
            for c, value in zip(t.add_row().cells, row): c.text = str(value)
        for i, row in enumerate(t.rows):
            pr = row._tr.get_or_add_trPr(); pr.append(OxmlElement('w:cantSplit'))
            for cell, width in zip(row.cells, widths):
                cell.width = Cm(width)
                for p in cell.paragraphs:
                    p.style = self.doc.styles['ReportTable']
                    for run in p.runs: run.bold = i == 0
        return t

    def figure(self, key, caption, width=16.0):
        self.figure_no += 1
        caption = re.sub(r'^Рисунок \S+', f'Рисунок {self.figure_no}', caption)
        p = self.para(''); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0); p.paragraph_format.keep_with_next = True
        p.paragraph_format.line_spacing = 1
        p.add_run().add_picture(str(self.figures.get(key, key)), width=Cm(width))
        p = self.para(caption, 'Caption'); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0); p.paragraph_format.line_spacing = 1
        p.paragraph_format.keep_with_next = False
        p.paragraph_format.keep_together = True
        p.paragraph_format.space_after = Pt(6)

    def code(self, text):
        for line in text.strip().splitlines():
            self.para(line.expandtabs(2), 'ReportCode')

    def insert(self, key):
        method = getattr(self, 'insert_' + key, None)
        if not method: raise ValueError('Unimplemented content block: ' + key)
        method()

    def build(self):
        p = self.para('СОДЕРЖАНИЕ')
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(12)
        p.runs[0].bold = True
        field(self.para(''), ' TOC \\o "1-2" \\h \\z \\u ')
        for line in (DOCS / 'report_body.md').read_text(encoding='utf-8-sig').splitlines():
            if not line.strip(): continue
            match = re.fullmatch(r'\{\{(\w+)\}\}', line.strip())
            if match: self.insert(match[1]); continue
            match = re.match(r'^(#{1,3}) (.*)$', line)
            if match: self.heading(match[2], len(match[1])); continue
            self.para(line)
        self.appendices()
        self.doc.core_properties.title = 'Автоматизированная информационная система железной дороги'
        self.doc.core_properties.author = 'Г.В. Буренков'
        self.doc.core_properties.subject = 'Пояснительная записка к курсовой работе, группа 4321, 2026'
        update = OxmlElement('w:updateFields'); update.set(qn('w:val'), 'true')
        self.doc.settings.element.append(update)
        self.doc.save(OUTPUT)
        tracked = [DOCS / 'report_body.md', ROOT / 'sql/schema.sql', ROOT / 'app/server/service.js', ROOT / 'app/server/auth.js', ROOT / 'app/server/db.js', ROOT / 'app/src/lib/api.ts', ROOT / 'app/src/App.tsx']
        tracked += sorted((ROOT / 'evidence').glob('*.json'))
        tracked += [ROOT / p for p in getattr(self, 'screenshot_files', [])]
        tracked += [DOCS / 'figures' / 'cashier_story.png', DOCS / 'figures' / 'live_schema.png']
        manifest = {'output': str(OUTPUT), 'screenshots': getattr(self, 'screenshot_files', []), 'complete_modules': self.module_sources, 'tables': self.table_no, 'figures': self.figure_no, 'input_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in tracked}}
        (DOCS / 'build_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        print(OUTPUT)


if __name__ == '__main__':
    Report().build()
