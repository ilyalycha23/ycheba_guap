# -*- coding: utf-8 -*-
"""Слой доступа к данным ИСУП (пилот). Вся проверка и SQL — здесь, не в UI."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "isup.db"

ROLES = {
    "i.lavreshin": "бухгалтер",
    "a.approver": "согласующий",
    "t.treasurer": "казначей",
    "admin": "администратор",
}


@dataclass
class LayerResult:
    ok: bool
    message: str
    sql_log: list[str]


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init_db() -> None:
    with connect() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS kontagent (
                id TEXT PRIMARY KEY,
                inn TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS payment (
                id TEXT PRIMARY KEY,
                kontagent_id TEXT NOT NULL REFERENCES kontagent(id),
                basis TEXT NOT NULL,
                amount REAL NOT NULL,
                status TEXT NOT NULL,
                dds TEXT,
                cfo TEXT,
                UNIQUE (basis, amount)
            );
            """
        )
        if con.execute("SELECT COUNT(*) FROM kontagent").fetchone()[0] == 0:
            con.executemany(
                "INSERT INTO kontagent (id, inn, name) VALUES (?, ?, ?)",
                [
                    ("CTR-03", "7815123456", "ООО «Север»"),
                    ("CTR-05", "7815223456", "ООО «Вектор»"),
                    ("CTR-07", "7816123456", "ООО «БалтТранс»"),
                ],
            )
        if con.execute("SELECT COUNT(*) FROM payment").fetchone()[0] == 0:
            con.executemany(
                """INSERT INTO payment (id, kontagent_id, basis, amount, status, dds, cfo)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                [
                    ("PL-246", "CTR-03", "Счёт-117", 85000.0, "на согласовании", "Услуги связи", "ФЭС-1"),
                ],
            )
        con.commit()


def authenticate(login: str) -> LayerResult:
    login = login.strip()
    if login not in ROLES:
        return LayerResult(False, "Пользователь не найден в пилотном контуре.", [])
    return LayerResult(True, f"Сеанс открыт. Роль: {ROLES[login]}.", [])


def list_payments(status_filter: list[str] | None = None) -> tuple[list[sqlite3.Row], list[str]]:
    sql = """
        SELECT p.id, p.basis, p.amount, p.status, k.name AS kontagent_name
        FROM payment p
        JOIN kontagent k ON k.id = p.kontagent_id
    """
    params: tuple = ()
    if status_filter:
        placeholders = ",".join("?" * len(status_filter))
        sql += f" WHERE p.status IN ({placeholders})"
        params = tuple(status_filter)
    sql += " ORDER BY p.id"
    log = [sql.strip(), f"-- параметры: {params or 'нет'}"]
    with connect() as con:
        rows = con.execute(sql, params).fetchall()
    return rows, log


def next_payment_id() -> str:
    with connect() as con:
        row = con.execute(
            "SELECT id FROM payment WHERE id LIKE 'PL-%' ORDER BY CAST(SUBSTR(id, 4) AS INTEGER) DESC LIMIT 1"
        ).fetchone()
    if not row:
        return "PL-247"
    num = int(row["id"].split("-")[1]) + 1
    return f"PL-{num}"


def create_payment(
    kontagent_id: str,
    basis: str,
    amount: float,
    dds: str,
    cfo: str,
) -> LayerResult:
    basis = basis.strip()
    if not basis or amount <= 0 or not dds.strip() or not cfo.strip():
        return LayerResult(False, "Ответ слоя: реквизиты неполные. Платёж не создан.", [])

    pid = next_payment_id()
    sql_insert = (
        "INSERT INTO payment (id, kontagent_id, basis, amount, status, dds, cfo) "
        "VALUES (?, ?, ?, ?, 'на согласовании', ?, ?)"
    )
    log = [
        sql_insert,
        f"-- значения: ('{pid}', '{kontagent_id}', '{basis}', {amount}, '{dds}', '{cfo}')",
    ]

    with connect() as con:
        dup = con.execute(
            "SELECT id FROM payment WHERE basis = ? AND amount = ?",
            (basis, amount),
        ).fetchone()
        if dup:
            return LayerResult(
                False,
                f"Ответ слоя: платёж с таким основанием и суммой уже есть ({dup['id']}). Вторая запись не создана.",
                log,
            )
        try:
            con.execute(sql_insert, (pid, kontagent_id, basis, amount, dds, cfo))
            con.commit()
        except sqlite3.IntegrityError:
            return LayerResult(False, "Ответ слоя: нарушение уникальности. Запись не создана.", log)

    _, select_log = list_payments(["на согласовании", "к оплате"])
    log.append("-- чтение списка для экрана после сохранения")
    log.extend(select_log)
    return LayerResult(
        True,
        f"Ответ слоя: платёж проведён, статус «на согласовании». Запись {pid} создана.",
        log,
    )


def list_kontagents() -> list[sqlite3.Row]:
    with connect() as con:
        return con.execute("SELECT id, inn, name FROM kontagent ORDER BY name").fetchall()


def create_kontagent(inn: str, name: str) -> LayerResult:
    inn = inn.strip()
    name = name.strip()
    if len(inn) != 10 or not inn.isdigit():
        return LayerResult(False, "Ответ слоя: ИНН должен быть 10 цифр.", [])
    if not name:
        return LayerResult(False, "Ответ слоя: укажите наименование.", [])

    sql = "INSERT INTO kontagent (id, inn, name) VALUES (?, ?, ?)"
    with connect() as con:
        dup = con.execute("SELECT name FROM kontagent WHERE inn = ?", (inn,)).fetchone()
        if dup:
            return LayerResult(
                False,
                f"Ответ слоя: ИНН уже используется ({dup['name']}). Вторая запись не сохранена.",
                [sql],
            )
        kid = f"CTR-{con.execute('SELECT COUNT(*) FROM kontagent').fetchone()[0] + 1:02d}"
        log = [sql, f"-- значения: ('{kid}', '{inn}', '{name}')"]
        try:
            con.execute(sql, (kid, inn, name))
            con.commit()
        except sqlite3.IntegrityError:
            return LayerResult(False, "Ответ слоя: ИНН уже используется.", log)
        return LayerResult(True, "Ответ слоя: контрагент сохранён. ИНН уникален.", log)


def list_kontagent_options() -> list[tuple[str, str]]:
    return [(r["id"], r["name"]) for r in list_kontagents()]