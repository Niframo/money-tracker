# gui.py - графический интерфейс приложения на библиотеке tkinter
# --------------------------------------------------------------------------
# Здесь строится всё, что видит пользователь: главное окно с четырьмя
# вкладками (Операции, Отчёты, Справочники, Бюджет). Данные берутся из
# модуля database, а расчёты - из модуля analytics. Каждая вкладка
# оформлена отдельным классом, чтобы код было проще читать.

# tkinter - стандартная библиотека Python для оконного интерфейса
import tkinter as tk
# ttk - «современные» виджеты; messagebox - всплывающие окна с сообщениями
from tkinter import ttk, messagebox
from datetime import date

from database import Database
from models import Transaction
import analytics


# ==========================================================================
# Главное окно приложения. Наследуется от tk.Tk (корневое окно).
# ==========================================================================
class MoneyTrackerApp(tk.Tk):

    def __init__(self, db: Database):
        super().__init__()               # инициализируем базовое окно tkinter
        self.db = db                     # сохраняем ссылку на базу данных
        # заголовок и размеры окна
        self.title("MoneyTracker - личный финансовый менеджер")
        self.geometry("820x560")
        self.minsize(720, 500)           # минимальный размер, меньше которого нельзя

        # верхняя полоса с текущим балансом
        self._build_balance_bar()

        # Notebook - виджет с вкладками
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        # создаём четыре вкладки (каждая - свой класс) и передаём им ссылку на окно
        self.tab_operations = OperationsTab(self.notebook, self)
        self.tab_reports = ReportsTab(self.notebook, self)
        self.tab_refs = ReferenceTab(self.notebook, self)
        self.tab_budget = BudgetTab(self.notebook, self)

        # добавляем вкладки в Notebook с подписями
        self.notebook.add(self.tab_operations, text="Операции")
        self.notebook.add(self.tab_reports, text="Отчёты")
        self.notebook.add(self.tab_refs, text="Справочники")
        self.notebook.add(self.tab_budget, text="Бюджет")

        # первичное заполнение всех вкладок данными
        self.refresh_all()

    # Построение верхней полосы с надписью «Текущий баланс»
    def _build_balance_bar(self):
        bar = ttk.Frame(self, padding=(10, 8))
        bar.pack(fill="x")
        ttk.Label(bar, text="Текущий баланс:", font=("Segoe UI", 11)).pack(side="left")
        # StringVar - переменная, связанная с надписью; меняем её - меняется текст
        self.balance_var = tk.StringVar(value="0.00 ₽")
        ttk.Label(bar, textvariable=self.balance_var,
                  font=("Segoe UI", 13, "bold"), foreground="#1b6e3c").pack(side="left", padx=8)

    # Пересчитать и показать общий баланс (пробел как разделитель тысяч)
    def refresh_balance(self):
        self.balance_var.set(f"{analytics.total_balance(self.db):,.2f} ₽".replace(",", " "))

    # Обновить сразу всё: баланс и содержимое вкладок
    def refresh_all(self):
        self.refresh_balance()
        self.tab_operations.refresh()
        self.tab_refs.refresh()
        self.tab_budget.refresh()


# ==========================================================================
# Вкладка «Операции»: форма ввода новой операции + таблица истории
# ==========================================================================
class OperationsTab(ttk.Frame):

    def __init__(self, master, app: MoneyTrackerApp):
        super().__init__(master, padding=10)
        self.app = app                   # ссылка на главное окно
        self.db = app.db                 # ссылка на базу данных

        # --- рамка с формой ввода новой операции ---
        form = ttk.LabelFrame(self, text="Новая операция", padding=10)
        form.pack(fill="x")

        # выбор типа операции: расход или доход (радиокнопки)
        ttk.Label(form, text="Тип:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.kind_var = tk.StringVar(value="expense")   # по умолчанию - расход
        ttk.Radiobutton(form, text="Расход", variable=self.kind_var, value="expense",
                        command=self._reload_categories).grid(row=0, column=1, sticky="w")
        ttk.Radiobutton(form, text="Доход", variable=self.kind_var, value="income",
                        command=self._reload_categories).grid(row=0, column=2, sticky="w")

        # выпадающий список счетов
        ttk.Label(form, text="Счёт:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        self.account_cb = ttk.Combobox(form, state="readonly", width=22)
        self.account_cb.grid(row=1, column=1, columnspan=2, sticky="w")

        # выпадающий список категорий (зависит от выбранного типа)
        ttk.Label(form, text="Категория:").grid(row=2, column=0, sticky="w", padx=4, pady=4)
        self.category_cb = ttk.Combobox(form, state="readonly", width=22)
        self.category_cb.grid(row=2, column=1, columnspan=2, sticky="w")

        # поле ввода суммы
        ttk.Label(form, text="Сумма:").grid(row=3, column=0, sticky="w", padx=4, pady=4)
        self.amount_entry = ttk.Entry(form, width=24)
        self.amount_entry.grid(row=3, column=1, columnspan=2, sticky="w")

        # поле ввода даты (по умолчанию - сегодня)
        ttk.Label(form, text="Дата:").grid(row=4, column=0, sticky="w", padx=4, pady=4)
        self.date_entry = ttk.Entry(form, width=24)
        self.date_entry.insert(0, date.today().isoformat())
        self.date_entry.grid(row=4, column=1, columnspan=2, sticky="w")

        # поле ввода примечания
        ttk.Label(form, text="Примечание:").grid(row=5, column=0, sticky="w", padx=4, pady=4)
        self.note_entry = ttk.Entry(form, width=24)
        self.note_entry.grid(row=5, column=1, columnspan=2, sticky="w")

        # кнопка добавления операции; command - функция, вызываемая при нажатии
        ttk.Button(form, text="Добавить операцию",
                   command=self.add_operation).grid(row=6, column=1, pady=8, sticky="w")

        # --- таблица истории операций ---
        table_frame = ttk.LabelFrame(self, text="История операций", padding=6)
        table_frame.pack(fill="both", expand=True, pady=(10, 0))
        # Treeview - таблица; columns - внутренние имена столбцов
        cols = ("date", "type", "category", "account", "amount", "note")
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings", height=10)
        # заголовки и ширины столбцов
        headers = {"date": "Дата", "type": "Тип", "category": "Категория",
                   "account": "Счёт", "amount": "Сумма", "note": "Примечание"}
        widths = {"date": 90, "type": 70, "category": 130, "account": 110,
                  "amount": 100, "note": 160}
        for c in cols:
            self.tree.heading(c, text=headers[c])
            self.tree.column(c, width=widths[c], anchor="center")
        self.tree.pack(side="left", fill="both", expand=True)
        # полоса прокрутки справа от таблицы
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)

        # кнопка удаления выбранной операции
        ttk.Button(self, text="Удалить выбранную",
                   command=self.delete_operation).pack(anchor="e", pady=6)

    # Перезагрузить список категорий в зависимости от выбранного типа (доход/расход)
    def _reload_categories(self):
        cats = self.db.get_categories(self.kind_var.get())
        self._categories = cats                               # запоминаем для дальнейшего использования
        self.category_cb["values"] = [c.name for c in cats]   # показываем названия в списке
        if cats:
            self.category_cb.current(0)                        # выбираем первую категорию

    # Полностью обновить вкладку: счета, категории и таблицу
    def refresh(self):
        accounts = self.db.get_accounts()
        self._accounts = accounts
        self.account_cb["values"] = [a.name for a in accounts]
        if accounts:
            self.account_cb.current(0)
        self._reload_categories()
        self._reload_table()

    # Перезаполнить таблицу операциями из базы
    def _reload_table(self):
        # сначала очищаем таблицу от старых строк
        for item in self.tree.get_children():
            self.tree.delete(item)
        # затем добавляем все операции заново
        for row in self.db.get_transactions():
            tr_id, op_date, kind, category, account, amount, note = row
            type_text = "Доход" if kind == "income" else "Расход"
            sign = "+" if kind == "income" else "-"           # знак перед суммой
            self.tree.insert("", "end", iid=str(tr_id),
                             values=(op_date, type_text, category, account,
                                     f"{sign}{amount:,.2f}".replace(",", " "), note))

    # Обработчик кнопки «Добавить операцию»
    def add_operation(self):
        # проверяем, что сумма - корректное положительное число
        try:
            amount = float(self.amount_entry.get().replace(",", "."))
            if amount <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Ошибка", "Введите корректную положительную сумму.")
            return
        # проверяем, что есть хотя бы один счёт и категория
        if not self._accounts or not self._categories:
            messagebox.showerror("Ошибка", "Добавьте счёт и категорию в справочниках.")
            return
        # определяем выбранный счёт и категорию по индексу в выпадающем списке
        account = self._accounts[self.account_cb.current()]
        category = self._categories[self.category_cb.current()]
        # собираем объект операции и сохраняем его в базе
        tr = Transaction(None, account.id, category.id, amount,
                         self.date_entry.get().strip(), self.note_entry.get().strip())
        self.db.add_transaction(tr)
        # очищаем поля ввода суммы и примечания
        self.amount_entry.delete(0, "end")
        self.note_entry.delete(0, "end")
        # обновляем таблицу, баланс и вкладку бюджета
        self._reload_table()
        self.app.refresh_balance()
        self.app.tab_budget.refresh()

    # Обработчик кнопки «Удалить выбранную»
    def delete_operation(self):
        selected = self.tree.selection()          # какая строка выделена
        if not selected:
            messagebox.showinfo("Удаление", "Выберите операцию в списке.")
            return
        # спрашиваем подтверждение перед удалением
        if messagebox.askyesno("Подтверждение", "Удалить выбранную операцию?"):
            self.db.delete_transaction(int(selected[0]))
            self._reload_table()
            self.app.refresh_balance()
            self.app.tab_budget.refresh()


# ==========================================================================
# Вкладка «Отчёты»: сводка доходов/расходов, таблица и диаграмма по категориям
# ==========================================================================
class ReportsTab(ttk.Frame):

    def __init__(self, master, app: MoneyTrackerApp):
        super().__init__(master, padding=10)
        self.app = app
        self.db = app.db

        # --- панель выбора периода ---
        controls = ttk.Frame(self)
        controls.pack(fill="x")
        ttk.Label(controls, text="С:").pack(side="left")
        self.start_entry = ttk.Entry(controls, width=12)
        # по умолчанию период - с первого числа текущего месяца
        self.start_entry.insert(0, date.today().replace(day=1).isoformat())
        self.start_entry.pack(side="left", padx=4)
        ttk.Label(controls, text="По:").pack(side="left")
        self.end_entry = ttk.Entry(controls, width=12)
        self.end_entry.insert(0, date.today().isoformat())    # по сегодняшний день
        self.end_entry.pack(side="left", padx=4)
        ttk.Button(controls, text="Сформировать",
                   command=self.build_report).pack(side="left", padx=8)

        # строка с итогами (доходы/расходы/сальдо)
        self.summary_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.summary_var,
                  font=("Segoe UI", 11)).pack(anchor="w", pady=8)

        # нижняя часть: слева таблица, справа диаграмма
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)

        # таблица «Расходы по категориям»
        table_frame = ttk.LabelFrame(body, text="Расходы по категориям", padding=6)
        table_frame.pack(side="left", fill="both", expand=True)
        self.tree = ttk.Treeview(table_frame, columns=("cat", "sum"),
                                 show="headings", height=10)
        self.tree.heading("cat", text="Категория")
        self.tree.heading("sum", text="Сумма")
        self.tree.column("cat", width=160)
        self.tree.column("sum", width=110, anchor="e")
        self.tree.pack(fill="both", expand=True)

        # область для диаграммы (рисуем вручную на Canvas)
        chart_frame = ttk.LabelFrame(body, text="Диаграмма", padding=6)
        chart_frame.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.canvas = tk.Canvas(chart_frame, bg="white", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

    # Сформировать отчёт за выбранный период
    def build_report(self):
        start, end = self.start_entry.get().strip(), self.end_entry.get().strip()
        # считаем итоговые доходы и расходы и показываем их строкой
        income, expense = analytics.income_expense_totals(self.db, start, end)
        self.summary_var.set(
            f"Доходы: {income:,.2f} ₽    Расходы: {expense:,.2f} ₽    "
            f"Сальдо: {income - expense:,.2f} ₽".replace(",", " ")
        )
        # получаем суммы расходов по категориям
        data = analytics.sum_by_category(self.db, "expense", start, end)
        # очищаем и заново заполняем таблицу
        for item in self.tree.get_children():
            self.tree.delete(item)
        for name, total in data:
            self.tree.insert("", "end", values=(name, f"{total:,.2f}".replace(",", " ")))
        # рисуем диаграмму
        self._draw_chart(data)

    # Нарисовать горизонтальную столбчатую диаграмму расходов
    def _draw_chart(self, data):
        self.canvas.delete("all")                 # стираем прежний рисунок
        if not data:                              # если данных нет - пишем об этом
            self.canvas.create_text(120, 60, text="Нет данных", fill="#888")
            return
        # палитра цветов для столбцов
        palette = ["#3a86ff", "#ff6b6b", "#ffd166", "#06d6a0",
                   "#8338ec", "#fb5607", "#118ab2"]
        max_val = max(v for _, v in data)          # максимум - для масштабирования
        x0, top, bar_h, gap = 110, 20, 22, 12      # параметры расположения столбцов
        # рисуем не более 7 столбцов
        for i, (name, val) in enumerate(data[:7]):
            y = top + i * (bar_h + gap)            # вертикальная позиция столбца
            width = int((val / max_val) * 200) if max_val else 0   # длина пропорциональна сумме
            color = palette[i % len(palette)]      # цвет по кругу из палитры
            self.canvas.create_rectangle(x0, y, x0 + width, y + bar_h, fill=color, outline="")
            # подпись категории слева от столбца
            self.canvas.create_text(x0 - 6, y + bar_h / 2, text=name,
                                    anchor="e", font=("Segoe UI", 9))
            # подпись суммы справа от столбца
            self.canvas.create_text(x0 + width + 6, y + bar_h / 2,
                                    text=f"{val:,.0f}".replace(",", " "),
                                    anchor="w", font=("Segoe UI", 9))


# ==========================================================================
# Вкладка «Справочники»: управление списками счетов и категорий
# ==========================================================================
class ReferenceTab(ttk.Frame):

    def __init__(self, master, app: MoneyTrackerApp):
        super().__init__(master, padding=10)
        self.app = app
        self.db = app.db

        # --- левая часть: счета ---
        acc_frame = ttk.LabelFrame(self, text="Счета", padding=8)
        acc_frame.pack(side="left", fill="both", expand=True)
        self.acc_list = tk.Listbox(acc_frame, height=10)     # список счетов
        self.acc_list.pack(fill="both", expand=True)
        acc_form = ttk.Frame(acc_frame)
        acc_form.pack(fill="x", pady=6)
        self.acc_name = ttk.Entry(acc_form, width=16)        # поле для имени нового счёта
        self.acc_name.pack(side="left")
        ttk.Button(acc_form, text="Добавить", command=self.add_account).pack(side="left", padx=4)
        ttk.Button(acc_frame, text="Удалить выбранный",
                   command=self.delete_account).pack(anchor="e")

        # --- правая часть: категории ---
        cat_frame = ttk.LabelFrame(self, text="Категории", padding=8)
        cat_frame.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.cat_list = tk.Listbox(cat_frame, height=10)     # список категорий
        self.cat_list.pack(fill="both", expand=True)
        cat_form = ttk.Frame(cat_frame)
        cat_form.pack(fill="x", pady=6)
        self.cat_name = ttk.Entry(cat_form, width=14)        # поле для имени новой категории
        self.cat_name.pack(side="left")
        # выбор типа новой категории
        self.cat_kind = ttk.Combobox(cat_form, state="readonly", width=8,
                                     values=["Расход", "Доход"])
        self.cat_kind.current(0)
        self.cat_kind.pack(side="left", padx=4)
        ttk.Button(cat_form, text="Добавить", command=self.add_category).pack(side="left")
        ttk.Button(cat_frame, text="Удалить выбранную",
                   command=self.delete_category).pack(anchor="e")

    # Обновить оба списка (счета и категории) из базы
    def refresh(self):
        # список счетов с их текущим балансом
        self.acc_list.delete(0, "end")
        self._accounts = self.db.get_accounts()
        for a in self._accounts:
            self.acc_list.insert("end", f"{a.name}  ({self.db.account_balance(a.id):,.2f} ₽)".replace(",", " "))
        # список категорий с пометкой доход/расход
        self.cat_list.delete(0, "end")
        self._categories = self.db.get_categories()
        for c in self._categories:
            tag = "доход" if c.kind == "income" else "расход"
            self.cat_list.insert("end", f"{c.name}  [{tag}]")

    # Добавить новый счёт
    def add_account(self):
        name = self.acc_name.get().strip()
        if not name:                       # пустое имя не добавляем
            return
        try:
            self.db.add_account(name)
        except Exception:                  # имя должно быть уникальным
            messagebox.showerror("Ошибка", "Счёт с таким именем уже существует.")
            return
        self.acc_name.delete(0, "end")     # очищаем поле ввода
        self.app.refresh_all()             # обновляем всё приложение

    # Удалить выбранный счёт (с подтверждением)
    def delete_account(self):
        sel = self.acc_list.curselection()
        if not sel:
            return
        if messagebox.askyesno("Подтверждение", "Удалить счёт и все его операции?"):
            self.db.delete_account(self._accounts[sel[0]].id)
            self.app.refresh_all()

    # Добавить новую категорию
    def add_category(self):
        name = self.cat_name.get().strip()
        if not name:
            return
        # переводим выбранный русский тип в значение для базы
        kind = "income" if self.cat_kind.get() == "Доход" else "expense"
        try:
            self.db.add_category(name, kind)
        except Exception:
            messagebox.showerror("Ошибка", "Такая категория уже существует.")
            return
        self.cat_name.delete(0, "end")
        self.app.refresh_all()

    # Удалить выбранную категорию (с подтверждением)
    def delete_category(self):
        sel = self.cat_list.curselection()
        if not sel:
            return
        if messagebox.askyesno("Подтверждение", "Удалить категорию и связанные операции?"):
            self.db.delete_category(self._categories[sel[0]].id)
            self.app.refresh_all()


# ==========================================================================
# Вкладка «Бюджет»: установка месячных лимитов и контроль их исполнения
# ==========================================================================
class BudgetTab(ttk.Frame):

    def __init__(self, master, app: MoneyTrackerApp):
        super().__init__(master, padding=10)
        self.app = app
        self.db = app.db

        # --- форма установки лимита ---
        form = ttk.LabelFrame(self, text="Лимит по категории (на месяц)", padding=10)
        form.pack(fill="x")
        ttk.Label(form, text="Категория:").grid(row=0, column=0, padx=4, pady=4, sticky="w")
        self.cat_cb = ttk.Combobox(form, state="readonly", width=20)   # список категорий расходов
        self.cat_cb.grid(row=0, column=1, padx=4)
        ttk.Label(form, text="Лимит:").grid(row=0, column=2, padx=4, sticky="w")
        self.limit_entry = ttk.Entry(form, width=12)                   # поле суммы лимита
        self.limit_entry.grid(row=0, column=3, padx=4)
        ttk.Button(form, text="Сохранить", command=self.save_budget).grid(row=0, column=4, padx=6)

        # --- таблица исполнения бюджета ---
        table_frame = ttk.LabelFrame(self, text="Исполнение бюджета за текущий месяц", padding=6)
        table_frame.pack(fill="both", expand=True, pady=(10, 0))
        self.tree = ttk.Treeview(table_frame, columns=("cat", "limit", "spent", "state"),
                                 show="headings", height=10)
        # настраиваем заголовки и ширины столбцов
        for c, txt, w in (("cat", "Категория", 160), ("limit", "Лимит", 100),
                          ("spent", "Потрачено", 100), ("state", "Статус", 140)):
            self.tree.heading(c, text=txt)
            self.tree.column(c, width=w, anchor="center")
        self.tree.pack(fill="both", expand=True)
        # цветовые метки: красный для превышения, зелёный для нормы
        self.tree.tag_configure("over", foreground="#c0392b")
        self.tree.tag_configure("ok", foreground="#1b6e3c")

    # Обновить список категорий и таблицу исполнения бюджета
    def refresh(self):
        # в выпадающий список берём только категории расходов
        self._exp_categories = self.db.get_categories("expense")
        self.cat_cb["values"] = [c.name for c in self._exp_categories]
        if self._exp_categories:
            self.cat_cb.current(0)
        # очищаем таблицу
        for item in self.tree.get_children():
            self.tree.delete(item)
        # заполняем таблицу статусом бюджета за текущий месяц
        today = date.today()
        for row in analytics.budget_status(self.db, today.year, today.month):
            state = "Превышен" if row["exceeded"] else "В пределах"
            tag = "over" if row["exceeded"] else "ok"          # цвет строки
            self.tree.insert("", "end", tags=(tag,), values=(
                row["category"],
                f"{row['limit']:,.2f}".replace(",", " "),
                f"{row['spent']:,.2f}".replace(",", " "),
                state,
            ))

    # Сохранить лимит по выбранной категории
    def save_budget(self):
        if not self._exp_categories:            # нет категорий - нечего сохранять
            return
        # проверяем, что лимит - число
        try:
            limit = float(self.limit_entry.get().replace(",", "."))
        except ValueError:
            messagebox.showerror("Ошибка", "Введите числовое значение лимита.")
            return
        category = self._exp_categories[self.cat_cb.current()]   # выбранная категория
        self.db.set_budget(category.id, limit)                   # сохраняем лимит в базе
        self.limit_entry.delete(0, "end")
        self.refresh()                                           # обновляем таблицу
