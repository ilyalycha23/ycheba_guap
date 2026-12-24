# -*- coding: utf-8 -*-
"""Профессиональные рисунки ПЗ: SVG + снимок Playwright в высоком разрешении."""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "docs" / "figures"

NAVY = "#1b365d"
TEAL = "#0f5c4c"
SLATE = "#334155"
LINE = "#3d4f66"
MUTED = "#5b6b7c"
CARD = "#0f172a"
ASSOC = "#3f4f63"
GAP = 16  # зазор маркера от края блока


def esc(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


class Svg:
    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.parts: list[str] = []
        self.boxes: dict[str, tuple[float, float, float, float]] = {}

    def add(self, chunk: str) -> None:
        self.parts.append(chunk)

    def rect(self, x, y, w, h, fill, stroke, sw=1.4, rx=6):
        self.add(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
        )

    def text(self, x, y, s, size=15, weight=400, fill=CARD, anchor="start", family="Segoe UI, Calibri, sans-serif"):
        self.add(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(s)}</text>'
        )

    def line(self, pts, sw=1.7, color=LINE):
        d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        self.add(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" '
            f'stroke-linejoin="round" stroke-linecap="round"/>'
        )

    def entity(self, key, x, y, w, title, rows, header=NAVY, row_h=28, title_h=42):
        h = title_h + 12 + len(rows) * row_h + 10
        self.boxes[key] = (x, y, w, h)
        self.rect(x, y, w, h, "#ffffff", header, 1.8, 7)
        self.add(
            f'<path d="M{x+7:.1f} {y:.1f} H{x+w-7:.1f} Q{x+w:.1f} {y:.1f} {x+w:.1f} {y+7:.1f} '
            f'V{y+title_h:.1f} H{x:.1f} V{y+7:.1f} Q{x:.1f} {y:.1f} {x+7:.1f} {y:.1f} Z" fill="{header}"/>'
        )
        self.text(x + w / 2, y + 28, title, 22, 700, "#ffffff", "middle")
        yy = y + title_h + 24
        for kind, name in rows:
            if kind:
                badge = {"PK": "#1b365d", "FK": "#0f5c4c", "UK": "#7a4b12", "CK": "#5b3a6e"}.get(kind, SLATE)
                self.rect(x + 10, yy - 16, 34, 20, badge, badge, 0, 3)
                self.text(x + 27, yy, kind, 13, 700, "#fff", "middle")
                self.text(x + 52, yy, name, 18, 500, CARD, family="Consolas, 'Courier New', monospace")
            else:
                self.text(x + 14, yy, name, 18, 400, SLATE)
            yy += row_h
        return h

    def concept(self, key, x, y, w, h, title, subtitle, header=NAVY):
        self.boxes[key] = (x, y, w, h)
        self.rect(x, y, w, h, "#ffffff", header, 1.8, 8)
        self.add(
            f'<path d="M{x+8:.1f} {y:.1f} H{x+w-8:.1f} Q{x+w:.1f} {y:.1f} {x+w:.1f} {y+8:.1f} '
            f'V{y+42:.1f} H{x:.1f} V{y+8:.1f} Q{x:.1f} {y:.1f} {x+8:.1f} {y:.1f} Z" fill="{header}"/>'
        )
        self.text(x + w / 2, y + 28, title, 22, 700, "#ffffff", "middle")
        self.text(x + w / 2, y + 68, subtitle, 17, 400, MUTED, "middle")

    def port(self, key, side: str, t: float = 0.5):
        x, y, w, h = self.boxes[key]
        if side == "l":
            return x, y + h * t
        if side == "r":
            return x + w, y + h * t
        if side == "t":
            return x + w * t, y
        return x + w * t, y + h

    def outward(self, pt, side, dist):
        x, y = pt
        return {
            "l": (x - dist, y),
            "r": (x + dist, y),
            "t": (x, y - dist),
            "b": (x, y + dist),
        }[side]

    def marker(self, pt, side: str, kind: str):
        x, y = pt
        s = 10
        if side in ("l", "r"):
            dx = -1 if side == "l" else 1
            if kind in ("one", "opt_one"):
                self.line([(x + dx * 7, y - s), (x + dx * 7, y + s)], 1.8)
                if kind == "opt_one":
                    self.add(
                        f'<circle cx="{x + dx * 16:.1f}" cy="{y:.1f}" r="4" fill="#fff" '
                        f'stroke="{LINE}" stroke-width="1.6"/>'
                    )
            else:
                self.line([(x, y), (x + dx * 13, y - s)], 1.7)
                self.line([(x, y), (x + dx * 13, y)], 1.7)
                self.line([(x, y), (x + dx * 13, y + s)], 1.7)
                if kind == "opt_many":
                    self.add(
                        f'<circle cx="{x + dx * 20:.1f}" cy="{y:.1f}" r="4" fill="#fff" '
                        f'stroke="{LINE}" stroke-width="1.6"/>'
                    )
        else:
            dy = -1 if side == "t" else 1
            if kind in ("one", "opt_one"):
                self.line([(x - s, y + dy * 7), (x + s, y + dy * 7)], 1.8)
                if kind == "opt_one":
                    self.add(
                        f'<circle cx="{x:.1f}" cy="{y + dy * 16:.1f}" r="4" fill="#fff" '
                        f'stroke="{LINE}" stroke-width="1.6"/>'
                    )
            else:
                self.line([(x, y), (x - s, y + dy * 13)], 1.7)
                self.line([(x, y), (x, y + dy * 13)], 1.7)
                self.line([(x, y), (x + s, y + dy * 13)], 1.7)
                if kind == "opt_many":
                    self.add(
                        f'<circle cx="{x:.1f}" cy="{y + dy * 20:.1f}" r="4" fill="#fff" '
                        f'stroke="{LINE}" stroke-width="1.6"/>'
                    )

    def route(self, p1, sa, p2, sb, via=None):
        a = self.outward(p1, sa, GAP)
        b = self.outward(p2, sb, GAP)
        if via:
            mid = via
        elif sa in ("l", "r") and sb in ("l", "r"):
            mx = (a[0] + b[0]) / 2
            mid = [(mx, a[1]), (mx, b[1])]
        elif sa in ("t", "b") and sb in ("t", "b"):
            my = (a[1] + b[1]) / 2
            mid = [(a[0], my), (b[0], my)]
        elif sa in ("l", "r"):
            mid = [(b[0], a[1])]
        else:
            mid = [(a[0], b[1])]
        return [p1, a, *mid, b, p2]

    def rel(self, a, sa, b, sb, left="one", right="many", via=None, ta=0.5, tb=0.5):
        p1 = self.port(a, sa, ta)
        p2 = self.port(b, sb, tb)
        self.line(self.route(p1, sa, p2, sb, via))
        self.marker(self.outward(p1, sa, 2), sa, left)
        self.marker(self.outward(p2, sb, 2), sb, right)

    def arrow_head(self, tip, side):
        x, y = tip
        if side == "l":
            pts = f"{x:.1f},{y:.1f} {x-12:.1f},{y-6:.1f} {x-12:.1f},{y+6:.1f}"
        elif side == "r":
            pts = f"{x:.1f},{y:.1f} {x+12:.1f},{y-6:.1f} {x+12:.1f},{y+6:.1f}"
        elif side == "t":
            pts = f"{x:.1f},{y:.1f} {x-6:.1f},{y-12:.1f} {x+6:.1f},{y-12:.1f}"
        else:
            pts = f"{x:.1f},{y:.1f} {x-6:.1f},{y+12:.1f} {x+6:.1f},{y+12:.1f}"
        self.add(f'<polygon points="{pts}" fill="{LINE}"/>')

    def flow(self, a, sa, b, sb, label="", via=None, ta=0.5, tb=0.5):
        p1 = self.port(a, sa, ta)
        p2 = self.port(b, sb, tb)
        # стрелка упирается в край целевого блока
        end = p2
        start = p1
        a_out = self.outward(start, sa, 8)
        b_out = self.outward(end, sb, 10)
        if via:
            pts = [start, a_out, *via, b_out, end]
        elif sa in ("l", "r") and sb in ("l", "r"):
            mx = (a_out[0] + b_out[0]) / 2
            pts = [start, a_out, (mx, a_out[1]), (mx, b_out[1]), b_out, end]
        elif sa in ("t", "b") and sb in ("t", "b"):
            my = (a_out[1] + b_out[1]) / 2
            pts = [start, a_out, (a_out[0], my), (b_out[0], my), b_out, end]
        elif sa in ("l", "r"):
            pts = [start, a_out, (b_out[0], a_out[1]), b_out, end]
        else:
            pts = [start, a_out, (a_out[0], b_out[1]), b_out, end]
        self.line(pts)
        self.arrow_head(end, sb)
        if label:
            mx = (pts[1][0] + pts[-2][0]) / 2
            my = (pts[1][1] + pts[-2][1]) / 2
            self.rect(mx - 26, my - 16, 52, 16, "#ffffff", "#ffffff", 0, 2)
            self.text(mx, my - 4, label, 16, 600, MUTED, "middle")

    def drop(self, src, dst, bus_y, left="one", right="many", ta=0.5, tb=0.5):
        x1 = self.port(src, "b", ta)[0]
        x2 = self.port(dst, "t", tb)[0]
        self.rel(src, "b", dst, "t", left, right, via=[(x1, bus_y), (x2, bus_y)], ta=ta, tb=tb)

    def across(self, src, dst, spine_x, left="one", right="many", ta=0.5, tb=0.5, src_side="r", dst_side="l"):
        y1 = self.port(src, src_side, ta)[1]
        y2 = self.port(dst, dst_side, tb)[1]
        self.rel(src, src_side, dst, dst_side, left, right, via=[(spine_x, y1), (spine_x, y2)], ta=ta, tb=tb)

    def legend(self, x, y):
        self.text(x, y, "Связь:  один  —  много;  кружок — необязательное участие.", 18, 500, MUTED)

    def note(self, x, y, text):
        self.text(x, y, text, 18, 400, MUTED)

    def dumps(self) -> str:
        body = "\n".join(self.parts)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}">'
            f'<rect width="100%" height="100%" fill="#ffffff"/>{body}</svg>'
        )


def concept_er() -> Svg:
    s = Svg(1680, 920)
    s.concept("cp", 50, 28, 250, 96, "Контрагент", "ИНН, наименование, счёт")
    s.concept("ctr", 340, 28, 230, 96, "Договор", "номер, дата")
    s.concept("dds", 610, 28, 230, 96, "Статья ДДС", "код, направление")
    s.concept("cfo", 880, 28, 220, 96, "ЦФО", "код подразделения")
    s.concept("user", 1140, 28, 280, 96, "Пользователь", "учётная запись, роль")

    s.concept("att", 50, 310, 250, 100, "Вложение", "файл и тип документа", ASSOC)
    s.concept("pay", 430, 290, 520, 140, "Платёж", "основание, сумма, срок, статус", TEAL)
    s.concept("task", 1060, 310, 280, 100, "Задача согласования", "решение, комментарий", ASSOC)
    s.concept("lvl", 1380, 310, 260, 100, "Маршрут и уровень", "лимит, роль")

    s.concept("reg", 50, 590, 250, 96, "Реестр", "номер RG-…, дата")
    s.concept("rline", 340, 590, 270, 96, "Строка реестра", "платёж и снимок суммы", ASSOC)
    s.concept("stmt", 680, 590, 230, 96, "Выписка", "период, источник")
    s.concept("sline", 950, 590, 270, 96, "Строка выписки", "сумма, назначение", ASSOC)
    s.concept("match", 1280, 590, 280, 96, "Сопоставление", "строка и платёж", ASSOC)

    s.drop("cp", "pay", 140, "one", "many", 0.5, 0.14)
    s.drop("ctr", "pay", 164, "opt_one", "many", 0.5, 0.32)
    s.drop("dds", "pay", 188, "one", "many", 0.5, 0.50)
    s.drop("cfo", "pay", 212, "one", "many", 0.5, 0.68)
    s.drop("user", "pay", 236, "one", "many", 0.5, 0.86)

    s.rel("pay", "l", "att", "r", "one", "opt_many")
    s.rel("pay", "r", "task", "l", "one", "opt_many")
    s.rel("task", "r", "lvl", "l", "many", "one")

    s.drop("pay", "rline", 510, "one", "opt_one", 0.22, 0.50)
    s.rel("reg", "r", "rline", "l", "one", "many")
    s.rel("stmt", "r", "sline", "l", "one", "many")
    s.rel("sline", "r", "match", "l", "one", "opt_one")
    s.drop("pay", "match", 488, "one", "opt_many", 0.82, 0.50)

    s.legend(50, 760)
    s.note(50, 796, "Платёж — центральный документ. Реестр связан с платежами через строку реестра.")
    s.note(50, 826, "Договор у платежа необязателен. Сопоставление относится ровно к одной строке выписки.")
    s.note(50, 856, "Пользователь указан как автор платежа; роли задают доступ к операциям.")
    return s


def physical_core() -> Svg:
    s = Svg(1680, 1120)
    s.entity("counterparty", 36, 28, 330, "counterparty", [
        ("PK", "id"), ("UK", "inn"), ("", "name, bank_account, bik"), ("", "is_active"),
    ])
    s.entity("contract", 36, 210, 330, "contract", [
        ("PK", "id"), ("FK", "counterparty_id"), ("UK", "counterparty_id, number"), ("", "signed_on"),
    ])
    s.entity("cashflow_item", 36, 392, 330, "cashflow_item", [
        ("PK", "id"), ("UK", "code"), ("", "name, direction"), ("", "is_active"),
    ])
    s.entity("cfo", 36, 574, 330, "cfo", [
        ("PK", "id"), ("UK", "code"), ("", "name, is_active"),
    ])
    s.entity("app_user", 36, 760, 330, "app_user", [
        ("PK", "id"), ("UK", "login"), ("", "full_name, password_hash"), ("", "is_active"),
    ])

    s.entity("payment", 560, 250, 500, "payment", [
        ("PK", "id"), ("UK", "number"),
        ("FK", "counterparty_id"), ("FK", "contract_id"),
        ("FK", "cashflow_item_id"), ("FK", "cfo_id"), ("FK", "created_by"),
        ("", "basis, amount, due_date"), ("CK", "status, direction"),
    ], header=TEAL, row_h=24)

    s.entity("attachment", 1240, 28, 400, "attachment", [
        ("PK", "id"), ("FK", "payment_id"), ("FK", "uploaded_by"), ("", "file_name, doc_type"),
    ])
    s.entity("approval_task", 1240, 230, 400, "approval_task", [
        ("PK", "id"), ("FK", "payment_id"), ("FK", "level_id"), ("FK", "decided_by"), ("CK", "status"),
    ])
    s.entity("approval_level", 1240, 470, 400, "approval_level", [
        ("PK", "id"), ("FK", "route_id"), ("FK", "role_code"), ("UK", "route_id, level_no"), ("", "limit_amount"),
    ])
    s.entity("approval_route", 1240, 720, 400, "approval_route", [
        ("PK", "id"), ("UK", "name"), ("", "min_amount, max_amount"), ("", "is_active"),
    ])
    s.entity("role", 560, 820, 220, "role", [("PK", "code"), ("UK", "name")])
    s.entity("user_role", 840, 800, 300, "user_role", [
        ("PK", "user_id, role_code"), ("FK", "user_id"), ("FK", "role_code"),
    ])

    s.across("counterparty", "payment", 460, "one", "many", 0.55, 0.18)
    s.across("contract", "payment", 460, "one", "opt_many", 0.50, 0.32)
    s.across("cashflow_item", "payment", 460, "one", "many", 0.45, 0.48)
    s.across("cfo", "payment", 460, "one", "many", 0.40, 0.64)
    s.across("app_user", "payment", 460, "one", "many", 0.35, 0.82)

    s.across("payment", "attachment", 1148, "one", "opt_many", 0.16, 0.55)
    s.across("payment", "approval_task", 1148, "one", "opt_many", 0.42, 0.42)
    s.rel("approval_level", "t", "approval_task", "b", "one", "many")
    s.rel("approval_route", "t", "approval_level", "b", "one", "many")

    s.rel("app_user", "b", "user_role", "b", "one", "many", ta=0.55, tb=0.50, via=[(217, 1000), (990, 1000)])
    s.rel("role", "r", "user_role", "l", "one", "many")
    s.rel("role", "t", "approval_level", "l", "one", "many", ta=0.55, tb=0.72, via=[(681, 760), (1188, 760), (1188, 600)])

    s.legend(36, 1048)
    s.note(36, 1076, "Полный перечень столбцов, CHECK и индексов — sql/01_schema.sql и приложение А.")
    return s


def physical_bank() -> Svg:
    s = Svg(1680, 900)
    s.entity("registry", 40, 36, 340, "registry", [
        ("PK", "id"), ("UK", "number"), ("FK", "created_by"), ("", "registry_date"), ("CK", "status, sent_at"),
    ])
    s.entity("registry_line", 500, 36, 400, "registry_line", [
        ("PK", "registry_id, payment_id"), ("FK", "registry_id"), ("FK", "payment_id"),
        ("UK", "payment_id"), ("", "amount — снимок"),
    ])
    s.entity("payment", 1040, 56, 400, "payment", [
        ("PK", "id"), ("UK", "number"), ("CK", "status"),
    ], header=TEAL)

    s.entity("bank_statement", 40, 320, 340, "bank_statement", [
        ("PK", "id"), ("FK", "loaded_by"), ("", "period_from, period_to"), ("", "source"),
    ])
    s.entity("statement_line", 500, 320, 400, "statement_line", [
        ("PK", "id"), ("FK", "statement_id"), ("", "operation_date, amount"), ("", "purpose"),
    ])
    s.entity("matching", 1040, 310, 400, "matching", [
        ("PK", "id"), ("UK", "statement_line_id"), ("FK", "payment_id"),
        ("FK", "decided_by"), ("CK", "status"), ("", "difference"),
    ])

    s.entity("audit_log", 40, 600, 400, "audit_log", [
        ("PK", "id"), ("FK", "user_id"), ("", "event_code, entity_name"), ("", "details jsonb"),
    ])
    s.entity("approval_limit", 520, 600, 380, "approval_limit", [
        ("PK", "id"), ("FK", "cfo_id"), ("", "title, limit_amount"), ("", "version"),
    ])
    s.entity("doc_counter", 1040, 600, 400, "doc_counter", [
        ("PK", "kind"), ("", "last_no"),
    ])

    s.rel("registry", "r", "registry_line", "l", "one", "many", ta=0.45, tb=0.45)
    s.rel("payment", "l", "registry_line", "r", "one", "opt_one", ta=0.45, tb=0.45)
    s.rel("bank_statement", "r", "statement_line", "l", "one", "many", ta=0.45, tb=0.45)
    s.rel("statement_line", "r", "matching", "l", "one", "opt_one", ta=0.45, tb=0.40)
    s.rel("payment", "b", "matching", "t", "one", "opt_many", ta=0.50, tb=0.50)

    s.legend(40, 820)
    s.note(40, 848, "Платёж входит не более чем в один реестр. Строка выписки сопоставляется не более чем с одним платежом.")
    s.note(40, 872, "Нижний ряд — служебные таблицы: аудит, лимит для репликации со слиянием, счётчик номеров.")
    return s


def architecture() -> Svg:
    s = Svg(1680, 860)
    s.rect(30, 28, 500, 560, "#f7f9fc", "#d5deea", 1.2, 10)
    s.rect(560, 28, 540, 560, "#f7f9fc", "#d5deea", 1.2, 10)
    s.rect(1130, 28, 520, 560, "#f7f9fc", "#d5deea", 1.2, 10)
    s.text(280, 58, "Клиент", 20, 700, NAVY, "middle")
    s.text(830, 58, "Сервер приложения", 20, 700, NAVY, "middle")
    s.text(1390, 58, "СУБД", 20, 700, NAVY, "middle")

    s.concept("ui", 70, 160, 420, 110, "Браузер", "HTML, CSS, JavaScript · app/public", NAVY)
    s.concept("api", 600, 160, 460, 110, "Express · app/server.js", "REST, cookie isup_session, роли", NAVY)
    s.concept("pool", 600, 360, 460, 100, "Пул node-pg", "параметризованный вызов isup.*", ASSOC)
    s.concept("db", 1170, 90, 440, 120, "PostgreSQL 18 · схема isup", "таблицы, ограничения, триггеры", TEAL)
    s.concept("fn", 1170, 355, 440, 110, "Хранимые функции", "register_payment, decide_payment, …", TEAL)
    s.concept("idx", 1170, 495, 440, 78, "Индексы и журнал", "payment_status_idx, audit_log", ASSOC)

    s.flow("ui", "r", "api", "l", "HTTP")
    s.flow("api", "b", "pool", "t")
    s.flow("pool", "r", "fn", "l", "SQL", ta=0.55, tb=0.55)
    s.flow("db", "b", "fn", "t")
    s.flow("fn", "b", "idx", "t")

    s.rect(30, 620, 1620, 150, "#f4faf7", "#0f5c4c", 1.4, 10)
    s.text(50, 652, "Учебный стенд логической репликации · тот же кластер, две базы", 20, 700, TEAL)
    s.concept("pub", 70, 672, 430, 76, "Издатель office", "counterparty, cashflow_item, cfo", TEAL)
    s.concept("sub", 620, 672, 430, 76, "Подписчик isup_replica", "копия справочников", TEAL)
    s.concept("mrg", 1170, 672, 440, 76, "Слияние approval_limit", "check / resolve conflict", ASSOC)
    s.flow("pub", "r", "sub", "l", "WAL")
    s.note(40, 810, "Браузер не выполняет прикладной SQL. Ошибка роли или правила возвращается кодом HTTP и текстом из PostgreSQL.")
    return s


def screen_graph() -> Svg:
    s = Svg(1680, 780)
    s.concept("login", 640, 28, 400, 78, "Вход", "логин и пароль", NAVY)
    s.concept("shell", 540, 170, 600, 86, "Рабочее место", "меню по ролям · GET /api/bootstrap", TEAL)

    s.concept("acc", 40, 340, 290, 86, "Бухгалтер", "обзор, платежи, сверка")
    s.concept("appr", 360, 340, 290, 86, "Согласующий", "очередь задач")
    s.concept("treas", 680, 340, 290, 86, "Казначей", "реестр к оплате")
    s.concept("fin", 1000, 340, 300, 86, "Финансист / главбух", "отчёт ДДС, сверка")
    s.concept("adm", 1330, 340, 310, 86, "Администратор", "контрагенты, аудит")

    s.concept("f1", 40, 530, 290, 86, "Форма платежа", "UC-1 регистрация", ASSOC)
    s.concept("f2", 360, 530, 290, 86, "Решение по задаче", "UC-2 утвердить / отклонить", ASSOC)
    s.concept("f3", 680, 530, 290, 86, "Отправка реестра", "UC-3", ASSOC)
    s.concept("f4", 1000, 530, 300, 86, "Период отчёта", "UC-5", ASSOC)
    s.concept("f5", 1330, 530, 310, 86, "Карточка контрагента", "UC-6", ASSOC)

    s.flow("login", "b", "shell", "t", "успех")
    for key, t in (("acc", 0.10), ("appr", 0.30), ("treas", 0.50), ("fin", 0.70), ("adm", 0.90)):
        s.flow("shell", "b", key, "t", ta=t, tb=0.5)
    s.flow("acc", "b", "f1", "t")
    s.flow("appr", "b", "f2", "t")
    s.flow("treas", "b", "f3", "t")
    s.flow("fin", "b", "f4", "t")
    s.flow("adm", "b", "f5", "t")

    s.note(40, 680, "После входа состав меню зависит от назначенных ролей. Успешная команда перечитывает /api/bootstrap.")
    s.note(40, 708, "Бухгалтер открывает сверку; главный бухгалтер закрывает расхождение с комментарием.")
    s.note(40, 736, "Переключатель учётных записей на защите не отменяет серверную проверку роли.")
    return s


FIGURES = {
    "concept_er.png": concept_er,
    "physical_core.png": physical_core,
    "physical_bank.png": physical_bank,
    "architecture.png": architecture,
    "screen_graph.png": screen_graph,
}


def _crop_whitespace(path: Path, pad: int = 28) -> None:
    from PIL import Image, ImageChops

    im = Image.open(path).convert("RGB")
    bg = Image.new("RGB", im.size, (255, 255, 255))
    bbox = ImageChops.difference(im, bg).getbbox()
    if not bbox:
        return
    left, top, right, bottom = bbox
    left = max(0, left - pad)
    top = max(0, top - pad)
    right = min(im.width, right + pad)
    bottom = min(im.height, bottom + pad)
    im.crop((left, top, right, bottom)).save(path)


def render_all(out_dir: Path | None = None) -> dict[str, Path]:
    out_dir = Path(out_dir or FIG)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(device_scale_factor=2)
        for name, factory in FIGURES.items():
            svg = factory()
            html = (
                "<!DOCTYPE html><html><head><meta charset='utf-8'>"
                "<style>html,body{margin:0;background:#fff}</style></head>"
                f"<body>{svg.dumps()}</body></html>"
            )
            page.set_viewport_size({"width": svg.w, "height": svg.h})
            page.set_content(html, wait_until="load")
            dest = out_dir / name
            page.locator("svg").screenshot(path=str(dest), type="png")
            _crop_whitespace(dest)
            paths[name] = dest
        browser.close()
    (out_dir / "physical_er.png").write_bytes((out_dir / "physical_core.png").read_bytes())
    return paths


def make_diagrams(out_dir: Path) -> dict:
    rendered = render_all(out_dir)
    return {Path(k).stem: v for k, v in rendered.items()}


if __name__ == "__main__":
    for name, path in render_all().items():
        print(name, path)
