# -*- coding: utf-8 -*-
"""Слой доступа к данным ИСУП (пилот). Вся проверка и SQL — здесь, не в UI."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date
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


def role_of(login: str) -> str | None:
    return ROLES.get(login.strip())


def _deny(msg: str, log: list[str] | None = None) -> LayerResult:
    return LayerResult(False, msg, log or [])


def init_db() -> None:
    with connect() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS kontagent (
                id TEXT PRIMARY KEY,
                inn TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS dds (
                code TEXT PRIMARY KEY,
                name TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS cfo (
                code TEXT PRIMARY KEY,
                name TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS payment (
                id TEXT PRIMARY KEY,
                kontagent_id TEXT NOT NULL REFERENCES kontagent(id),
                basis TEXT NOT NULL,
                amount REAL NOT NULL,
                status TEXT NOT NULL,
                dds TEXT NOT NULL,
                cfo TEXT NOT NULL,
                UNIQUE (basis, amount)
            );
            CREATE TABLE IF NOT EXISTS registry (
                id TEXT PRIMARY KEY,
                number TEXT NOT NULL,
                reg_date TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS registry_line (
                registry_id TEXT NOT NULL REFERENCES registry(id),
                payment_id TEXT NOT NULL REFERENCES payment(id),
                amount REAL NOT NULL,
                PRIMARY KEY (registry_id, payment_id)
            );
            CREATE TABLE IF NOT EXISTS statement (
                id TEXT PRIMARY KEY,
                period TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS statement_line (
                id TEXT PRIMARY KEY,
                statement_id TEXT NOT NULL REFERENCES statement(id),
                amount REAL NOT NULL,
                purpose TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS matching (
                id TEXT PRIMARY KEY,
                statement_line_id TEXT NOT NULL UNIQUE REFERENCES statement_line(id),
                payment_id TEXT REFERENCES payment(id),
                status TEXT NOT NULL
            );
            """
        )
        if con.execute("SELECT COUNT(*) FROM dds").fetchone()[0] == 0:
            con.executemany(
                "INSERT INTO dds (code, name) VALUES (?, ?)",
                [("DDS-01", "Услуги связи"), ("DDS-02", "Аренда")],
            )
        if con.execute("SELECT COUNT(*) FROM cfo").fetchone()[0] == 0:
            con.executemany(
                "INSERT INTO cfo (code, name) VALUES (?, ?)",
                [("ФЭС-1", "Финэкономслужба"), ("ИТ-1", "Отдел ИТ")],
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
            con.execute(
                """INSERT INTO payment (id, kontagent_id, basis, amount, status, dds, cfo)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                ("PL-246", "CTR-03", "Счёт-117", 85000.0, "на согласовании", "DDS-01", "ФЭС-1"),
            )
        if con.execute("SELECT COUNT(*) FROM statement").fetchone()[0] == 0:
            con.execute("INSERT INTO statement (id, period) VALUES (?, ?)", ("ST-01", "11.2025"))
            con.executemany(
                "INSERT INTO statement_line (id, statement_id, amount, purpose) VALUES (?, ?, ?, ?)",
                [
                    ("SL-01", "ST-01", 85000.0, "Оплата по счёту 117"),
                    ("SL-02", "ST-01", 120000.0, "Оплата по счёту 118"),
                ],
            )
        con.commit()


def authenticate(login: str) -> LayerResult:
    login = login.strip()
    if login not in ROLES:
        return _deny("Пользователь не найден в пилотном контуре.")
    role = ROLES[login]
    extra = {
        "бухгалтер": " Доступны UC-1, UC-4.",
        "согласующий": " Доступен UC-2.",
        "казначей": " Доступен UC-3.",
        "администратор": " Доступен UC-6.",
    }[role]
    return LayerResult(True, f"Сеанс открыт. Роль: {role}.{extra}", [])


def list_payments(status_filter: list[str] | None = None) -> tuple[list[sqlite3.Row], list[str]]:
    sql = """
        SELECT p.id, p.basis, p.amount, p.status, p.dds, p.cfo, k.name AS kontagent_name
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
    return f"PL-{int(row['id'].split('-')[1]) + 1}"


def create_payment(
    actor: str,
    kontagent_id: str,
    basis: str,
    amount: float,
    dds: str,
    cfo: str,
) -> LayerResult:
    if role_of(actor) != "бухгалтер":
        return _deny("Ответ слоя: регистрация платежа недоступна для этой роли (UC-1 — бухгалтер).")

    basis = basis.strip()
    if not basis or amount <= 0 or not dds.strip() or not cfo.strip():
        return _deny("Ответ слоя: реквизиты неполные. Платёж не создан.")

    with connect() as con:
        if not con.execute("SELECT 1 FROM dds WHERE code = ?", (dds,)).fetchone():
            return _deny("Ответ слоя: статья ДДС не найдена в справочнике.")
        if not con.execute("SELECT 1 FROM cfo WHERE code = ?", (cfo,)).fetchone():
            return _deny("Ответ слоя: ЦФО не найдено в справочнике.")

    pid = next_payment_id()
    sql_insert = (
        "INSERT INTO payment (id, kontagent_id, basis, amount, status, dds, cfo) "
        "VALUES (?, ?, ?, ?, 'на согласовании', ?, ?)"
    )
    log = [sql_insert, f"-- значения: ('{pid}', '{kontagent_id}', '{basis}', {amount}, '{dds}', '{cfo}')"]

    with connect() as con:
        dup = con.execute(
            "SELECT id FROM payment WHERE basis = ? AND amount = ?",
            (basis, amount),
        ).fetchone()
        if dup:
            return _deny(
                f"Ответ слоя: платёж с таким основанием и суммой уже есть ({dup['id']}). Вторая запись не создана.",
                log,
            )
        con.execute(sql_insert, (pid, kontagent_id, basis, amount, dds, cfo))
        con.commit()

    _, select_log = list_payments(["на согласовании", "к оплате"])
    log.append("-- чтение списка для экрана после сохранения")
    log.extend(select_log)
    return LayerResult(
        True,
        f"Ответ слоя: платёж проведён, статус «на согласовании». Запись {pid} создана.",
        log,
    )


def approve_payment(actor: str, payment_id: str, decision: str) -> LayerResult:
    if role_of(actor) != "согласующий":
        return _deny("Ответ слоя: согласование без полномочий (UC-2 — только согласующий).")

    new_status = "к оплате" if decision == "approve" else "отклонён"
    sql = "UPDATE payment SET status = ? WHERE id = ? AND status = 'на согласовании'"
    log = [sql, f"-- значения: ('{new_status}', '{payment_id}')"]
    with connect() as con:
        cur = con.execute(sql, (new_status, payment_id))
        if cur.rowcount == 0:
            row = con.execute("SELECT status FROM payment WHERE id = ?", (payment_id,)).fetchone()
            if not row:
                return _deny("Ответ слоя: платёж не найден.", log)
            return _deny(
                f"Ответ слоя: платёж {payment_id} в статусе «{row['status']}», согласование недоступно.",
                log,
            )
        con.commit()
    verb = "утверждён" if decision == "approve" else "отклонён"
    return LayerResult(True, f"Ответ слоя: платёж {payment_id} {verb}, статус «{new_status}».", log)


def create_registry(actor: str, number: str) -> LayerResult:
    if role_of(actor) != "казначей":
        return _deny("Ответ слоя: реестр формирует казначей (UC-3).")
    number = number.strip()
    if not number:
        return _deny("Ответ слоя: укажите номер реестра.")
    rid = f"RG-{number}"
    sql = "INSERT INTO registry (id, number, reg_date) VALUES (?, ?, ?)"
    log = [sql, f"-- значения: ('{rid}', '{number}', '{date.today().isoformat()}')"]
    with connect() as con:
        try:
            con.execute(sql, (rid, number, date.today().isoformat()))
            con.commit()
        except sqlite3.IntegrityError:
            return _deny(f"Ответ слоя: реестр {rid} уже существует.", log)
    return LayerResult(True, f"Ответ слоя: реестр {rid} создан.", log)


def add_to_registry(actor: str, registry_id: str, payment_id: str) -> LayerResult:
    if role_of(actor) != "казначей":
        return _deny("Ответ слоя: включение в реестр — операция казначея (UC-3).")

    sql = "INSERT INTO registry_line (registry_id, payment_id, amount) VALUES (?, ?, ?)"
    with connect() as con:
        pay = con.execute("SELECT amount, status FROM payment WHERE id = ?", (payment_id,)).fetchone()
        if not pay:
            return _deny("Ответ слоя: платёж не найден.", [sql])
        if pay["status"] != "к оплате":
            return _deny(
                f"Ответ слоя: в реестр можно включить только платёж в статусе «к оплате» "
                f"(сейчас «{pay['status']}»). Операция не выполнена.",
                [sql],
            )
        log = [sql, f"-- значения: ('{registry_id}', '{payment_id}', {pay['amount']})"]
        try:
            con.execute(sql, (registry_id, payment_id, pay["amount"]))
            con.commit()
        except sqlite3.IntegrityError:
            return _deny("Ответ слоя: платёж уже включён в этот реестр.", log)
        return LayerResult(True, f"Ответ слоя: {payment_id} включён в реестр {registry_id}.", log)


def list_registries() -> list[sqlite3.Row]:
    with connect() as con:
        return con.execute("SELECT id, number, reg_date FROM registry ORDER BY reg_date DESC").fetchall()


def list_registry_lines(registry_id: str) -> list[sqlite3.Row]:
    with connect() as con:
        return con.execute(
            """
            SELECT rl.payment_id, rl.amount, p.status, p.basis
            FROM registry_line rl
            JOIN payment p ON p.id = rl.payment_id
            WHERE rl.registry_id = ?
            """,
            (registry_id,),
        ).fetchall()


def list_statement_lines() -> list[sqlite3.Row]:
    with connect() as con:
        return con.execute(
            """
            SELECT sl.id, sl.amount, sl.purpose, st.period,
                   m.id AS match_id, m.payment_id, m.status AS match_status
            FROM statement_line sl
            JOIN statement st ON st.id = sl.statement_id
            LEFT JOIN matching m ON m.statement_line_id = sl.id
            ORDER BY sl.id
            """
        ).fetchall()


def create_matching(actor: str, statement_line_id: str, payment_id: str, force: bool = False) -> LayerResult:
    if role_of(actor) != "бухгалтер":
        return _deny("Ответ слоя: сверка с выпиской — UC-4, роль бухгалтера.")

    with connect() as con:
        sl = con.execute(
            "SELECT amount FROM statement_line WHERE id = ?", (statement_line_id,)
        ).fetchone()
        pay = con.execute("SELECT amount FROM payment WHERE id = ?", (payment_id,)).fetchone()
        if not sl or not pay:
            return _deny("Ответ слоя: строка выписки или платёж не найдены.")

        if abs(sl["amount"] - pay["amount"]) > 0.01 and not force:
            return _deny(
                "Ответ слоя: сумма выписки и платежа расходятся. "
                "Закрыть сопоставление без решения нельзя — укажите другой платёж или согласуйте расхождение.",
            )

        mid = f"M-{statement_line_id}"
        status = "сопоставлено" if abs(sl["amount"] - pay["amount"]) <= 0.01 else "с расхождением (решено)"
        sql = (
            "INSERT INTO matching (id, statement_line_id, payment_id, status) VALUES (?, ?, ?, ?)"
        )
        log = [sql, f"-- значения: ('{mid}', '{statement_line_id}', '{payment_id}', '{status}')"]
        existing = con.execute(
            "SELECT id FROM matching WHERE statement_line_id = ?", (statement_line_id,)
        ).fetchone()
        if existing:
            sql_u = "UPDATE matching SET payment_id = ?, status = ? WHERE statement_line_id = ?"
            log = [sql_u, f"-- значения: ('{payment_id}', '{status}', '{statement_line_id}')"]
            con.execute(sql_u, (payment_id, status, statement_line_id))
        else:
            con.execute(sql, (mid, statement_line_id, payment_id, status))
        con.commit()
    return LayerResult(True, f"Ответ слоя: сопоставление для {statement_line_id} сохранено.", log)


def list_kontagents() -> list[sqlite3.Row]:
    with connect() as con:
        return con.execute("SELECT id, inn, name FROM kontagent ORDER BY name").fetchall()


def create_kontagent(actor: str, inn: str, name: str) -> LayerResult:
    if role_of(actor) != "администратор":
        return _deny("Ответ слоя: справочники ведёт администратор (UC-6).")
    inn = inn.strip()
    name = name.strip()
    if len(inn) != 10 or not inn.isdigit():
        return _deny("Ответ слоя: ИНН должен быть 10 цифр.")
    if not name:
        return _deny("Ответ слоя: укажите наименование.")

    sql = "INSERT INTO kontagent (id, inn, name) VALUES (?, ?, ?)"
    with connect() as con:
        dup = con.execute("SELECT name FROM kontagent WHERE inn = ?", (inn,)).fetchone()
        if dup:
            return _deny(
                f"Ответ слоя: ИНН уже используется ({dup['name']}). Вторая запись не сохранена.",
                [sql],
            )
        n = con.execute("SELECT COUNT(*) FROM kontagent").fetchone()[0]
        kid = f"CTR-{n + 1:02d}"
        log = [sql, f"-- значения: ('{kid}', '{inn}', '{name}')"]
        con.execute(sql, (kid, inn, name))
        con.commit()
        return LayerResult(True, "Ответ слоя: контрагент сохранён. ИНН уникален.", log)


def list_dds() -> list[sqlite3.Row]:
    with connect() as con:
        return con.execute("SELECT code, name FROM dds ORDER BY code").fetchall()


def create_dds(actor: str, code: str, name: str) -> LayerResult:
    if role_of(actor) != "администратор":
        return _deny("Ответ слоя: справочники ведёт администратор.")
    code, name = code.strip(), name.strip()
    if not code or not name:
        return _deny("Ответ слоя: код и название обязательны.")
    sql = "INSERT INTO dds (code, name) VALUES (?, ?)"
    log = [sql, f"-- значения: ('{code}', '{name}')"]
    with connect() as con:
        try:
            con.execute(sql, (code, name))
            con.commit()
        except sqlite3.IntegrityError:
            return _deny("Ответ слоя: такая статья ДДС уже есть.", log)
    return LayerResult(True, "Ответ слоя: статья ДДС сохранена.", log)


def delete_dds(actor: str, code: str) -> LayerResult:
    if role_of(actor) != "администратор":
        return _deny("Ответ слоя: справочники ведёт администратор.")
    sql = "DELETE FROM dds WHERE code = ?"
    log = [sql, f"-- значения: ('{code}',)"]
    with connect() as con:
        used = con.execute("SELECT id FROM payment WHERE dds = ? LIMIT 1", (code,)).fetchone()
        if used:
            return _deny(
                f"Ответ слоя: статью ДДС {code} нельзя удалить — на неё ссылается платёж {used['id']}.",
                log,
            )
        cur = con.execute(sql, (code,))
        if cur.rowcount == 0:
            return _deny("Ответ слоя: статья не найдена.", log)
        con.commit()
    return LayerResult(True, f"Ответ слоя: статья ДДС {code} удалена.", log)


def list_cfo() -> list[sqlite3.Row]:
    with connect() as con:
        return con.execute("SELECT code, name FROM cfo ORDER BY code").fetchall()


def list_kontagent_options() -> list[tuple[str, str]]:
    return [(r["id"], r["name"]) for r in list_kontagents()]


def list_dds_options() -> list[tuple[str, str]]:
    return [(r["code"], r["name"]) for r in list_dds()]


def list_cfo_options() -> list[tuple[str, str]]:
    return [(r["code"], r["name"]) for r in list_cfo()]