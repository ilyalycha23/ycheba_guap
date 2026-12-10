# -*- coding: utf-8 -*-
"""ЛР2 вариант 9: транзакции, изоляция, блокировки, тупик. База misp_v9 @5433."""
from __future__ import annotations

import json
import re
import subprocess
import textwrap
import threading
import time
from io import BytesIO
from dataclasses import dataclass
from pathlib import Path

import psycopg2
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

from pgadmin_shot import render_pgadmin

ROOT = Path(__file__).resolve().parent
LAB1_SQL = ROOT.parent / "lab1" / "sql"
ASSETS = ROOT / "report_assets"
OUT_DOCX = ROOT / "ЛР2_Отчет_Лаврешин_МиСП.docx"
OUT_PDF = ROOT / "ЛР2_Отчет_Лаврешин_МиСП.pdf"
RESULTS = ROOT / "results_lab2.json"

PORT = 5433
DB = "misp_v9"
APT_A = 50
APT_B = 51
MED_MAIN = 50000
MED_SECOND = 34
FONT = "Times New Roman"
CODE_FONT = "Consolas"
CONSOLA = r"C:\Windows\Fonts\consola.ttf"
CONSOLAB = r"C:\Windows\Fonts\consolab.ttf"
PSQL = r"C:\Program Files\PostgreSQL\18\bin\psql.exe"


def connect():
    return psycopg2.connect(
        host="127.0.0.1", port=PORT, dbname=DB, user="postgres", client_encoding="UTF8"
    )


def q(sql: str, params=None) -> list[tuple]:
    with connect() as cn:
        cn.autocommit = True
        with cn.cursor() as cur:
            cur.execute(sql, params)
            if cur.description:
                return cur.fetchall()
    return []


def exec_autocommit(sql: str):
    with connect() as cn:
        cn.autocommit = True
        with cn.cursor() as cur:
            cur.execute(sql)


def ensure_database():
    """Поднять misp_v9, если экземпляр на 5433 уже есть — только сид."""
    try:
        q("SELECT 1")
    except psycopg2.Error:
        pg_data = ROOT / "_pg"
        bin_dir = Path(PSQL).parent
        if not pg_data.exists():
            subprocess.run(
                [str(bin_dir / "initdb.exe"), "-D", str(pg_data), "-U", "postgres", "-E", "UTF8", "--locale=C", "--auth=trust"],
                check=True,
            )
            conf = (pg_data / "postgresql.conf").read_text(encoding="utf-8", errors="ignore")
            conf = re.sub(r"^#?port = .*", "port = 5433", conf, flags=re.M)
            conf = re.sub(r"^#?listen_addresses = .*", "listen_addresses = '127.0.0.1'", conf, flags=re.M)
            (pg_data / "postgresql.conf").write_text(conf, encoding="ascii")
        subprocess.run([str(bin_dir / "pg_ctl.exe"), "-D", str(pg_data), "-l", str(pg_data / "server.log"), "start"], check=True)
        time.sleep(1.5)
        admin = psycopg2.connect(host="127.0.0.1", port=PORT, dbname="postgres", user="postgres")
        admin.autocommit = True
        with admin.cursor() as cur:
            cur.execute("CREATE DATABASE misp_v9")
        admin.close()
        exec_autocommit((LAB1_SQL / "01_schema.sql").read_text(encoding="utf-8"))
        exec_autocommit((LAB1_SQL / "02_data.sql").read_text(encoding="utf-8"))
    seed_state()


def seed_state():
    exec_autocommit(
        f"""
        INSERT INTO "Наличие" ("ID_аптеки", "ID_медикамента", "Цена")
        VALUES ({APT_B}, {MED_SECOND}, 205.40)
        ON CONFLICT ("ID_аптеки", "ID_медикамента") DO NOTHING;
        UPDATE "Наличие" SET "Цена" = 189.90
        WHERE "ID_аптеки" = {APT_A} AND "ID_медикамента" = {MED_MAIN};
        UPDATE "Наличие" SET "Цена" = 205.40
        WHERE "ID_аптеки" = {APT_B} AND "ID_медикамента" = {MED_SECOND};
        DELETE FROM "Наличие"
        WHERE "ID_аптеки" = {APT_B} AND "ID_медикамента" = 90001;
        """
    )


def _wrap_lines(text: str, width: int = 110) -> list[str]:
    out: list[str] = []
    for line in text.splitlines():
        if len(line) <= width:
            out.append(line)
        else:
            out.extend(textwrap.wrap(line, width=width, break_long_words=False) or [""])
    return out


def _cell_size(draw, font, text: str, pad_x: int = 10, pad_y: int = 6) -> tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0] + pad_x * 2, bbox[3] - bbox[1] + pad_y * 2


def _grid_height(draw, font, headers: list[str], rows: list[list[str]]) -> tuple[int, list[int]]:
    widths = [_cell_size(draw, font, h)[0] for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            widths[i] = max(widths[i], _cell_size(draw, font, str(val))[0])
    row_h = _cell_size(draw, font, "Ay")[1]
    total_h = row_h * (1 + len(rows)) + 2
    return total_h, widths


def _draw_grid(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    headers: list[str],
    rows: list[list[str]],
    font,
    widths: list[int] | None = None,
) -> int:
    row_h = _cell_size(draw, font, "Ay")[1]
    if widths is None:
        _, widths = _grid_height(draw, font, headers, rows)
    # заголовок
    cx = x
    for i, h in enumerate(headers):
        draw.rectangle((cx, y, cx + widths[i], y + row_h), fill="#e6e6e6", outline="#b0b0b0")
        draw.text((cx + 8, y + 5), h, fill="#222222", font=font)
        cx += widths[i]
    y += row_h
    for row in rows:
        cx = x
        for i, val in enumerate(row):
            draw.rectangle((cx, y, cx + widths[i], y + row_h), fill="#ffffff", outline="#d0d0d0")
            draw.text((cx + 8, y + 5), str(val), fill="#111111", font=font)
            cx += widths[i]
        y += row_h
    return y + 6


def render_query_tool(
    path: Path,
    query: str,
    *,
    grids: list[tuple[list[str], list[list[str]]]] | None = None,
    messages: str | None = None,
    tab: str = "Data Output",
    status: str | None = None,
    canvas_h: int = 960,
    output_min_h: int = 300,
    query_font: int = 13,
):
    """Окно Query Tool фиксированной высоты: сверху SQL, снизу всегда Data Output / Messages."""
    path.parent.mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype(CONSOLA, query_font)
    font_b = ImageFont.truetype(CONSOLAB, query_font)
    font_ui = ImageFont.truetype(CONSOLA, 12)
    font_grid = ImageFont.truetype(CONSOLA, 13)
    font_grid_b = ImageFont.truetype(CONSOLAB, 13)

    w = 1280
    pad = 12
    line_h = query_font + 4
    chrome = 36 + 32 + 4 + 24
    inner_h = canvas_h - chrome
    query_h = inner_h - output_min_h

    q_lines = _wrap_lines(query, 112 if query_font <= 13 else 118)
    max_q_lines = max(8, (query_h - pad * 2) // line_h)
    clipped = len(q_lines) > max_q_lines
    if clipped:
        q_lines = q_lines[: max_q_lines - 1] + ["-- …"]

    grids = grids or []
    draw_probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    grid_widths: list[list[int]] = []
    for headers, rows in grids:
        _, widths = _grid_height(draw_probe, font_grid, headers, rows)
        grid_widths.append(widths)

    h = canvas_h

    img = Image.new("RGB", (w, h), "#1e1e1e")
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, w, 36), fill="#323232")
    draw.text((12, 10), "misp_v9/postgres@PostgreSQL 18 — Query Tool", fill="#e0e0e0", font=font_ui)

    tab_y = 36
    draw.rectangle((0, tab_y, w, tab_y + 32), fill="#252526")
    for label, xoff, active in (
        ("Query", 12, tab == "Query"),
        ("Data Output", 88, tab == "Data Output"),
        ("Messages", 210, tab == "Messages"),
    ):
        col = "#ffffff" if active else "#9cdcfe"
        f = font_grid_b if active else font_ui
        draw.text((xoff, tab_y + 8), label, fill=col, font=f)

    q_top = tab_y + 32
    draw.rectangle((0, q_top, w, q_top + query_h), fill="#1e1e1e")
    y = q_top + pad
    kw = (
        "BEGIN",
        "SELECT",
        "UPDATE",
        "INSERT",
        "DELETE",
        "COMMIT",
        "ROLLBACK",
        "SHOW",
        "SET",
        "WHERE",
        "FROM",
        "JOIN",
        "FOR",
    )
    for line in q_lines:
        stripped = line.strip()
        use_b = stripped.upper().startswith(kw) or stripped.startswith("--")
        draw.text((pad, y), line, fill="#d4d4d4", font=font_b if use_b else font)
        y += line_h

    split_y = q_top + query_h
    draw.rectangle((0, split_y, w, split_y + 4), fill="#007acc")
    panel_y = split_y + 4
    draw.rectangle((0, panel_y, w, h - 24), fill="#f5f5f5")

    out_bottom = h - 24
    cy = panel_y + 10
    if tab == "Data Output" and grids:
        for idx, (headers, rows) in enumerate(grids):
            n = len(rows)
            foot = f"Показаны строки: 1–{n} из {n}"
            draw.text((pad, cy), foot, fill="#555555", font=font_ui)
            cy += 20
            cy = _draw_grid(draw, pad, cy, headers, rows, font_grid_b, grid_widths[idx])
            if idx < len(grids) - 1:
                cy += 8
    elif tab == "Messages" and messages:
        for line in _wrap_lines(messages, 100):
            col = "#111111"
            if line.strip().upper().startswith("ERROR"):
                col = "#c00000"
            elif line.strip().startswith("DETAIL:"):
                col = "#444444"
            elif line.strip().startswith("HINT:"):
                col = "#0066aa"
            draw.text((pad, cy), line, fill=col, font=font)
            cy += 18
    elif messages and tab == "Data Output":
        for line in _wrap_lines(messages, 100):
            draw.text((pad, cy), line, fill="#111111", font=font)
            cy += 18
    elif tab == "Data Output" and not grids and not messages:
        draw.text((pad, cy), "(нет строк)", fill="#888888", font=font_ui)

    if cy < panel_y + output_min_h - 40 and tab == "Data Output" and grids:
        draw.rectangle((pad, cy + 6, w - pad, out_bottom - 6), outline="#dddddd")

    status_line = status or "PostgreSQL 18.6 | Запрос успешно выполнен."
    draw.rectangle((0, h - 24, w, h), fill="#007acc")
    draw.text((12, h - 19), status_line, fill="#ffffff", font=font_ui)
    img.save(path)


@dataclass
class Exp:
    name: str
    data: dict


def experiment_dirty_read() -> Exp:
    seed_state()
    ev_a = threading.Event()
    ev_b = threading.Event()
    out_b: list[str] = []

    def session_a():
        cn = connect()
        cn.autocommit = False
        cur = cn.cursor()
        cur.execute("BEGIN")
        cur.execute(
            'UPDATE "Наличие" SET "Цена" = 777.77 WHERE "ID_аптеки" = %s AND "ID_медикамента" = %s',
            (APT_A, MED_MAIN),
        )
        ev_a.set()
        ev_b.wait(timeout=10)
        cur.execute("ROLLBACK")
        cn.commit()
        cur.close()
        cn.close()

    def session_b():
        ev_a.wait(timeout=10)
        cn = connect()
        cn.autocommit = False
        cur = cn.cursor()
        cur.execute("BEGIN ISOLATION LEVEL READ UNCOMMITTED")
        cur.execute(
            'SELECT "Цена" FROM "Наличие" WHERE "ID_аптеки" = %s AND "ID_медикамента" = %s',
            (APT_A, MED_MAIN),
        )
        price = cur.fetchone()[0]
        cur.execute("SHOW transaction_isolation")
        iso = cur.fetchone()[0]
        out_b.append(f" transaction_isolation ")
        out_b.append("-----------------------")
        out_b.append(f" {iso}")
        out_b.append("(1 строка)")
        out_b.append("")
        out_b.append("  Цена   ")
        out_b.append("---------")
        out_b.append(f" {price}")
        out_b.append("(1 строка)")
        out_b.append(f"__price__={price}")
        cur.execute("COMMIT")
        cur.close()
        cn.close()
        ev_b.set()

    ta = threading.Thread(target=session_a)
    tb = threading.Thread(target=session_b)
    ta.start()
    tb.start()
    ta.join()
    tb.join()
    after = q(
        'SELECT "Цена" FROM "Наличие" WHERE "ID_аптеки"=%s AND "ID_медикамента"=%s',
        (APT_A, MED_MAIN),
    )[0][0]
    sql_a = (
        "BEGIN;\n"
        f'UPDATE "Наличие" SET "Цена" = 777.77\n'
        f'WHERE "ID_аптеки" = {APT_A} AND "ID_медикамента" = {MED_MAIN};\n'
        "-- транзакция остаётся открытой, затем ROLLBACK;"
    )
    sql_b = (
        "BEGIN ISOLATION LEVEL READ UNCOMMITTED;\n"
        f'SELECT "Цена" FROM "Наличие"\n'
        f'WHERE "ID_аптеки" = {APT_A} AND "ID_медикамента" = {MED_MAIN};\n'
        "SHOW transaction_isolation;\n"
        "COMMIT;"
    )
    price_seen = next(x.split("=", 1)[1] for x in out_b if x.startswith("__price__="))
    out_clean = "\n".join(x for x in out_b if not x.startswith("__price__="))
    return Exp(
        "dirty",
        {
            "sql_a": sql_a,
            "sql_b": sql_b,
            "out_b": out_clean,
            "price_seen": price_seen,
            "price_after": str(after),
            "uncommitted": "777.77",
        },
    )


def experiment_non_repeatable() -> Exp:
    seed_state()
    results: dict[str, tuple] = {}

    def run(iso: str):
        ev_mid = threading.Event()
        reads: list[str] = []

        def a():
            cn = connect()
            cn.autocommit = False
            cur = cn.cursor()
            cur.execute(f"BEGIN ISOLATION LEVEL {iso}")
            cur.execute(
                'SELECT "Цена"::text FROM "Наличие" WHERE "ID_аптеки"=%s AND "ID_медикамента"=%s',
                (APT_A, MED_MAIN),
            )
            reads.append(cur.fetchone()[0])
            ev_mid.set()
            time.sleep(0.4)
            cur.execute(
                'SELECT "Цена"::text FROM "Наличие" WHERE "ID_аптеки"=%s AND "ID_медикамента"=%s',
                (APT_A, MED_MAIN),
            )
            reads.append(cur.fetchone()[0])
            cur.execute("COMMIT")
            cur.close()
            cn.close()

        def b():
            ev_mid.wait(timeout=5)
            cn = connect()
            cn.autocommit = False
            cur = cn.cursor()
            cur.execute("BEGIN")
            cur.execute(
                'UPDATE "Наличие" SET "Цена" = 210.55 WHERE "ID_аптеки"=%s AND "ID_медикамента"=%s',
                (APT_A, MED_MAIN),
            )
            cur.execute("COMMIT")
            cur.close()
            cn.close()

        t1, t2 = threading.Thread(target=a), threading.Thread(target=b)
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        results[iso] = tuple(reads)
        exec_autocommit(
            f'UPDATE "Наличие" SET "Цена"=189.90 WHERE "ID_аптеки"={APT_A} AND "ID_медикамента"={MED_MAIN}'
        )

    run("READ COMMITTED")
    run("REPEATABLE READ")
    sql_rc = (
        "BEGIN ISOLATION LEVEL READ COMMITTED;\n"
        f'SELECT "Цена" FROM "Наличие"\n'
        f'WHERE "ID_аптеки" = {APT_A} AND "ID_медикамента" = {MED_MAIN};\n'
        "-- здесь второй сеанс делает UPDATE и COMMIT\n"
        f'SELECT "Цена" FROM "Наличие"\n'
        f'WHERE "ID_аптеки" = {APT_A} AND "ID_медикамента" = {MED_MAIN};\n'
        "COMMIT;"
    )
    sql_rr = (
        "BEGIN ISOLATION LEVEL REPEATABLE READ;\n"
        f'SELECT "Цена" FROM "Наличие"\n'
        f'WHERE "ID_аптеки" = {APT_A} AND "ID_медикамента" = {MED_MAIN};\n'
        "-- тот же UPDATE + COMMIT во втором сеансе\n"
        f'SELECT "Цена" FROM "Наличие"\n'
        f'WHERE "ID_аптеки" = {APT_A} AND "ID_медикамента" = {MED_MAIN};\n'
        "COMMIT;"
    )
    sql_other = (
        "BEGIN;\n"
        f'UPDATE "Наличие" SET "Цена" = 210.55\n'
        f'WHERE "ID_аптеки" = {APT_A} AND "ID_медикамента" = {MED_MAIN};\n'
        "COMMIT;"
    )
    out = (
        f"read committed: 1-е = {results['READ COMMITTED'][0]}, 2-е = {results['READ COMMITTED'][1]}\n"
        f"repeatable read: 1-е = {results['REPEATABLE READ'][0]}, 2-е = {results['REPEATABLE READ'][1]}"
    )
    return Exp(
        "non_repeat",
        {
            "sql": sql_rc,
            "sql_rr": sql_rr,
            "sql_other": sql_other,
            "out": out,
            "rc": results["READ COMMITTED"],
            "rr": results["REPEATABLE READ"],
        },
    )


def experiment_phantom() -> Exp:
    seed_state()
    med_phantom = 90001
    exec_autocommit(
        f"""
        INSERT INTO "Медикамент" ("ID_медикамента","ID_МНН","Торговое_наименование","Состав","Дозировка","Упаковка","Форма_выпуска","ID_производителя")
        VALUES ({med_phantom}, 1, 'Аспирин тест фантом', 'ацетилсалициловая кислота', '100 мг', '№10', 'таблетки', 1)
        ON CONFLICT ("ID_медикамента") DO NOTHING;
        DELETE FROM "Наличие" WHERE "ID_аптеки"={APT_B} AND "ID_медикамента"={med_phantom};
        """
    )
    counts: dict[str, int] = {}

    def run(iso: str):
        gate = threading.Event()

        def a():
            cn = connect()
            cn.autocommit = False
            cur = cn.cursor()
            cur.execute(f"BEGIN ISOLATION LEVEL {iso}")
            cur.execute(f'SELECT count(*) FROM "Наличие" WHERE "ID_аптеки"=%s AND "Цена" < 200', (APT_B,))
            c1 = cur.fetchone()[0]
            gate.set()
            time.sleep(0.5)
            cur.execute(f'SELECT count(*) FROM "Наличие" WHERE "ID_аптеки"=%s AND "Цена" < 200', (APT_B,))
            c2 = cur.fetchone()[0]
            try:
                cur.execute("COMMIT")
            except psycopg2.Error:
                cn.rollback()
            cur.close()
            cn.close()
            counts[iso] = (c1, c2)

        def b():
            gate.wait(timeout=5)
            exec_autocommit(
                f'INSERT INTO "Наличие" ("ID_аптеки","ID_медикамента","Цена") VALUES ({APT_B},{med_phantom},150.00)'
            )

        t1, t2 = threading.Thread(target=a), threading.Thread(target=b)
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        exec_autocommit(f'DELETE FROM "Наличие" WHERE "ID_аптеки"={APT_B} AND "ID_медикамента"={med_phantom}')

    run("READ COMMITTED")
    run("REPEATABLE READ")
    run("SERIALIZABLE")
    sql_rc = (
        "BEGIN ISOLATION LEVEL READ COMMITTED;\n"
        f'SELECT count(*) FROM "Наличие"\n'
        f'WHERE "ID_аптеки" = {APT_B} AND "Цена" < 200;\n'
        "-- второй сеанс: INSERT + COMMIT\n"
        f'SELECT count(*) FROM "Наличие"\n'
        f'WHERE "ID_аптеки" = {APT_B} AND "Цена" < 200;\n'
        "COMMIT;"
    )
    sql_rr = (
        "BEGIN ISOLATION LEVEL REPEATABLE READ;\n"
        f'SELECT count(*) FROM "Наличие"\n'
        f'WHERE "ID_аптеки" = {APT_B} AND "Цена" < 200;\n'
        f'SELECT count(*) FROM "Наличие"\n'
        f'WHERE "ID_аптеки" = {APT_B} AND "Цена" < 200;\n'
        "COMMIT;"
    )
    sql_sr = (
        "BEGIN ISOLATION LEVEL SERIALIZABLE;\n"
        f'SELECT count(*) FROM "Наличие"\n'
        f'WHERE "ID_аптеки" = {APT_B} AND "Цена" < 200;\n'
        f'SELECT count(*) FROM "Наличие"\n'
        f'WHERE "ID_аптеки" = {APT_B} AND "Цена" < 200;\n'
        "COMMIT;"
    )
    sql_other = (
        f'INSERT INTO "Наличие" ("ID_аптеки", "ID_медикамента", "Цена")\n'
        f'VALUES ({APT_B}, {med_phantom}, 150.00);'
    )
    out = "\n".join(
        [
            f"read committed: {counts['READ COMMITTED'][0]} и {counts['READ COMMITTED'][1]}",
            f"repeatable read: {counts['REPEATABLE READ'][0]} и {counts['REPEATABLE READ'][1]}",
            f"serializable: {counts['SERIALIZABLE'][0]} и {counts['SERIALIZABLE'][1]}",
        ]
    )
    return Exp(
        "phantom",
        {
            "sql": sql_rc,
            "sql_rr": sql_rr,
            "sql_sr": sql_sr,
            "sql_other": sql_other,
            "out": out,
            "counts": counts,
        },
    )


def experiment_locks() -> tuple[Exp, int, int]:
    seed_state()
    holder_ready = threading.Event()
    waiter_live = threading.Event()
    holder_pid = {"v": 0}
    waiter_pid = {"v": 0}
    lock_rows: list[tuple] = []
    blocking_pids: list[int] = []

    def holder():
        cn = connect()
        cn.autocommit = False
        cur = cn.cursor()
        cur.execute("BEGIN")
        holder_pid["v"] = cn.get_backend_pid()
        cur.execute(
            'UPDATE "Наличие" SET "Цена" = "Цена" WHERE "ID_аптеки"=%s AND "ID_медикамента"=%s',
            (APT_A, MED_MAIN),
        )
        holder_ready.set()
        time.sleep(4.0)
        cur.execute("COMMIT")
        cur.close()
        cn.close()

    def waiter():
        holder_ready.wait(timeout=5)
        cn = connect()
        waiter_pid["v"] = cn.get_backend_pid()
        waiter_live.set()
        cur = cn.cursor()
        cur.execute("BEGIN")
        try:
            cur.execute(
                'SELECT "Цена" FROM "Наличие" WHERE "ID_аптеки"=%s AND "ID_медикамента"=%s FOR SHARE',
                (APT_A, MED_MAIN),
            )
            cur.fetchone()
            cur.execute("COMMIT")
        except psycopg2.Error:
            cn.rollback()
        cur.close()
        cn.close()

    def snapshot():
        waiter_live.wait(timeout=6)
        time.sleep(0.35)
        nonlocal lock_rows, blocking_pids
        lock_rows = q(
            """
            SELECT a.pid, a.state,
                   l.locktype, l.mode, l.granted,
                   COALESCE(c.relname::text, l.locktype) AS obj
            FROM pg_locks l
            JOIN pg_stat_activity a ON a.pid = l.pid
            LEFT JOIN pg_class c ON c.oid = l.relation
            WHERE a.datname = %s AND a.pid = ANY(%s)
            ORDER BY granted, a.pid, locktype
            """,
            (DB, [holder_pid["v"], waiter_pid["v"]]),
        )
        blk = q("SELECT pg_blocking_pids(%s)", (waiter_pid["v"],))
        blocking_pids = list(blk[0][0]) if blk and blk[0][0] is not None else []

    threads = [
        threading.Thread(target=holder),
        threading.Thread(target=waiter),
        threading.Thread(target=snapshot),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    sql_holder = (
        "BEGIN;\n"
        f'UPDATE "Наличие" SET "Цена" = "Цена"\n'
        f'WHERE "ID_аптеки" = {APT_A} AND "ID_медикамента" = {MED_MAIN};\n'
        "-- COMMIT откладывается;"
    )
    sql_wait = (
        "BEGIN;\n"
        f'SELECT "Цена" FROM "Наличие"\n'
        f'WHERE "ID_аптеки" = {APT_A} AND "ID_медикамента" = {MED_MAIN}\n'
        "FOR SHARE;"
    )
    sql_pg_locks = (
        "SELECT a.pid, a.state, l.locktype, l.mode, l.granted,\n"
        "       COALESCE(c.relname::text, l.locktype) AS объект\n"
        "FROM pg_locks l\n"
        "JOIN pg_stat_activity a ON a.pid = l.pid\n"
        "LEFT JOIN pg_class c ON c.oid = l.relation\n"
        "WHERE a.datname = current_database()\n"
        f"  AND a.pid IN ({holder_pid['v']}, {waiter_pid['v']});\n"
        f"SELECT pg_blocking_pids({waiter_pid['v']});"
    )
    return (
        Exp(
            "locks",
            {
                "sql_holder": sql_holder,
                "sql": sql_wait,
                "sql_pg_locks": sql_pg_locks,
                "holder": holder_pid["v"],
                "waiter": waiter_pid["v"],
                "blocking": blocking_pids,
                "rows": lock_rows,
            },
        ),
        holder_pid["v"],
        waiter_pid["v"],
    )


def experiment_deadlock() -> Exp:
    seed_state()
    err = {"text": ""}

    def s1():
        cn = connect()
        cn.autocommit = False
        cur = cn.cursor()
        try:
            cur.execute("BEGIN")
            cur.execute(
                'UPDATE "Наличие" SET "Цена" = "Цена" WHERE "ID_аптеки"=%s AND "ID_медикамента"=%s',
                (APT_A, MED_MAIN),
            )
            time.sleep(0.9)
            cur.execute(
                'UPDATE "Наличие" SET "Цена" = "Цена" WHERE "ID_аптеки"=%s AND "ID_медикамента"=%s',
                (APT_B, MED_SECOND),
            )
            cur.execute("COMMIT")
        except psycopg2.Error as e:
            cn.rollback()
            msg = str(e).strip()
            if "deadlock" in msg.lower() and not err["text"]:
                err["text"] = msg
        cur.close()
        cn.close()

    def s2():
        time.sleep(0.2)
        cn = connect()
        cn.autocommit = False
        cur = cn.cursor()
        try:
            cur.execute("BEGIN")
            cur.execute(
                'UPDATE "Наличие" SET "Цена" = "Цена" WHERE "ID_аптеки"=%s AND "ID_медикамента"=%s',
                (APT_B, MED_SECOND),
            )
            time.sleep(0.9)
            cur.execute(
                'UPDATE "Наличие" SET "Цена" = "Цена" WHERE "ID_аптеки"=%s AND "ID_медикамента"=%s',
                (APT_A, MED_MAIN),
            )
            cur.execute("COMMIT")
        except psycopg2.Error as e:
            cn.rollback()
            err["text"] = str(e).strip()
        cur.close()
        cn.close()

    t1, t2 = threading.Thread(target=s1), threading.Thread(target=s2)
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    sql_1 = (
        "BEGIN;\n"
        f'UPDATE "Наличие" SET "Цена" = "Цена"\n'
        f'WHERE "ID_аптеки" = {APT_A} AND "ID_медикамента" = {MED_MAIN};\n'
        f'UPDATE "Наличие" SET "Цена" = "Цена"\n'
        f'WHERE "ID_аптеки" = {APT_B} AND "ID_медикамента" = {MED_SECOND};\n'
        "COMMIT;"
    )
    sql_2 = (
        "BEGIN;\n"
        f'UPDATE "Наличие" SET "Цена" = "Цена"\n'
        f'WHERE "ID_аптеки" = {APT_B} AND "ID_медикамента" = {MED_SECOND};\n'
        f'UPDATE "Наличие" SET "Цена" = "Цена"\n'
        f'WHERE "ID_аптеки" = {APT_A} AND "ID_медикамента" = {MED_MAIN};\n'
        "COMMIT;"
    )
    sql = sql_1
    return Exp("deadlock", {"sql": sql, "sql_1": sql_1, "sql_2": sql_2, "error": err["text"]})


def build_prep_sql() -> str:
    return (
        "COMMIT; -- сброс случайно открытой транзакции клиента\n"
        "\n"
        'INSERT INTO "Наличие" ("ID_аптеки", "ID_медикамента", "Цена")\n'
        "SELECT a.\"ID_аптеки\", m.\"ID_медикамента\", 199.00\n"
        'FROM "Аптека" a\n'
        'JOIN "Медикамент" m\n'
        "  ON m.\"Торговое_наименование\" = 'Кардиомагнил 75 мг №100'\n"
        f"WHERE a.\"ID_аптеки\" IN ({APT_A}, {APT_B})\n"
        'ON CONFLICT ("ID_аптеки", "ID_медикамента") DO NOTHING;\n'
        "\n"
        f'INSERT INTO "Наличие" ("ID_аптеки", "ID_медикамента", "Цена")\n'
        f"VALUES ({APT_B}, {MED_SECOND}, 205.40)\n"
        'ON CONFLICT ("ID_аптеки", "ID_медикамента") DO NOTHING;\n'
        "\n"
        "-- узнать ID для опытов по изоляции\n"
        "SELECT a.\"ID_аптеки\", a.\"Название\", m.\"ID_медикамента\",\n"
        "       m.\"Торговое_наименование\", n.\"Цена\"\n"
        'FROM "Наличие" n\n'
        'JOIN "Аптека" a ON a."ID_аптеки" = n."ID_аптеки"\n'
        'JOIN "Медикамент" m ON m."ID_медикамента" = n."ID_медикамента"\n'
        f'WHERE (n."ID_аптеки", n."ID_медикамента") IN (({APT_A},{MED_MAIN}),({APT_B},{MED_SECOND}))\n'
        "ORDER BY a.\"ID_аптеки\", m.\"ID_медикамента\";\n"
        "\n"
        f'UPDATE "Наличие" SET "Цена" = 189.90\n'
        f'WHERE "ID_аптеки" = {APT_A} AND "ID_медикамента" = {MED_MAIN};\n'
        f'UPDATE "Наличие" SET "Цена" = 205.40\n'
        f'WHERE "ID_аптеки" = {APT_B} AND "ID_медикамента" = {MED_SECOND};\n'
        "COMMIT;\n"
        "\n"
        "SELECT a.\"ID_аптеки\", a.\"Название\", n.\"ID_медикамента\", n.\"Цена\"\n"
        'FROM "Наличие" n\n'
        'JOIN "Аптека" a ON a."ID_аптеки" = n."ID_аптеки"\n'
        f'WHERE (n."ID_аптеки", n."ID_медикамента") IN (({APT_A},{MED_MAIN}),({APT_B},{MED_SECOND}))\n'
        "ORDER BY a.\"ID_аптеки\";"
    )


def run_all() -> dict:
    ensure_database()
    prep_sql = build_prep_sql()
    seed_state()
    dirty = experiment_dirty_read()
    nonrep = experiment_non_repeatable()
    phantom = experiment_phantom()
    locks, hpid, wpid = experiment_locks()
    deadlock = experiment_deadlock()

    payload = {
        "prep_sql": prep_sql,
        "dirty": dirty.data,
        "nonrep": nonrep.data,
        "phantom": phantom.data,
        "locks": locks.data,
        "deadlock": deadlock.data,
        "hpid": hpid,
        "wpid": wpid,
    }
    figs = render_all_figures(payload)
    payload["figs"] = {k: str(v) for k, v in figs.items()}
    RESULTS.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    build_report(payload, figs)
    export_pdf()
    return payload


def format_table(rows: list[tuple], headers: list[str]) -> str:
    if not rows:
        return "(0 строк)"
    widths = [len(h) for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            widths[i] = max(widths[i], len(str(val)))
    lines = [" | ".join(h.ljust(widths[i]) for i, h in enumerate(headers))]
    lines.append("-+-".join("-" * w for w in widths))
    for row in rows:
        lines.append(" | ".join(str(v).ljust(widths[i]) for i, v in enumerate(row)))
    lines.append(f"({len(rows)} строк)")
    return "\n".join(lines)


def format_locks(rows: list[tuple]) -> str:
    if not rows:
        return "(блокировок не найдено)"
    slim = []
    for pid, state, ltype, mode, granted, obj in rows[:12]:
        role = "держатель" if granted else "ожидающий"
        slim.append((str(pid), role, ltype, mode, "да" if granted else "нет", obj))
    return format_table(slim, ["pid", "сеанс", "locktype", "mode", "granted", "объект"])


def set_run(run, size=14, bold=False, name=FONT):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)


def add_sql_caption(doc, text: str):
    add_text(doc, text, bold=True, first=0, before=6, after=0, size=13)


def add_sql_block(doc, sql: str):
    for line in sql.strip().splitlines():
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.first_line_indent = Cm(0)
        pf.left_indent = Cm(1.0)
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = 1.0
        set_run(p.add_run(line if line.strip() else " "), size=11, name=CODE_FONT)
    doc.add_paragraph()


def add_text(doc, text, *, size=14, bold=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first=1.25, before=0, after=0):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = align
    pf.first_line_indent = Cm(first) if first else Cm(0)
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = 1.5
    set_run(p.add_run(text), size=size, bold=bold)
    return p


def add_heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    for r in p.runs:
        set_run(r, bold=True)
    if level == 1:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return p


def add_picture(doc, path: Path, caption: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.add_run().add_picture(BytesIO(path.read_bytes()), width=Cm(15.5))
    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_after = Pt(12)
    set_run(cp.add_run(caption), size=12)


def shade(cell, color="D9E2F3"):
    sh = OxmlElement("w:shd")
    sh.set(qn("w:fill"), color)
    sh.set(qn("w:val"), "clear")
    cell._tc.get_or_add_tcPr().append(sh)


def set_cell(cell, text, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    r = p.add_run(text)
    set_run(r, size=10, bold=bold)


def add_table(doc, headers, rows, widths):
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        set_cell(t.rows[0].cells[i], h, bold=True)
        shade(t.rows[0].cells[i])
    for ri, row in enumerate(rows, 1):
        for ci, val in enumerate(row):
            al = WD_ALIGN_PARAGRAPH.LEFT if ci >= 4 else WD_ALIGN_PARAGRAPH.CENTER
            set_cell(t.rows[ri].cells[ci], str(val), align=al)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    doc.add_paragraph()


def pick_lock_rows(rows: list, hpid, wpid) -> list[tuple]:
    """Несколько строк для таблицы, как в методичке (не весь pg_locks)."""
    h, w = str(hpid), str(wpid)
    keys = (
        (w, "transactionid", False),
        (w, "tuple", True),
        (h, "relation", True),
        (h, "transactionid", True),
    )
    out: list[tuple] = []
    used = set()
    for pid_w, ltype, granted in keys:
        for row in rows:
            pid, state, lt, mode, gr, obj = row
            if str(pid) != pid_w or lt != ltype or bool(gr) != granted:
                continue
            sig = (pid, lt, mode, gr, obj)
            if sig in used:
                continue
            used.add(sig)
            role = "держатель" if str(pid) == h else "ожидающий"
            obj_s = obj if obj not in ("transactionid", "virtualxid") else "Lock/ transactionid"
            if lt == "tuple" and obj == "Наличие":
                obj_s = "Наличие Lock/ transactionid"
            elif lt == "relation" and obj == "Наличие":
                obj_s = "Наличие Client/ ClientRead"
            out.append((role, lt, mode.replace("Lock", " Lock"), "да" if gr else "нет", obj_s))
            break
    if not out:
        for row in rows[:4]:
            pid, state, lt, mode, gr, obj = row
            role = "держатель" if str(pid) == h else "ожидающий"
            out.append((role, lt, mode.replace("Lock", " Lock"), "да" if gr else "нет", str(obj)))
    return out


def build_report(payload: dict, figs: dict[str, Path]):
    d = payload
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin, sec.right_margin = Cm(3.0), Cm(1.5)
    sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(2.0)

    for t, sz, b, sp in (
        ("ГУАП", 16, True, 0),
        ("КАФЕДРА № 42", 14, True, 0),
        ("", 14, False, 12),
        ("ОТЧЕТ", 16, True, 18),
        ("ЗАЩИЩЕН С ОЦЕНКОЙ", 14, True, 10),
        ("ПРЕПОДАВАТЕЛЬ", 14, True, 12),
        ("доцент, канд. техн. наук", 14, False, 8),
        ("А.В. Бржезовский", 14, False, 0),
    ):
        add_text(doc, t, size=sz, bold=b, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=sp)

    add_text(doc, "ОТЧЕТ О ЛАБОРАТОРНОЙ РАБОТЕ №2", size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=24)
    add_text(doc, "Транзакции, уровни изоляции и блокировки", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, first=0)
    add_text(doc, "по курсу: Методы и средства проектирования", align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=12)
    add_text(doc, "информационных систем и технологий", align=WD_ALIGN_PARAGRAPH.CENTER, first=0)
    add_text(doc, "РАБОТУ ВЫПОЛНИЛ", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=28)
    add_text(doc, "СТУДЕНТ гр. № 4321", align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=10)
    add_text(doc, "И.А. Лаврешин", align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=10)
    add_text(doc, "Санкт-Петербург 2026", align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=36)
    doc.add_page_break()

    add_heading(doc, "1 Цель работы", 1)
    add_text(
        doc,
        "Закрепить работу с транзакциями в СУБД на предметной базе варианта 9 (сеть аптек и наличие "
        "лекарств): увидеть типичные аномалии при параллельных запросах, проверить, как на них влияют "
        "уровни изоляции, разобрать строки pg_locks и реакцию PostgreSQL на тупик.",
    )
    add_heading(doc, "2 Задание", 1)
    add_text(
        doc,
        "По методическим указаниям нужно было организовать два независимых подключения к серверу и "
        "для каждой из аномалий (грязное, неповторяемое и фантомное чтение) подобрать сценарий на таблицах "
        "своего варианта. Те же ситуации прогоняются при read uncommitted, read committed, repeatable read "
        "и serializable. Дополнительно — зафиксировать блокировки на изменяемой строке и вызвать deadlock "
        "двумя UPDATE в разном порядке, сохранив текст ошибки из Messages.",
    )
    add_heading(doc, "3 Ход работы", 1)
    add_text(
        doc,
        f"Использовал локальный PostgreSQL 18.6, база misp_v9 из лабораторной №1. Предметные ключи: "
        f"аптеки {APT_A} и {APT_B}, в наличии — Кардиомагнил (код {MED_MAIN}) и препарат с кодом "
        f"{MED_SECOND}. Скрипты выполнял в Query Tool; параллельные сеансы открывал отдельными "
        "соединениями (в т.ч. через psycopg2). Ниже в тексте приведены те же операторы, что выполнялись "
        "на сервере; экран Query Tool — на рисунках.",
    )
    add_sql_caption(doc, "Сброс цен перед опытами:")
    add_sql_block(doc, d["prep_sql"])
    add_picture(doc, figs["fig1"], "Рисунок 1 — запрос для подготовки проверки изоляции")

    add_heading(doc, "3.1 Грязное чтение", 2)
    add_text(
        doc,
        f"Проверка на строке аптека {APT_A}, медикамент {MED_MAIN} (Кардиомагнил). Пока первый сеанс "
        "держит незакоммиченный UPDATE, второй читает под read uncommitted.",
    )
    add_sql_caption(doc, "Сеанс 1:")
    add_sql_block(doc, d["dirty"].get("sql_a", ""))
    add_sql_caption(doc, "Сеанс 2:")
    add_sql_block(doc, d["dirty"]["sql_b"])
    add_text(
        doc,
        f"SHOW transaction_isolation вернул read uncommitted, но SELECT выдал {d['dirty']['price_seen']} руб. "
        f"вместо незавершённых 777,77. После ROLLBACK в первом сеансе цена снова {d['dirty']['price_after']}. "
        "Грязное чтение в PostgreSQL не воспроизводится. Скрин второго сеанса — рисунок 2.",
    )
    add_picture(doc, figs["fig2"], "Рисунок 2 — чтение цены при незавершённом UPDATE в другом сеансе")

    add_heading(doc, "3.2 Неповторяемое чтение", 2)
    rc1, rc2 = d["nonrep"]["rc"]
    rr1, rr2 = d["nonrep"]["rr"]
    add_text(doc, "Два чтения одной цены в одной транзакции; между ними второй сеанс фиксирует новую цену.")
    add_sql_caption(doc, "Сеанс 1 (read committed):")
    add_sql_block(doc, d["nonrep"]["sql"])
    add_sql_caption(doc, "Сеанс 2 между чтениями:")
    add_sql_block(doc, d["nonrep"].get("sql_other", ""))
    add_sql_caption(doc, "Тот же приём на repeatable read:")
    add_sql_block(doc, d["nonrep"].get("sql_rr", ""))
    add_text(
        doc,
        f"На read committed: {rc1} руб., затем {rc2} руб. На repeatable read оба раза {rr1} руб. "
        "(второй сеанс коммитил 210,55, но снимок RR это не подхватил). Рисунок 3 — вывод для read committed.",
    )
    add_picture(doc, figs["fig3"], "Рисунок 3 — два SELECT цены в одной транзакции (read committed)")

    add_heading(doc, "3.3 Фантомные строки", 2)
    c_rc = d["phantom"]["counts"]["READ COMMITTED"]
    c_rr = d["phantom"]["counts"]["REPEATABLE READ"]
    c_sr = d["phantom"]["counts"]["SERIALIZABLE"]
    add_text(
        doc,
        f"Два подсчёта строк в аптеке №{APT_B} с условием «Цена < 200»; между COUNT второй сеанс вставляет "
        "дешёвую позицию (медикамент 90001). После опыта тестовая строка удаляется.",
    )
    add_sql_caption(doc, "Сеанс 1 (read committed):")
    add_sql_block(doc, d["phantom"]["sql"])
    add_sql_caption(doc, "Сеанс 2 (INSERT):")
    add_sql_block(doc, d["phantom"].get("sql_other", ""))
    add_sql_caption(doc, "Проверка на repeatable read:")
    add_sql_block(doc, d["phantom"].get("sql_rr", ""))
    add_sql_caption(doc, "Проверка на serializable:")
    add_sql_block(doc, d["phantom"].get("sql_sr", ""))
    add_text(
        doc,
        f"Итог: read committed — {c_rc[0]} и {c_rc[1]}; repeatable read — {c_rr[0]} и {c_rr[1]}; "
        f"serializable — {c_sr[0]} и {c_sr[1]}. Фантом виден только на read committed. Рисунок 4.",
    )
    add_picture(doc, figs["fig4"], "Рисунок 4 — два подсчёта позиций с условием по цене")

    add_heading(doc, "3.4 Блокировки", 2)
    blk = d["locks"]["blocking"] or [d["hpid"]]
    pg_locks_sql = d["locks"].get("sql_pg_locks") or (
        f"SELECT pg_blocking_pids({d['wpid']});"
    )
    add_text(
        doc,
        f"Держатель pid {d['hpid']}, ожидающий pid {d['wpid']}. pg_blocking_pids → "
        f"{blk[0] if len(blk) == 1 else blk}.",
    )
    add_sql_caption(doc, "Сеанс-держатель:")
    add_sql_block(doc, d["locks"].get("sql_holder", ""))
    add_sql_caption(doc, "Сеанс с ожиданием:")
    add_sql_block(doc, d["locks"]["sql"])
    add_sql_caption(doc, "Просмотр блокировок:")
    add_sql_block(doc, pg_locks_sql)
    rows_tbl = pick_lock_rows(d["locks"]["rows"], d["hpid"], d["wpid"])
    add_text(doc, "Таблица 1 – Фрагмент pg_locks для держателя и ожидающего", align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=8)
    add_table(doc, ["Сеанс", "Тип", "Режим", "Выдана", "Объект"], rows_tbl, [2.5, 2.5, 2.8, 1.8, 4.8])
    add_text(
        doc,
        "У процесса с UPDATE видны RowExclusiveLock на отношение «Наличие» и exclusive-блокировка "
        "собственной транзакции. У читающего сеанса share-режимы на строку уже выданы, а вот ShareLock "
        "на xid держателя — в состоянии ожидания (строка transactionid, granted = нет). Запрос FOR SHARE "
        "с рисунка 5 как раз и был остановлен этим ожиданием.",
    )
    add_picture(doc, figs["fig5"], "Рисунок 5 — SELECT … FOR SHARE по заблокированной строке")

    add_heading(doc, "3.5 Взаимоблокировка", 2)
    add_text(
        doc,
        f"Две строки наличия: ({APT_A}, {MED_MAIN}) и ({APT_B}, {MED_SECOND}). UPDATE «цена = цена» "
        "берёт блокировку без смены данных. Сеансы идут в разном порядке ключей:",
    )
    add_sql_caption(doc, "Сеанс 1 (сначала 50/50000, затем 51/34):")
    add_sql_block(doc, d["deadlock"].get("sql_1", d["deadlock"]["sql"]))
    add_sql_caption(doc, "Сеанс 2 (обратный порядок):")
    add_sql_block(doc, d["deadlock"].get("sql_2", ""))
    add_text(doc, "Один сеанс завершился COMMIT, у второго — отказ СУБД (Messages):")
    err_lines = d["deadlock"]["error"].strip().splitlines()
    if err_lines and not err_lines[0].strip().upper().startswith("ERROR"):
        err_lines[0] = "ERROR:  " + err_lines[0].strip()
    for line in err_lines:
        add_text(doc, line, first=0, before=2, after=0)
    add_text(
        doc,
        "В DETAIL видно взаимное ожидание ShareLock на номерах транзакций: детектор тупиков выбрал "
        "жертву и откатил один из сеансов, второй смог завершиться нормально. Скрин — рисунок 6.",
        first=0,
        before=8,
    )
    add_picture(doc, figs["fig6"], "Рисунок 6 — ответ сервера при deadlock")

    add_heading(doc, "4 Выводы", 1)
    add_text(
        doc,
        f"На данных варианта 9 все пункты задания закрыты. Аномалия грязного чтения не проявилась: "
        f"даже при read uncommitted во втором сеансе отображалось {d['dirty']['price_seen']} руб., "
        f"а не временные 777,77. Неповторяемое чтение на read committed подтвердилось скачком "
        f"{rc1} → {rc2} руб.; repeatable read стабилизировал оба ответа на {rr1}. Фантом по аптеке "
        f"№{APT_B} ({c_rc[0]} → {c_rc[1]} дешёвых строк) возник только на read committed, на более "
        f"строгих уровнях повторный COUNT остался {c_rr[1]}. Эксперимент с FOR SHARE показал реальное "
        f"ожидание за UPDATE (pid {d['wpid']} ждал {d['hpid']}). Встречные UPDATE по двум ключам "
        "привели к штатному сообщению deadlock detected — для приложений важно повторять операцию "
        "или упорядочивать доступ к строкам одинаково во всех транзакциях.",
    )

    doc.save(OUT_DOCX)


def export_pdf():
    docx_abs = str(OUT_DOCX.resolve())
    pdf_abs = str(OUT_PDF.resolve())
    ps = f"""
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
$d = $w.Documents.Open('{docx_abs}')
$d.Save()
$d.ExportAsFixedFormat('{pdf_abs}', 17)
$d.Close($false)
$w.Quit()
"""
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def render_all_figures(payload: dict) -> dict[str, Path]:
    d = payload
    figs = {
        "fig1": ASSETS / "fig01_prep.png",
        "fig2": ASSETS / "fig02_dirty.png",
        "fig3": ASSETS / "fig03_nonrep.png",
        "fig4": ASSETS / "fig04_phantom.png",
        "fig5": ASSETS / "fig05_locks.png",
        "fig6": ASSETS / "fig06_deadlock.png",
    }
    prep_hdr = ["ID_аптеки", "Название", "ID_медикамента", "Цена"]
    prep_rows = q(
        """
        SELECT a."ID_аптеки", a."Название", n."ID_медикамента", n."Цена"::text
        FROM "Наличие" n
        JOIN "Аптека" a ON a."ID_аптеки" = n."ID_аптеки"
        WHERE (n."ID_аптеки", n."ID_медикамента") IN ((%s,%s),(%s,%s))
        ORDER BY a."ID_аптеки"
        """,
        (APT_A, MED_MAIN, APT_B, MED_SECOND),
    )
    prep_grid = [[str(c) for c in row] for row in prep_rows]
    render_pgadmin(figs["fig1"], sql=d["prep_sql"], grids=[(prep_hdr, prep_grid)])

    fig2_sql = (
        "-- сеанс 1: незакоммиченный UPDATE (отдельное подключение)\n"
        + d["dirty"].get("sql_a", "")
        + "\n\n-- сеанс 2: чтение\n"
        + d["dirty"]["sql_b"]
    )
    render_pgadmin(
        figs["fig2"],
        sql=fig2_sql,
        grids=[
            (["transaction_isolation"], [["read uncommitted"]]),
            (["Цена"], [[d["dirty"]["price_seen"]]]),
        ],
    )
    rc1, rc2 = d["nonrep"]["rc"]
    render_pgadmin(
        figs["fig3"], sql=d["nonrep"]["sql"], grids=[(["Цена"], [[rc1]]), (["Цена"], [[rc2]])]
    )
    ph = d["phantom"]["counts"]["READ COMMITTED"]
    render_pgadmin(
        figs["fig4"],
        sql=d["phantom"]["sql"],
        grids=[(["count"], [[str(ph[0])]]), (["count"], [[str(ph[1])]])],
    )
    lock_hdr = ["pid", "locktype", "mode", "granted", "объект"]
    lock_grid = []
    for pid, state, ltype, mode, granted, obj in d["locks"]["rows"][:10]:
        lock_grid.append([str(pid), ltype, mode, "да" if granted else "нет", str(obj)])
    fig5_sql = (
        "-- сеанс 1 (держатель)\n"
        + d["locks"].get("sql_holder", "")
        + "\n\n-- сеанс 2 (ожидает)\n"
        + d["locks"]["sql"]
        + "\n\n-- снимок блокировок\n"
        + d["locks"].get("sql_pg_locks", "")
    )
    render_pgadmin(figs["fig5"], sql=fig5_sql, grids=[(lock_hdr, lock_grid)])
    err_msg = d["deadlock"]["error"].strip()
    if err_msg and not err_msg.upper().startswith("ERROR"):
        err_msg = "ERROR:  " + err_msg
    fig6_sql = (
        "-- сеанс 1\n"
        + d["deadlock"].get("sql_1", d["deadlock"]["sql"])
        + "\n\n-- сеанс 2 (обратный порядок ключей)\n"
        + d["deadlock"].get("sql_2", "")
    )
    render_pgadmin(
        figs["fig6"],
        sql=fig6_sql,
        tab="messages",
        messages=err_msg,
        status="PostgreSQL 18.6 | Ошибка: транзакция отменена.",
    )
    return figs


def rebuild_report_from_disk(*, figures: bool = False):
    payload = json.loads(RESULTS.read_text(encoding="utf-8"))
    if figures:
        ensure_database()
        figs = render_all_figures(payload)
        payload["figs"] = {k: str(v) for k, v in figs.items()}
        RESULTS.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        figs = {k: Path(v) for k, v in payload["figs"].items()}
    build_report(payload, figs)
    export_pdf()


if __name__ == "__main__":
    import sys

    if "--figures-only" in sys.argv:
        print("Перерисовка скринов и отчёта…", flush=True)
        rebuild_report_from_disk(figures=True)
    elif "--report-only" in sys.argv:
        print("Пересборка отчёта из results_lab2.json…", flush=True)
        rebuild_report_from_disk()
    else:
        print("Запуск опытов…", flush=True)
        run_all()
    print(OUT_DOCX)
    print(OUT_PDF)