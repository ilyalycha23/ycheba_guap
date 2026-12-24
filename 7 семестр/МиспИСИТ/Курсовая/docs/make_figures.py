# -*- coding: utf-8 -*-
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "figures"
OUT.mkdir(exist_ok=True)

def font(size, bold=False):
    name = "C:/Windows/Fonts/timesbd.ttf" if bold else "C:/Windows/Fonts/times.ttf"
    return ImageFont.truetype(name, size)

def box(draw, xy, text, fill="#fffdf8", outline="#1c2430"):
    draw.rounded_rectangle(xy, radius=10, fill=fill, outline=outline, width=2)
    x1, y1, x2, y2 = xy
    f = font(16)
    bbox = draw.multiline_textbbox((0, 0), text, font=f, align="center")
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.multiline_text(((x1 + x2 - tw) / 2, (y1 + y2 - th) / 2), text, fill="#1c2430", font=f, align="center")

def arrow(draw, a, b):
    draw.line([a, b], fill="#0f5c4c", width=2)

def save(img, name):
    img.save(OUT / name)

def concept():
    img = Image.new("RGB", (1400, 820), "#f4f1ea")
    d = ImageDraw.Draw(img)
    d.text((30, 20), "Концептуальная модель ИСУП", fill="#12352e", font=font(28, True))
    items = [
        (40, 90, 250, 160, "Контрагент"),
        (300, 90, 510, 160, "Договор"),
        (560, 90, 770, 160, "Статья ДДС"),
        (820, 90, 1030, 160, "ЦФО"),
        (1080, 90, 1340, 160, "Пользователь\nи роль"),
        (300, 280, 620, 370, "Платёж"),
        (40, 280, 250, 370, "Вложение"),
        (700, 280, 980, 370, "Задача\nсогласования"),
        (1040, 280, 1340, 370, "Маршрут\nи уровень"),
        (300, 500, 620, 590, "Реестр\nи строка реестра"),
        (700, 500, 1040, 590, "Выписка\nи строка выписки"),
        (1100, 500, 1340, 590, "Сопоставление"),
        (40, 500, 250, 590, "Журнал аудита"),
    ]
    for x1, y1, x2, y2, t in items:
        box(d, (x1, y1, x2, y2), t, fill="#e7f2ee" if "Платёж" in t else "#fffdf8")
    arrow(d, (250, 125), (300, 125))
    arrow(d, (460, 160), (460, 280))
    arrow(d, (250, 325), (300, 325))
    arrow(d, (620, 325), (700, 325))
    arrow(d, (980, 325), (1040, 325))
    arrow(d, (460, 370), (460, 500))
    arrow(d, (870, 370), (870, 500))
    arrow(d, (1040, 545), (1100, 545))
    save(img, "concept_er.png")

def physical():
    img = Image.new("RGB", (1400, 900), "#f4f1ea")
    d = ImageDraw.Draw(img)
    d.text((30, 20), "Физическая модель, схема isup", fill="#12352e", font=font(28, True))
    tables = [
        (40, 80, "counterparty\nPK id\nUK inn"),
        (300, 80, "contract\nPK id\nFK counterparty_id"),
        (560, 80, "cashflow_item\nPK id\nUK code"),
        (820, 80, "cfo\nPK id\nUK code"),
        (1080, 80, "app_user / role\nuser_role"),
        (300, 280, "payment\nPK id\nUK number\nFK контрагент, ДДС, ЦФО"),
        (40, 280, "attachment\nFK payment_id"),
        (700, 280, "approval_task\nFK payment, level"),
        (1040, 280, "approval_route\napproval_level"),
        (300, 520, "registry\nregistry_line"),
        (700, 520, "bank_statement\nstatement_line"),
        (1040, 520, "matching\nUK statement_line_id"),
        (40, 520, "audit_log"),
        (40, 720, "approval_limit\nобъект слияния"),
    ]
    for x, y, t in tables:
        box(d, (x, y, x + 240, y + 110), t)
    save(img, "physical_er.png")

def architecture():
    img = Image.new("RGB", (1300, 520), "#f4f1ea")
    d = ImageDraw.Draw(img)
    d.text((30, 20), "Архитектура прототипа ИСУП", fill="#12352e", font=font(28, True))
    box(d, (40, 160, 300, 280), "Браузер\nHTML / CSS / JS", "#e7f2ee")
    box(d, (420, 160, 760, 280), "Node.js / Express\nсессия и роли", "#fffdf8")
    box(d, (880, 80, 1240, 200), "PostgreSQL 18\nсхема isup", "#fffdf8")
    box(d, (880, 280, 1240, 400), "Подписчик\nisup_replica", "#fffdf8")
    arrow(d, (300, 220), (420, 220))
    arrow(d, (760, 200), (880, 150))
    arrow(d, (1060, 200), (1060, 280))
    d.text((430, 320), "Параметризованные запросы и вызов процедур", fill="#5c6b7a", font=font(16))
    save(img, "architecture.png")

def screens():
    img = Image.new("RGB", (1400, 760), "#f4f1ea")
    d = ImageDraw.Draw(img)
    d.text((30, 20), "Граф переходов экранных форм", fill="#12352e", font=font(28, True))
    box(d, (560, 70, 840, 140), "Вход")
    box(d, (560, 190, 840, 260), "Меню роли")
    nodes = [
        (40, 360, "Реестр платежей"),
        (280, 360, "Регистрация"),
        (520, 360, "Согласование"),
        (760, 360, "Реестр к оплате"),
        (1000, 360, "Сверка"),
        (160, 540, "Отчёт ДДС"),
        (520, 540, "Справочники"),
        (880, 540, "Журнал аудита"),
    ]
    for x, y, t in nodes:
        box(d, (x, y, x + 220, y + 70), t)
    arrow(d, (700, 140), (700, 190))
    for x, y, t in nodes[:5]:
        arrow(d, (700, 260), (x + 110, y))
    save(img, "screen_graph.png")

if __name__ == "__main__":
    concept(); physical(); architecture(); screens()
    print("figures ready")
