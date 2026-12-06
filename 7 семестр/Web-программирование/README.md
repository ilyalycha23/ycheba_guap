# ⚡ Web-программирование

> Полноценный веб-проект **Signalboard** на современном стеке. Каждая лаба — следующий этап одного приложения.

## 🗺 Карта лабораторных

| Лаба | Тема |
|------|------|
| `lab1` | Создание проекта Next.js, React, TypeScript, App Router |
| `lab2` | Структура приложения и проектирование авторизации |
| `lab3` | Клиентская часть: фото и модальные окна |
| `lab4` | Адаптивность клиентской части |
| `lab5` | PostgreSQL и Prisma ORM |
| `lab6` | Серверная авторизация |
| `lab7` | Сборка клиента с сервером и тестирование |

В каждой папке:

```
labN/
├── signalboard/          # код приложения на этом этапе
├── ЛР*_Веб_Лаврешин.pdf  # отчёт
└── …задание…             # методичка
```

У проекта свой README: `labN/signalboard/README.md`.

## 🛠 Стек (актуальная версия — `lab7`)

| Технология | Роль |
|------------|------|
| ⚛️ **Next.js** (App Router) | фреймворк |
| 💙 **React** + **TypeScript** | UI |
| 🐘 **PostgreSQL** + **Prisma** | данные |
| ✅ **Vitest** + **Playwright** | unit и e2e |

Полезные скрипты из `lab7/signalboard`:

```bash
npm run dev          # разработка
npm run db:migrate   # миграции Prisma
npm run test:unit    # unit-тесты
npm run test:e2e     # e2e
npm run check:final  # lint + тесты + build
```

---

## 🧭 Навигация

← [7️⃣ 7 семестр](../README.md)
