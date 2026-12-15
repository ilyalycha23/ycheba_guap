# -*- coding: utf-8 -*-
"""ИСУП — пилотный контур (UI). Логика и SQL — в data_layer.py."""
from __future__ import annotations

import streamlit as st

from data_layer import ROLES, authenticate, create_kontagent, create_payment, init_db, list_kontagent_options, list_kontagents, list_payments

st.set_page_config(page_title="ИС учёта платежей", layout="wide")
init_db()

if "user" not in st.session_state:
    st.session_state.user = None
if "sql_log" not in st.session_state:
    st.session_state.sql_log = []


def logout():
    st.session_state.user = None
    st.session_state.sql_log = []


def page_login():
    st.title("Вход — ИС учёта платежей")
    login = st.text_input("Учётная запись", value="i.lavreshin")
    role_hint = ROLES.get(login.strip(), "—")
    st.caption(f"Роль в пилоте: {role_hint}")
    if st.button("Войти", type="primary"):
        res = authenticate(login)
        if res.ok:
            st.session_state.user = login.strip()
            st.session_state.session_msg = res.message
            st.rerun()
        st.error(res.message)


def page_menu():
    user = st.session_state.user
    role = ROLES[user]
    st.title(f"Меню: {role}")
    st.success(st.session_state.get("session_msg", "Сеанс открыт."))

    if role == "бухгалтер":
        st.info("Доступны операции UC-1 (регистрация платежа) и просмотр списка.")
        tab_pay, tab_list = st.tabs(["Новый платёж", "Список платежей"])
        with tab_pay:
            page_register_payment()
        with tab_list:
            page_payment_list()
    elif role == "администратор":
        st.info("Доступны UC-6 — справочник контрагентов.")
        page_kontagents()
    else:
        st.warning("Для этой роли в пилоте пока только демонстрация меню. Войдите как i.lavreshin или admin.")

    if st.button("Выйти"):
        logout()
        st.rerun()


def page_register_payment():
    st.subheader("Регистрация платежа")
    options = list_kontagent_options()
    labels = {oid: name for oid, name in options}
    kontagent_id = st.selectbox("Контрагент", options=[o[0] for o in options], format_func=lambda x: labels[x])
    basis = st.text_input("Основание", value="Счёт-118")
    amount = st.number_input("Сумма, ₽", min_value=0.0, value=120000.0, step=1000.0)
    dds = st.text_input("Статья ДДС", value="Услуги связи")
    cfo = st.text_input("ЦФО", value="ФЭС-1")

    if st.button("Сохранить", type="primary"):
        res = create_payment(kontagent_id, basis, amount, dds, cfo)
        st.session_state.sql_log = res.sql_log
        if res.ok:
            st.success(res.message)
        else:
            st.error(res.message)

    if st.session_state.sql_log:
        with st.expander("Обмен со слоем (как на рис. 6)"):
            st.code("\n".join(st.session_state.sql_log), language="sql")

    page_payment_list(compact=True)


def page_payment_list(compact: bool = False):
    if not compact:
        st.subheader("Список платежей")
    rows, read_log = list_payments(["на согласовании", "к оплате", "оплачен"])
    if not rows:
        st.caption("Список пуст.")
        return
    data = [
        {
            "№": r["id"],
            "Основание": r["basis"],
            "Контрагент": r["kontagent_name"],
            "Сумма": f"{r['amount']:,.0f}".replace(",", " "),
            "Статус": r["status"],
        }
        for r in rows
    ]
    st.dataframe(data, use_container_width=True, hide_index=True)
    if not compact:
        with st.expander("SELECT списка"):
            st.code("\n".join(read_log), language="sql")


def page_kontagents():
    st.subheader("Справочник контрагентов")
    inn = st.text_input("ИНН", value="7816123456")
    name = st.text_input("Наименование", value='ООО «БалтТранс»')
    if st.button("Сохранить контрагента", type="primary"):
        res = create_kontagent(inn, name)
        if res.ok:
            st.success(res.message)
        else:
            st.error(res.message)
        if res.sql_log:
            with st.expander("SQL"):
                st.code("\n".join(res.sql_log), language="sql")

    rows = list_kontagents()
    st.dataframe(
        [{"id": r["id"], "ИНН": r["inn"], "Наименование": r["name"]} for r in rows],
        use_container_width=True,
        hide_index=True,
    )


if st.session_state.user is None:
    page_login()
else:
    page_menu()