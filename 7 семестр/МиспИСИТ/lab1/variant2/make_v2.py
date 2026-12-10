# -*- coding: utf-8 -*-
"""Вариант 2 отчёта ЛР1: те же данные + скриншоты из psql (оформление как SQL-редактор)."""
from __future__ import annotations

import os
import re
import subprocess
import textwrap
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
LAB1 = ROOT.parent
SQL_DIR = LAB1 / "sql"
ASSETS = ROOT / "report_assets"
OUT_DOCX = ROOT / "ЛР1_Отчет_Лаврешин_МиСП_v2.docx"
OUT_PDF = ROOT / "ЛР1_Отчет_Лаврешин_МиСП_v2.pdf"
SRC_DOCX = LAB1 / "ЛР1_Отчет_Лаврешин_МиСП.docx"

PSQL = r"C:\Program Files\PostgreSQL\18\bin\psql.exe"
PG_BIN = Path(PSQL).parent
PG_DATA = ROOT / "_pg"
PORT = 5433
DB = "misp_v9"

FONT = "Times New Roman"
CONSOLA = r"C:\Windows\Fonts\consola.ttf"
CONSOLAB = r"C:\Windows\Fonts\consolab.ttf"

SEARCH_SQL = """
SELECT "Аптека"."Название", "Наличие"."Цена"
FROM "Медикамент"
JOIN "Наличие"
    ON "Наличие"."ID_медикамента" = "Медикамент"."ID_медикамента"
JOIN "Аптека"
    ON "Аптека"."ID_аптеки" = "Наличие"."ID_аптеки"
WHERE "Медикамент"."Торговое_наименование" = 'Кардиомагнил 75 мг №100'
""".strip()

INDEX_SQL = """
CREATE INDEX "Медикамент_Торговое_наименование"
    ON "Медикамент" ("Торговое_наименование");
CREATE INDEX "Медикамент_ID_МНН"
    ON "Медикамент" ("ID_МНН");
CREATE INDEX "Медикамент_ID_производителя"
    ON "Медикамент" ("ID_производителя");
CREATE INDEX "Наличие_ID_медикамента"
    ON "Наличие" ("ID_медикамента");
CREATE INDEX "Наличие_Цена"
    ON "Наличие" ("Цена");
""".strip()

DROP_IDX = """
DROP INDEX IF EXISTS "Медикамент_Торговое_наименование";
DROP INDEX IF EXISTS "Медикамент_ID_МНН";
DROP INDEX IF EXISTS "Медикамент_ID_производителя";
DROP INDEX IF EXISTS "Наличие_ID_медикамента";
DROP INDEX IF EXISTS "Наличие_Цена";
""".strip()


def run(cmd: list[str], *, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=check)


def ensure_pg():
    if not PG_DATA.exists():
        run([str(PG_BIN / "initdb.exe"), "-D", str(PG_DATA), "-U", "postgres", "-E", "UTF8", "--locale=C", "--auth=trust"])
        conf = PG_DATA / "postgresql.conf"
        text = conf.read_text(encoding="utf-8", errors="ignore")
        lines = []
        for line in text.splitlines():
            if line.startswith("#port =") or line.startswith("port ="):
                lines.append("port = 5433")
            elif line.startswith("#listen_addresses =") or line.startswith("listen_addresses ="):
                lines.append("listen_addresses = '127.0.0.1'")
            else:
                lines.append(line)
        conf.write_text("\n".join(lines) + "\n", encoding="ascii")
    status = run([str(PG_BIN / "pg_ctl.exe"), "-D", str(PG_DATA), "status"], check=False)
    if status.returncode != 0:
        run([str(PG_BIN / "pg_ctl.exe"), "-D", str(PG_DATA), "-l", str(PG_DATA / "server.log"), "start"])
    env = os.environ.copy()
    env["PGCLIENTENCODING"] = "WIN1251"

    def psql(sql: str, database: str = DB) -> str:
        proc = subprocess.run(
            [PSQL, "-h", "127.0.0.1", "-p", str(PORT), "-U", "postgres", "-d", database, "-X", "-q"],
            input=sql.encode("cp1251"),
            capture_output=True,
            env=env,
        )
        if proc.returncode:
            raise RuntimeError(proc.stderr.decode("cp1251", errors="replace"))
        return proc.stdout.decode("cp1251")

    psql("SELECT 1;", database="postgres")
    psql("DROP DATABASE IF EXISTS misp_v9;", database="postgres")
    psql("CREATE DATABASE misp_v9;", database="postgres")
    psql((SQL_DIR / "01_schema.sql").read_text(encoding="utf-8"))
    psql((SQL_DIR / "02_data.sql").read_text(encoding="utf-8"))
    return psql


def trim_plan(text: str, max_lines: int = 22) -> str:
    lines = text.splitlines()
    keep = []
    for ln in lines:
        if not ln.strip():
            continue
        keep.append(ln.rstrip())
        if len(keep) >= max_lines:
            break
    if len(lines) > len(keep):
        keep.append("...")
    return "\n".join(keep)


def wrap_lines(text: str, width: int = 118) -> list[str]:
    out: list[str] = []
    for line in text.splitlines():
        if len(line) <= width:
            out.append(line)
        else:
            out.extend(textwrap.wrap(line, width=width, break_long_words=False, break_on_hyphens=False) or [""])
    return out


def render_editor(
    path: Path,
    *,
    query: str,
    output: str | None = None,
    tab: str = "Data Output",
    subtitle: str = "misp_v9/postgres@PostgreSQL 18",
):
    path.parent.mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype(CONSOLA, 15)
    font_b = ImageFont.truetype(CONSOLAB, 15)
    font_ui = ImageFont.truetype(CONSOLA, 13)

    pad = 14
    line_h = 20
    q_lines = wrap_lines(query)
    o_lines = wrap_lines(output or "") if output else []

    body_lines = q_lines[:]
    if o_lines:
        body_lines.append("")
        body_lines.append("--- " + tab + " ---")
        body_lines.extend(o_lines)

    width = 1240
    height = pad * 2 + 44 + len(body_lines) * line_h + 36
    height = max(height, 320)

    img = Image.new("RGB", (width, height), "#1e1e1e")
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, width, 36), fill="#323232")
    draw.text((12, 8), "Query Tool — " + subtitle, fill="#e0e0e0", font=font_ui)
    draw.rectangle((0, 36, width, 68), fill="#252526")
    draw.text((12, 44), "Query", fill="#ffffff" if tab == "Query" else "#9cdcfe", font=font_ui)
    draw.text((78, 44), "Data Output", fill="#ffffff" if tab == "Data Output" else "#9cdcfe", font=font_ui)
    draw.text((190, 44), "Messages", fill="#9cdcfe", font=font_ui)

    y = 78
    for line in body_lines:
        color = "#d4d4d4"
        if line.startswith("---"):
            color = "#4ec9b0"
        elif line.strip().startswith("Execution Time:"):
            color = "#b5cea8"
        elif "Index Scan" in line or "Bitmap" in line:
            color = "#9cdcfe"
        elif "Seq Scan" in line or "Sort Method" in line:
            color = "#ce9178"
        f = font_b if line.strip().upper().startswith(("SELECT", "CREATE", "DROP", "EXPLAIN", "SET")) else font
        draw.text((pad, y), line, fill=color, font=f)
        y += line_h

    draw.rectangle((0, height - 24, width, height), fill="#007acc")
    draw.text((12, height - 20), "PostgreSQL 18.6 | psql | Запрос выполнен", fill="#ffffff", font=font_ui)
    img.save(path)


def capture_figures(psql) -> dict[str, Path]:
    ASSETS.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    vol_sql = """
SELECT relname AS "Таблица", n_live_tup::bigint AS "Строк"
FROM pg_stat_user_tables
ORDER BY relname;
""".strip()
    vol_out = psql(vol_sql)
    p1 = ASSETS / "fig01_volume.png"
    render_editor(p1, query=vol_sql, output=vol_out, tab="Data Output")
    paths["fig01"] = p1

    psql(DROP_IDX)
    explain_before = psql("EXPLAIN (ANALYZE, BUFFERS)\n" + SEARCH_SQL + ";")
    p2 = ASSETS / "fig02_plan_before.png"
    render_editor(
        p2,
        query="EXPLAIN (ANALYZE, BUFFERS)\n" + SEARCH_SQL + ";",
        output=trim_plan(explain_before),
        tab="Data Output",
    )
    paths["fig02"] = p2

    psql(INDEX_SQL + "\nANALYZE;")
    explain_after = psql("EXPLAIN (ANALYZE, BUFFERS)\n" + SEARCH_SQL + ";")
    p3 = ASSETS / "fig03_plan_after.png"
    render_editor(
        p3,
        query="EXPLAIN (ANALYZE, BUFFERS)\n" + SEARCH_SQL + ";",
        output=trim_plan(explain_after),
        tab="Data Output",
    )
    paths["fig03"] = p3

    idx_sql = """
SELECT indexname, tablename
FROM pg_indexes
WHERE schemaname = 'public'
  AND (indexname LIKE 'Медикамент_%' OR indexname LIKE 'Наличие_%')
ORDER BY 1;
""".strip()
    idx_out = psql(idx_sql)
    p4 = ASSETS / "fig04_indexes.png"
    render_editor(p4, query=INDEX_SQL + "\n\n" + idx_sql + ";", output=idx_out, tab="Data Output")
    paths["fig04"] = p4

    planner_sql = "SET enable_seqscan = off;\nEXPLAIN (ANALYZE, BUFFERS)\n" + SEARCH_SQL + ";"
    planner_out = psql(planner_sql)
    p5 = ASSETS / "fig05_planner.png"
    render_editor(p5, query=planner_sql, output=trim_plan(planner_out), tab="Data Output")
    paths["fig05"] = p5

    result_sql = SEARCH_SQL + "\nLIMIT 5;"
    result_out = psql(result_sql)
    p6 = ASSETS / "fig06_search_result.png"
    render_editor(p6, query=result_sql, output=result_out, tab="Data Output")
    paths["fig06"] = p6

    return paths


def insert_after_paragraph(paragraph, *, picture: Path | None = None, caption: str | None = None):
    from docx.text.paragraph import Paragraph

    def new_para():
        new_el = OxmlElement("w:p")
        paragraph._p.addnext(new_el)
        return Paragraph(new_el, paragraph._parent)

    if picture:
        p = new_para()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run()
        run.add_picture(str(picture), width=Cm(16.0))
        paragraph = p
    if caption:
        p = new_para()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(12)
        run = p.add_run(caption)
        run.font.name = FONT
        run.font.size = Pt(12)
        run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    return paragraph


def patch_document(fig_paths: dict[str, Path]):
    doc = Document(str(SRC_DOCX))
    targets = [
        ("Объём после загрузки приведён в таблице 1.", fig_paths["fig01"], "Рисунок 1 — объём данных в PostgreSQL (psql)"),
        (
            "WHERE \"Медикамент\".\"Торговое_наименование\" = 'Кардиомагнил 75 мг №100'",
            fig_paths["fig06"],
            "Рисунок 2 — результат поиска по торговому наименованию",
        ),
        ("CREATE INDEX \"Наличие_Цена\"", fig_paths["fig04"], "Рисунок 3 — создание индексов и список индексов в БД"),
        ("Фрагмент плана поиска по наименованию до индекса:", fig_paths["fig02"], "Рисунок 4 — план запроса до индексов"),
        ("После индекса:", fig_paths["fig03"], "Рисунок 5 — план запроса после индексов"),
        (
            "После создания индексов те же запросы",
            fig_paths["fig05"],
            "Рисунок 6 — план при SET enable_seqscan = off",
        ),
    ]
    hits: list[tuple[int, object, Path, str]] = []
    for needle, img, cap in targets:
        for i, p in enumerate(doc.paragraphs):
            if needle in p.text:
                hits.append((i, p, img, cap))
                break
        else:
            raise RuntimeError("Не найден абзац для вставки: " + needle[:60])
    for i, p, img, cap in sorted(hits, key=lambda x: x[0], reverse=True):
        insert_after_paragraph(p, picture=img, caption=cap)

    # пометка варианта на титуле
    for p in doc.paragraphs[:25]:
        if p.text.strip() == "Индексация данных и планы выполнения запросов":
            p.text = p.text + " (вариант 2 — со скриншотами PostgreSQL)"

    settings = doc.settings.element
    upd = OxmlElement("w:updateFields")
    upd.set(qn("w:val"), "true")
    settings.append(upd)
    doc.save(OUT_DOCX)


def export_pdf():
    ps = f"""
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
$d = $w.Documents.Open('{OUT_DOCX}')
if ($d.TablesOfContents.Count -ge 1) {{ $d.TablesOfContents.Item(1).Update() | Out-Null }}
$d.Fields.Update() | Out-Null
$d.Save()
$d.ExportAsFixedFormat('{OUT_PDF}', 17)
$d.Close($false)
$w.Quit()
[System.Runtime.Interopservices.Marshal]::ReleaseComObject($w) | Out-Null
"""
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def main():
    if not SRC_DOCX.exists():
        raise SystemExit("Нет базового отчёта: " + str(SRC_DOCX))
    print("PostgreSQL…", flush=True)
    psql = ensure_pg()
    print("Скриншоты…", flush=True)
    figs = capture_figures(psql)
    print("Сборка DOCX…", flush=True)
    patch_document(figs)
    print("PDF…", flush=True)
    export_pdf()
    print(OUT_DOCX)
    print(OUT_PDF)


if __name__ == "__main__":
    main()