# analytics.py - аналитический модуль (расчёты и отчёты)
# --------------------------------------------------------------------------
# Здесь собраны функции, которые считают итоговые показатели на основе
# данных из базы: общий баланс, суммы по категориям, доходы/расходы за
# период и статус исполнения бюджета. Интерфейса здесь тоже нет -
# только вычисления, которые вызывает gui.py.

# date нужен для вычисления границ месяца
from datetime import date
from typing import Dict, List, Tuple

from database import Database


# Общий баланс по всем счетам сразу.
# Складываем балансы каждого отдельного счёта.
def total_balance(db: Database) -> float:
    return sum(db.account_balance(a.id) for a in db.get_accounts())


# Сумма операций по категориям заданного типа за период.
# Возвращает список пар (название категории, сумма), от большего к меньшему.
def sum_by_category(db: Database, kind: str, start: str, end: str) -> List[Tuple[str, float]]:
    rows = db.conn.execute(
        # группируем операции по категории и суммируем
        """
        SELECT c.name AS name, SUM(t.amount) AS total
        FROM transactions t
        JOIN categories c ON c.id = t.category_id
        WHERE c.kind = ? AND t.op_date BETWEEN ? AND ?
        GROUP BY c.id
        ORDER BY total DESC
        """,
        (kind, start, end),
    ).fetchall()
    return [(r["name"], r["total"]) for r in rows]


# Итоговые суммы доходов и расходов за период.
# Возвращает кортеж (сумма_доходов, сумма_расходов).
def income_expense_totals(db: Database, start: str, end: str) -> Tuple[float, float]:
    # сумма всех доходов за период (COALESCE подставит 0, если операций нет)
    income = db.conn.execute(
        "SELECT COALESCE(SUM(t.amount), 0) FROM transactions t "
        "JOIN categories c ON c.id = t.category_id "
        "WHERE c.kind = 'income' AND t.op_date BETWEEN ? AND ?",
        (start, end),
    ).fetchone()[0]
    # сумма всех расходов за период
    expense = db.conn.execute(
        "SELECT COALESCE(SUM(t.amount), 0) FROM transactions t "
        "JOIN categories c ON c.id = t.category_id "
        "WHERE c.kind = 'expense' AND t.op_date BETWEEN ? AND ?",
        (start, end),
    ).fetchone()[0]
    return income, expense


# Статус выполнения бюджета по категориям за указанный месяц.
# Для каждого лимита считаем, сколько уже потрачено, и превышен ли он.
def budget_status(db: Database, year: int, month: int) -> List[Dict]:
    # начало месяца, например '2026-06-01'
    start = date(year, month, 1).isoformat()
    # начало следующего месяца (для декабря переходим на январь следующего года)
    end = date(year + (month == 12), (month % 12) + 1, 1).isoformat()
    result: List[Dict] = []
    # перебираем все заданные лимиты
    for b in db.get_budgets():
        # получаем название категории по её id
        cat = db.conn.execute(
            "SELECT name FROM categories WHERE id = ?", (b.category_id,)
        ).fetchone()
        if cat is None:            # категория удалена - пропускаем
            continue
        # сколько потрачено по этой категории за месяц
        spent = db.conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM transactions "
            "WHERE category_id = ? AND op_date >= ? AND op_date < ?",
            (b.category_id, start, end),
        ).fetchone()[0]
        # собираем результат в словарь
        result.append(
            {
                "category": cat["name"],
                "limit": b.limit_amount,
                "spent": spent,
                "exceeded": spent > b.limit_amount,  # True, если лимит превышен
            }
        )
    return result
