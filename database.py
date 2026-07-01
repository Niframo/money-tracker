# database.py - слой доступа к данным (работа с базой данных SQLite)
# --------------------------------------------------------------------------
# Этот модуль полностью отвечает за хранение данных: создаёт таблицы,
# заполняет справочники значениями по умолчанию и выполняет операции
# CRUD (создание, чтение, обновление, удаление). Здесь НЕТ графического
# интерфейса - модуль можно использовать и тестировать отдельно.

# sqlite3 - встроенная в Python библиотека для работы с базой SQLite
import sqlite3
# типы для аннотаций (подсказки, что возвращает функция)
from typing import List, Optional, Tuple

# импортируем классы-контейнеры из соседнего модуля models.py
from models import Account, Category, Transaction, Budget


# Класс Database инкапсулирует (прячет внутри себя) всю работу с БД.
# Остальные модули вызывают его методы и не знают деталей SQL.
class Database:

    # Конструктор: выполняется при создании объекта Database(...)
    def __init__(self, path: str = "moneytracker.db"):
        self.path = path
        # открываем (или создаём) файл базы данных;
        # check_same_thread=False нужно для совместимости с потоком интерфейса
        self.conn = sqlite3.connect(path, check_same_thread=False)
        # row_factory = sqlite3.Row позволяет обращаться к полям по имени: row["name"]
        self.conn.row_factory = sqlite3.Row
        # включаем поддержку внешних ключей
        self.conn.execute("PRAGMA foreign_keys = ON")
        # создаём таблицы (если их ещё нет) и наполняем справочники
        self.create_schema()
        self.seed_defaults()

    # ---------- создание структуры базы данных ----------
    def create_schema(self) -> None:
        cur = self.conn.cursor()
        # executescript выполняет сразу несколько SQL-команд.
        cur.executescript(
            """
            -- таблица счетов
            CREATE TABLE IF NOT EXISTS accounts (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,   -- первичный ключ
                name          TEXT    NOT NULL UNIQUE,             -- имя уникально
                start_balance REAL    NOT NULL DEFAULT 0           -- начальный остаток
            );

            -- таблица категорий
            CREATE TABLE IF NOT EXISTS categories (
                id   INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT    NOT NULL,
                kind TEXT    NOT NULL CHECK (kind IN ('income', 'expense')), -- только доход/расход
                UNIQUE (name, kind)                                -- нет повторов по паре имя+тип
            );

            -- таблица операций (главная)
            CREATE TABLE IF NOT EXISTS transactions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id  INTEGER NOT NULL REFERENCES accounts(id)   ON DELETE CASCADE, -- FK на счёт
                category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE, -- FK на категорию
                amount      REAL    NOT NULL CHECK (amount > 0),  -- сумма строго положительна
                op_date     TEXT    NOT NULL,                     -- дата 'ГГГГ-ММ-ДД'
                note        TEXT    DEFAULT ''
            );

            -- таблица бюджетных лимитов
            CREATE TABLE IF NOT EXISTS budgets (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                category_id  INTEGER NOT NULL UNIQUE REFERENCES categories(id) ON DELETE CASCADE, -- 1 лимит на категорию
                limit_amount REAL    NOT NULL CHECK (limit_amount >= 0)
            );
            """
        )
        # commit сохраняет изменения в файле базы
        self.conn.commit()

    # Наполнение справочников значениями по умолчанию при первом запуске
    def seed_defaults(self) -> None:
        cur = self.conn.cursor()
        # если счетов ещё нет - добавляем счёт «Наличные»
        if cur.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO accounts (name, start_balance) VALUES (?, ?)",
                ("Наличные", 0.0),
            )
        # если категорий ещё нет - добавляем стандартный набор
        if cur.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0:
            expenses = ["Продукты", "Транспорт", "Жильё", "Развлечения", "Здоровье"]
            incomes = ["Зарплата", "Подработка", "Подарок"]
            # executemany вставляет сразу несколько строк
            cur.executemany(
                "INSERT INTO categories (name, kind) VALUES (?, 'expense')",
                [(n,) for n in expenses],
            )
            cur.executemany(
                "INSERT INTO categories (name, kind) VALUES (?, 'income')",
                [(n,) for n in incomes],
            )
        self.conn.commit()

    # ---------- методы работы со счетами ----------

    # Добавить новый счёт; возвращает id созданной записи
    def add_account(self, name: str, start_balance: float = 0.0) -> int:
        cur = self.conn.execute(
            "INSERT INTO accounts (name, start_balance) VALUES (?, ?)",
            (name, start_balance),
        )
        self.conn.commit()
        return cur.lastrowid  # id только что вставленной строки

    # Получить список всех счетов (как объекты Account)
    def get_accounts(self) -> List[Account]:
        rows = self.conn.execute(
            "SELECT id, name, start_balance FROM accounts ORDER BY name"
        ).fetchall()
        # преобразуем строки БД в объекты Account
        return [Account(r["id"], r["name"], r["start_balance"]) for r in rows]

    # Удалить счёт по id (его операции удалятся каскадно)
    def delete_account(self, account_id: int) -> None:
        self.conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
        self.conn.commit()

    # Вычислить текущий баланс счёта: начальный остаток + доходы - расходы
    def account_balance(self, account_id: int) -> float:
        # берём начальный остаток счёта
        row = self.conn.execute(
            "SELECT start_balance FROM accounts WHERE id = ?", (account_id,)
        ).fetchone()
        if row is None:            # если счёта нет - баланс 0
            return 0.0
        balance = row["start_balance"]
        # берём все операции этого счёта вместе с типом их категории
        rows = self.conn.execute(
            """
            SELECT c.kind AS kind, t.amount AS amount
            FROM transactions t
            JOIN categories c ON c.id = t.category_id
            WHERE t.account_id = ?
            """,
            (account_id,),
        ).fetchall()
        # доход прибавляем, расход вычитаем
        for r in rows:
            balance += r["amount"] if r["kind"] == "income" else -r["amount"]
        return balance

    # ---------- методы работы с категориями ----------

    # Добавить категорию; kind = 'income' или 'expense'
    def add_category(self, name: str, kind: str) -> int:
        cur = self.conn.execute(
            "INSERT INTO categories (name, kind) VALUES (?, ?)", (name, kind)
        )
        self.conn.commit()
        return cur.lastrowid

    # Получить категории; если указан kind - только этого типа
    def get_categories(self, kind: Optional[str] = None) -> List[Category]:
        if kind:  # запрошены категории конкретного типа
            rows = self.conn.execute(
                "SELECT id, name, kind FROM categories WHERE kind = ? ORDER BY name",
                (kind,),
            ).fetchall()
        else:     # запрошены все категории
            rows = self.conn.execute(
                "SELECT id, name, kind FROM categories ORDER BY kind, name"
            ).fetchall()
        return [Category(r["id"], r["name"], r["kind"]) for r in rows]

    # Удалить категорию по id (связанные операции удалятся каскадно)
    def delete_category(self, category_id: int) -> None:
        self.conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        self.conn.commit()

    # ---------- методы работы с операциями ----------

    # Добавить операцию; принимает готовый объект Transaction
    def add_transaction(self, tr: Transaction) -> int:
        cur = self.conn.execute(
            "INSERT INTO transactions (account_id, category_id, amount, op_date, note) "
            "VALUES (?, ?, ?, ?, ?)",
            (tr.account_id, tr.category_id, tr.amount, tr.op_date, tr.note),
        )
        self.conn.commit()
        return cur.lastrowid

    # Получить операции с расшифровкой счёта и категории.
    # Если заданы start и end - только за этот период.
    # Каждый элемент результата: (id, дата, тип, категория, счёт, сумма, примечание)
    def get_transactions(
        self, start: Optional[str] = None, end: Optional[str] = None
    ) -> List[Tuple]:
        # базовый запрос с соединением трёх таблиц (операции + категории + счета)
        query = (
            """
            SELECT t.id, t.op_date, c.kind, c.name AS category, a.name AS account,
                   t.amount, t.note
            FROM transactions t
            JOIN categories c ON c.id = t.category_id
            JOIN accounts   a ON a.id = t.account_id
            """
        )
        params: list = []
        # если задан период - добавляем условие фильтрации по дате
        if start and end:
            query += " WHERE t.op_date BETWEEN ? AND ?"
            params = [start, end]
        # сортируем: сначала новые операции
        query += " ORDER BY t.op_date DESC, t.id DESC"
        rows = self.conn.execute(query, params).fetchall()
        # превращаем строки БД в обычные кортежи для интерфейса
        return [
            (r["id"], r["op_date"], r["kind"], r["category"], r["account"],
             r["amount"], r["note"])
            for r in rows
        ]

    # Удалить операцию по id
    def delete_transaction(self, tr_id: int) -> None:
        self.conn.execute("DELETE FROM transactions WHERE id = ?", (tr_id,))
        self.conn.commit()

    # ---------- методы работы с бюджетами ----------

    # Задать (или обновить) лимит по категории.
    # ON CONFLICT ... DO UPDATE - если лимит для категории уже есть, он обновится
    def set_budget(self, category_id: int, limit_amount: float) -> None:
        self.conn.execute(
            "INSERT INTO budgets (category_id, limit_amount) VALUES (?, ?) "
            "ON CONFLICT(category_id) DO UPDATE SET limit_amount = excluded.limit_amount",
            (category_id, limit_amount),
        )
        self.conn.commit()

    # Получить все заданные бюджетные лимиты
    def get_budgets(self) -> List[Budget]:
        rows = self.conn.execute(
            "SELECT id, category_id, limit_amount FROM budgets"
        ).fetchall()
        return [Budget(r["id"], r["category_id"], r["limit_amount"]) for r in rows]

    # Закрыть соединение с базой (вызывается при выходе из приложения)
    def close(self) -> None:
        self.conn.close()
