# -*- coding: utf-8 -*-
"""ИСУП — пилотный контур (UI). Логика и SQL — в data_layer.py."""
from __future__ import annotations

import streamlit as st

from data_layer import (
    ROLES,
    add_to_registry,
    approve_payment,
    authenticate,
    create_dds,
    create_kontagent,
    create_matching,
    create_payment,
    create_registry,
    delete_dds,
    init_db,
    list_cfo_options,
    list_dds,
    list_dds_options,
    list_kontagent_options,
    list_kontagents,
    list_payments,
    list_registries,
    list_registry_lines,
    list_statement_lines,
)

st.set_page_config(page_title="ИС учёта платежей", layout="wide")
init_db()

if "user" not in st.session_state:
    st.session_state.user = None
if "sql_log" not in st.session_state:
    st.session_state.sql_log = []


def user() -> str:
    assert st.session_state.user
    return st.session_state.user


def logout() -> None:
    st.session_state.user = None
    st.session_state.sql_log = []


def show_sql(log: list[str]) -> None:
    if log:
        with st.expander("Обмен со слоем (SQL)"):
            st.code("\n".join(log), language="sql")


def payments_table(statuses: list[str] | None = None) -> None:
    rows, read_log = list_payments(statuses)
    if not rows:
        st.caption("Список пуст.")
        return
    st.dataframe(
        [
            {
                "№": r["id"],
                "Основание": r["basis"],
                "Контрагент": r["kontagent_name"],
                "Сумма": f"{r['amount']:,.0f}".replace(",", " "),
                "Статус": r["status"],
                "ДДС": r["dds"],
                "ЦФО": r["cfo"],
            }
            for r in rows
        ],
        use_container_width=True,
        hide_index=True,
    )
    with st.expander("SELECT списка"):
        st.code("\n".join(read_log), language="sql")


def page_login() -> None:
    st.title("Вход — ИС учёта платежей")
    login = st.text_input("Учётная запись", value="i.lavreshin")
    st.caption(f"Роль: {ROLES.get(login.strip(), '—')}")
    with st.expander("Учётки пилотного контура"):
        st.markdown(
            """
| Логин | Роль | UC |
|--------|------|-----|
| `i.lavreshin` | бухгалтер | UC-1, UC-4 |
| `a.approver` | согласующий | UC-2 |
| `t.treasurer` | казначей | UC-3 |
| `admin` | администратор | UC-6 |
"""
        )
    if st.button("Войти", type="primary"):
        res = authenticate(login)
        if res.ok:
            st.session_state.user = login.strip()
            st.session_state.session_msg = res.message
            st.rerun()
        st.error(res.message)


def ui_accountant() -> None:
    st.info("Меню бухгалтера: регистрация платежа, список, сверка с выпиской (как в макете ЛР6).")
    tab1, tab2, tab3 = st.tabs(["Новый платёж", "Список платежей", "Сверка с выпиской"])
    with tab1:
        st.subheader("Регистрация платежа (UC-1)")
        k_opts = {i: n for i, n in list_kontagent_options()}
        d_opts = {c: n for c, n in list_dds_options()}
        f_opts = {c: n for c, n in list_cfo_options()}
        kid = st.selectbox("Контрагент", list(k_opts), format_func=lambda x: k_opts[x])
        basis = st.text_input("Основание", value="Счёт-118")
        amount = st.number_input("Сумма, ₽", min_value=0.0, value=120000.0, step=1000.0)
        dds = st.selectbox("Статья ДДС", list(d_opts), format_func=lambda x: f"{x} — {d_opts[x]}")
        cfo = st.selectbox("ЦФО", list(f_opts), format_func=lambda x: f"{x} — {f_opts[x]}")
        if st.button("Сохранить", type="primary"):
            res = create_payment(user(), kid, basis, amount, dds, cfo)
            st.session_state.sql_log = res.sql_log
            st.success(res.message) if res.ok else st.error(res.message)
        show_sql(st.session_state.sql_log)
        st.markdown("**Список после сохранения (чтение из БД):**")
        payments_table(["на согласовании", "к оплате", "отклонён", "оплачен"])
    with tab2:
        payments_table()
    with tab3:
        st.subheader("Сверка с банком (UC-4)")
        lines = list_statement_lines()
        st.dataframe(
            [
                {
                    "Строка": r["id"],
                    "Период": r["period"],
                    "Сумма": r["amount"],
                    "Назначение": r["purpose"],
                    "Сопоставление": r["match_status"] or "—",
                    "Платёж": r["payment_id"] or "—",
                }
                for r in lines
            ],
            use_container_width=True,
            hide_index=True,
        )
        st.markdown("**Новое сопоставление**")
        sl_id = st.selectbox("Строка выписки", [r["id"] for r in lines])
        pay_rows, _ = list_payments()
        pay_id = st.selectbox("Платёж", [r["id"] for r in pay_rows] if pay_rows else ["—"])
        force = st.checkbox("Подтвердить при расхождении сумм (решение по БЦ)")
        if st.button("Сопоставить") and pay_id != "—":
            res = create_matching(user(), sl_id, pay_id, force=force)
            show_sql(res.sql_log)
            st.success(res.message) if res.ok else st.error(res.message)


def ui_approver() -> None:
    st.subheader("Согласование платежей (UC-2)")
    rows, _ = list_payments(["на согласовании"])
    if not rows:
        st.caption("Нет платежей на согласовании.")
        return
    for r in rows:
        cols = st.columns([3, 1, 1])
        cols[0].write(f"**{r['id']}** — {r['basis']}, {r['amount']:,.0f} ₽, {r['kontagent_name']}")
        if cols[1].button("Утвердить", key=f"ok_{r['id']}"):
            res = approve_payment(user(), r["id"], "approve")
            show_sql(res.sql_log)
            st.success(res.message) if res.ok else st.error(res.message)
            st.rerun()
        if cols[2].button("Отклонить", key=f"no_{r['id']}"):
            res = approve_payment(user(), r["id"], "reject")
            show_sql(res.sql_log)
            st.success(res.message) if res.ok else st.error(res.message)
            st.rerun()


def ui_treasurer() -> None:
    st.subheader("Реестр к оплате (UC-3)")
    reg_n = st.text_input("Номер нового реестра", value="2025-12")
    if st.button("Создать реестр"):
        res = create_registry(user(), reg_n)
        show_sql(res.sql_log)
        st.success(res.message) if res.ok else st.error(res.message)
    regs = list_registries()
    if not regs:
        st.caption("Сначала создайте реестр.")
        return
    rid = st.selectbox(
        "Реестр",
        [r["id"] for r in regs],
        format_func=lambda x: next(f"{r['number']} ({r['reg_date']})" for r in regs if r["id"] == x),
    )
    st.markdown("**Строки реестра**")
    st.dataframe(
        [
            {"Платёж": x["payment_id"], "Основание": x["basis"], "Сумма": x["amount"], "Статус": x["status"]}
            for x in list_registry_lines(rid)
        ],
        use_container_width=True,
        hide_index=True,
    )
    pay_rows, _ = list_payments()
    pid = st.selectbox("Добавить платёж в реестр", [p["id"] for p in pay_rows])
    if st.button("Включить в реестр", type="primary"):
        res = add_to_registry(user(), rid, pid)
        show_sql(res.sql_log)
        st.success(res.message) if res.ok else st.error(res.message)
        st.rerun()


def ui_admin() -> None:
    tab_k, tab_d = st.tabs(["Контрагенты", "Статьи ДДС"])
    with tab_k:
        st.subheader("Справочник контрагентов (UC-6)")
        inn = st.text_input("ИНН", value="7816123456")
        name = st.text_input("Наименование", value='ООО «БалтТранс»')
        if st.button("Сохранить контрагента", type="primary"):
            res = create_kontagent(user(), inn, name)
            show_sql(res.sql_log)
            st.success(res.message) if res.ok else st.error(res.message)
        st.dataframe(
            [{"id": r["id"], "ИНН": r["inn"], "Наименование": r["name"]} for r in list_kontagents()],
            use_container_width=True,
            hide_index=True,
        )
    with tab_d:
        st.subheader("Статьи ДДС")
        c1, c2 = st.columns(2)
        code = c1.text_input("Код", value="DDS-99")
        dname = c2.text_input("Название", value="Прочие услуги")
        if st.button("Добавить статью"):
            res = create_dds(user(), code, dname)
            show_sql(res.sql_log)
            st.success(res.message) if res.ok else st.error(res.message)
        del_code = st.selectbox("Удалить статью", [r["code"] for r in list_dds()])
        if st.button("Удалить выбранную"):
            res = delete_dds(user(), del_code)
            show_sql(res.sql_log)
            st.success(res.message) if res.ok else st.error(res.message)
        st.dataframe([dict(r) for r in list_dds()], use_container_width=True, hide_index=True)
        st.caption("Удаление DDS-01 отклонится — на неё ссылается PL-246.")


def page_menu() -> None:
    role = ROLES[user()]
    st.title(f"Меню: {role}")
    st.success(st.session_state.get("session_msg", "Сеанс открыт."))

    if role == "бухгалтер":
        ui_accountant()
    elif role == "согласующий":
        ui_approver()
    elif role == "казначей":
        ui_treasurer()
    elif role == "администратор":
        ui_admin()

    st.divider()
    if st.button("Выйти"):
        logout()
        st.rerun()


if st.session_state.user is None:
    page_login()
else:
    page_menu()