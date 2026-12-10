# -*- coding: utf-8 -*-
"""Рендер скриншотов Query Tool (pgAdmin) через HTML + Chromium — реальные таблицы вывода."""
from __future__ import annotations

import html
from pathlib import Path

from playwright.sync_api import sync_playwright

def _esc_sql_text(text: str) -> str:
    """Экранируем только то, что ломает HTML; кавычки и кириллица — как в pgAdmin."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _hl_line(line: str) -> str:
    if line.strip().startswith("--"):
        return f'<span class="cm">{_esc_sql_text(line)}</span>'
    return _esc_sql_text(line)


def _sql_html(sql: str) -> str:
    return "\n".join(_hl_line(ln) for ln in sql.strip().splitlines())


def _grid_html(headers: list[str], rows: list[list[str]]) -> str:
    n = len(rows)
    th = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    body = []
    for row in rows:
        body.append("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in row) + "</tr>")
    return (
        f'<div class="meta">Показаны строки: 1–{n} из {n}</div>'
        f'<table class="grid"><thead><tr>{th}</tr></thead><tbody>{"".join(body)}</tbody></table>'
    )


def _messages_html(text: str) -> str:
    out = []
    for line in text.splitlines():
        esc = html.escape(line)
        cls = "msg"
        if line.strip().upper().startswith("ERROR"):
            cls = "err"
        elif line.strip().startswith("DETAIL:"):
            cls = "det"
        elif line.strip().startswith("HINT:"):
            cls = "hint"
        out.append(f'<div class="{cls}">{esc}</div>')
    return "\n".join(out)


def build_html(
    *,
    sql: str,
    grids: list[tuple[list[str], list[list[str]]]] | None = None,
    messages: str | None = None,
    tab: str = "output",
    status: str = "PostgreSQL 18.6 | Запрос успешно выполнен.",
    title: str = "misp_v9/postgres@PostgreSQL 18",
) -> str:
    grids = grids or []
    sql_lines = max(8, len(sql.strip().splitlines()))
    editor_h = min(560, max(200, 28 + sql_lines * 17))
    out_h = max(300, 36 + sum(48 + len(r) * 30 for _, r in grids) if grids else 120)
    if messages and tab == "messages":
        out_h = max(out_h, 60 + len(messages.splitlines()) * 18)
    total_h = 42 + 36 + editor_h + 8 + out_h + 30

    tab_q = "active" if tab == "query" else ""
    tab_o = "active" if tab == "output" else ""
    tab_m = "active" if tab == "messages" else ""

    consola = Path(r"C:\Windows\Fonts\consola.ttf")
    segoe = Path(r"C:\Windows\Fonts\segoeui.ttf")
    font_css = ""
    if consola.exists():
        font_css += f"@font-face {{ font-family: PgMono; src: url({consola.as_uri()}) format('truetype'); }}\n"
    if segoe.exists():
        font_css += f"@font-face {{ font-family: PgUI; src: url({segoe.as_uri()}) format('truetype'); }}\n"

    if tab == "messages" and messages:
        panel = f'<div class="panel messages">{_messages_html(messages)}</div>'
    elif tab == "output" and grids:
        panel = '<div class="panel output">' + "".join(_grid_html(h, r) for h, r in grids) + "</div>"
    else:
        panel = '<div class="panel output"><div class="meta">(нет данных)</div></div>'

    return f"""<!DOCTYPE html>
<html lang="ru"><head>
<meta charset="utf-8"/>
<style>
{font_css}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ background: #2b2b2b; padding: 8px; }}
#cap {{
  width: 1366px; height: {total_h}px; background: #1e1e1e; border: 1px solid #3c3c3c;
  font-family: "Segoe UI", Tahoma, sans-serif; color: #e0e0e0; display: flex; flex-direction: column;
}}
.bar {{ height: 42px; background: #323232; padding: 10px 14px; font-size: 13px; border-bottom: 1px solid #111; }}
.tabs {{ height: 36px; background: #252526; display: flex; align-items: end; padding-left: 8px; gap: 18px; font-size: 13px; }}
.tabs span {{ padding: 6px 8px 8px; color: #9cdcfe; }}
.tabs span.active {{ color: #fff; border-bottom: 2px solid #0078d4; }}
.editor {{
  height: {editor_h}px; margin: 0; padding: 10px 12px; overflow: hidden;
  font-family: PgUI, "Segoe UI", PgMono, Consolas, monospace; font-size: 13px; line-height: 17px;
  background: #1e1e1e; border-top: 1px solid #3c3c3c; white-space: pre; color: #d4d4d4;
}}
.split {{ height: 6px; background: linear-gradient(#0078d4,#005a9e); flex-shrink: 0; }}
.panel {{ min-height: {out_h}px; background: #fff; color: #222; padding: 10px 12px 14px; }}
.panel.output {{ flex: 1; }}
.meta {{ font-size: 12px; color: #666; margin-bottom: 8px; }}
table.grid {{ border-collapse: collapse; font-size: 13px; font-family: PgMono, PgUI, "Segoe UI", sans-serif; }}
table.grid th {{ background: #f0f0f0; border: 1px solid #c8c8c8; padding: 6px 10px; text-align: left; font-weight: 600; }}
table.grid td {{ border: 1px solid #dcdcdc; padding: 5px 10px; }}
.messages {{ font-family: PgMono, PgUI, "Segoe UI", sans-serif; font-size: 13px; line-height: 18px; }}
.err {{ color: #c00000; font-weight: bold; }}
.det, .hint {{ color: #444; }}
.msg {{ color: #111; }}
.status {{ height: 30px; background: #0078d4; color: #fff; font-size: 12px; padding: 6px 12px; }}
.cm {{ color: #6a9955; }}
</style></head><body>
<div id="cap">
  <div class="bar">{html.escape(title)} — Query Tool</div>
  <div class="tabs">
    <span class="{tab_q}">Query</span>
    <span class="{tab_o}">Data Output</span>
    <span class="{tab_m}">Messages</span>
  </div>
  <div class="editor">{_sql_html(sql)}</div>
  <div class="split"></div>
  {panel}
  <div class="status">{html.escape(status)}</div>
</div>
</body></html>"""


def screenshot_html(html: str, png: Path) -> None:
    png.parent.mkdir(parents=True, exist_ok=True)
    tmp = png.with_suffix(".html")
    tmp.write_text(html, encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_context(locale="ru-RU").new_page()
        page.set_viewport_size({"width": 1400, "height": 1200})
        page.goto(tmp.resolve().as_uri())
        page.locator("#cap").screenshot(path=str(png))
        browser.close()


def render_pgadmin(
    png: Path,
    *,
    sql: str,
    grids: list[tuple[list[str], list[list[str]]]] | None = None,
    messages: str | None = None,
    tab: str = "output",
    status: str | None = None,
) -> None:
    html_doc = build_html(
        sql=sql,
        grids=grids,
        messages=messages,
        tab=tab,
        status=status or "PostgreSQL 18.6 | Запрос успешно выполнен.",
    )
    screenshot_html(html_doc, png)