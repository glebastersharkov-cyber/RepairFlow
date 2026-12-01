"""Графический интерфейс журнала ремонтных заявок RepairFlow."""
import argparse
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from database import Database, STATUSES, DEFAULT_DB

BG = '#edf2f7'
INK = '#182b42'
MUTED = '#52677c'
ACCENT = '#2367a7'
WHITE = '#ffffff'


class RepairFlow:
    def __init__(self, root, database):
        self.root = root
        self.db = database
        self.search = tk.StringVar()
        self.filter = tk.StringVar(value='Все')
        self.sort_by = 'id'
        self.descending = True
        self.feedback = tk.StringVar(value='Выберите заявку или создайте новую.')
        self.stats = {status: tk.StringVar(value='0') for status in STATUSES}
        root.title('RepairFlow | Сервисная мастерская')
        root.geometry('1120x700')
        root.minsize(1000, 620)
        root.configure(bg=BG)
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.setup_styles()
        self.build()
        root.bind('<Control-n>', lambda _: self.new_order())
        root.bind('<Control-f>', lambda _: self.search_entry.focus_set())
        root.bind('<F1>', lambda _: self.help())
        self.refresh()

    def setup_styles(self):
        style = ttk.Style(self.root)
        style.theme_use('clam')
        style.configure('.', font=('Arial', 11), foreground=INK)
        style.configure('TFrame', background=BG)
        style.configure('TLabel', background=BG, foreground=INK)
        style.configure('TButton', padding=(12, 9), background=WHITE)
        style.configure('Accent.TButton', background=ACCENT, foreground=WHITE)
        style.map('Accent.TButton', background=[('disabled', '#c4cdd7'), ('active', '#174e83')],
                  foreground=[('disabled', '#657487')])
        style.configure('Danger.TButton', foreground='#a12626')
        style.map('Danger.TButton', foreground=[('disabled', '#8995a2')],
                  background=[('active', '#fbe5e5')])
        style.configure('Treeview', background=WHITE, fieldbackground=WHITE, rowheight=36,
                        borderwidth=0, font=('Arial', 11))
        style.configure('Treeview.Heading', background='#dce6f1', padding=8, font=('Arial', 10, 'bold'))
        style.map('Treeview', background=[('selected', '#d2e6fb')], foreground=[('selected', INK)])

    def build(self):
        header = tk.Frame(self.root, bg='#173451', padx=26, pady=16)
        header.pack(fill='x')
        tk.Label(header, text='RepairFlow', font=('Arial', 23, 'bold'), bg='#173451', fg=WHITE).pack(side='left')
        tk.Label(header, text='Журнал сервисной мастерской', font=('Arial', 12), bg='#173451',
                 fg='#c5d8ea').pack(side='left', padx=20)
        ttk.Button(header, text='Справка  F1', command=self.help).pack(side='right')
        body = ttk.Frame(self.root, padding=(24, 18))
        body.pack(fill='both', expand=True)
        cards = ttk.Frame(body)
        cards.pack(fill='x', pady=(0, 18))
        for i, status in enumerate(STATUSES):
            cards.columnconfigure(i, weight=1, uniform='cards')
            card = tk.Frame(cards, bg=WHITE, padx=16, pady=10, highlightthickness=1,
                            highlightbackground='#d7e1eb')
            card.grid(row=0, column=i, sticky='ew', padx=(0, 8 if i < 3 else 0))
            tk.Label(card, text=status, bg=WHITE, fg=MUTED, font=('Arial', 11)).pack(anchor='w')
            tk.Label(card, textvariable=self.stats[status], bg=WHITE, fg=INK,
                     font=('Arial', 24, 'bold')).pack(anchor='w')
        toolbar = ttk.Frame(body)
        toolbar.pack(fill='x', pady=(0, 12))
        ttk.Button(toolbar, text='+ Новая заявка', style='Accent.TButton', command=self.new_order).pack(side='left')
        ttk.Label(toolbar, text='Поиск:').pack(side='left', padx=(18, 6))
        self.search_entry = ttk.Entry(toolbar, textvariable=self.search, width=23)
        self.search_entry.pack(side='left', fill='x', expand=True, ipady=5)
        self.search.trace_add('write', lambda *_: self.refresh())
        ttk.Label(toolbar, text='Статус:').pack(side='left', padx=(14, 6))
        combo = ttk.Combobox(toolbar, textvariable=self.filter, values=('Все', *STATUSES), state='readonly', width=14)
        combo.pack(side='left', ipady=4)
        combo.bind('<<ComboboxSelected>>', lambda _: self.refresh())
        ttk.Button(toolbar, text='Сбросить', command=self.reset_filters).pack(side='left', padx=(8, 0))
        table_frame = ttk.Frame(body)
        table_frame.pack(fill='both', expand=True)
        columns = ('id', 'customer', 'device', 'technician', 'status', 'date')
        self.tree = ttk.Treeview(table_frame, columns=columns, show='headings', selectmode='browse', height=6)
        for key, title, width in zip(columns, ('№','Клиент','Устройство','Мастер','Статус','Создана'),
                                     (55, 180, 215, 145, 145, 165)):
            self.tree.heading(key, text=title, command=lambda key=key: self.sort_orders(key))
            self.tree.column(key, width=width, minwidth=45, anchor='w', stretch=key != 'id')
        scroll = ttk.Scrollbar(table_frame, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.tree.pack(fill='both', expand=True)
        self.tree.bind('<<TreeviewSelect>>', lambda _: self.selection_changed())
        self.tree.bind('<Double-1>', lambda _: self.details())
        self.tree.tag_configure('even', background='#f3f7fb')
        actions = ttk.Frame(body)
        actions.pack(fill='x', pady=(12, 10))
        self.detail_button = ttk.Button(actions, text='Карточка и история', command=self.details)
        self.detail_button.pack(side='left')
        self.advance_button = ttk.Button(actions, text='Следующий этап', style='Accent.TButton', command=self.advance)
        self.advance_button.pack(side='left', padx=10)
        self.delete_button = ttk.Button(actions, text='Удалить заявку', style='Danger.TButton',
                                        command=self.delete_order, state='disabled')
        self.delete_button.pack(side='left')
        self.total_label = ttk.Label(actions, text='')
        self.total_label.pack(side='right')
        tk.Label(body, textvariable=self.feedback, bg=BG, fg=MUTED, anchor='w', font=('Arial', 11)).pack(fill='x')

    def sort_orders(self, column):
        # Повторный щелчок по заголовку меняет направление сортировки.
        self.descending = not self.descending if self.sort_by == column else False
        self.sort_by = column
        self.refresh()

    def selected_id(self):
        selected = self.tree.selection()
        return int(selected[0]) if selected else None

    def refresh(self, selected_id=None):
        if selected_id is None:
            selected_id = self.selected_id()
        self.tree.delete(*self.tree.get_children())
        orders = self.db.list_orders(self.search.get(), self.filter.get(), self.sort_by, self.descending)
        for key, title in zip(('id', 'customer', 'device', 'technician', 'status', 'date'),
                              ('№', 'Клиент', 'Устройство', 'Мастер', 'Статус', 'Создана')):
            arrow = (' ▼' if self.descending else ' ▲') if self.sort_by == key else ''
            self.tree.heading(key, text=title + arrow)
        for i, order in enumerate(orders):
            self.tree.insert('', 'end', iid=str(order['id']), values=(order['id'], order['customer'],
                order['device'], order['technician'] or 'Не назначен', order['status'], order['created_at']),
                tags=('even',) if i % 2 == 0 else ())
        for status, count in self.db.counts().items():
            self.stats[status].set(str(count))
        if selected_id is not None and self.tree.exists(str(selected_id)):
            self.tree.selection_set(str(selected_id))
        self.total_label.configure(text=f'Показано заявок: {len(orders)}')
        self.selection_changed()

    def selection_changed(self):
        order_id = self.selected_id()
        self.detail_button.configure(state='normal' if order_id is not None else 'disabled')
        label = 'Следующий этап'
        enabled = False
        can_delete = False
        if order_id is not None:
            status = self.db.get(order_id)['status']
            label = {'Принята': 'Назначить мастера', 'В ремонте': 'Отметить готовность',
                     'Готова': 'Выдать клиенту', 'Выдана': 'Заявка завершена'}[status]
            enabled = status != 'Выдана'
            can_delete = status == 'Выдана'
        self.delete_button.configure(state='normal' if can_delete else 'disabled')
        self.advance_button.configure(text=label, state='normal' if enabled else 'disabled')

    def reset_filters(self):
        self.filter.set('Все')
        self.search.set('')
        self.refresh()
        self.feedback.set('Фильтры сброшены.')

    def dialog(self, title):
        win = tk.Toplevel(self.root)
        win.title(title)
        win.transient(self.root)
        win.configure(bg=BG)
        win.resizable(False, False)
        win.grab_set()
        win.bind('<Escape>', lambda _: win.destroy())
        win.update_idletasks()
        return win

    def new_order(self):
        win = self.dialog('Новая заявка')
        frame = ttk.Frame(win, padding=24)
        frame.pack(fill='both', expand=True)
        ttk.Label(frame, text='Приём техники', font=('Arial', 18, 'bold')).pack(anchor='w', pady=(0, 12))
        entries = []
        for label in ('Клиент *', 'Устройство *'):
            ttk.Label(frame, text=label).pack(anchor='w')
            entry = ttk.Entry(frame, width=50)
            entry.pack(fill='x', ipady=5, pady=(4, 12))
            entries.append(entry)
        ttk.Label(frame, text='Неисправность *').pack(anchor='w')
        problem = tk.Text(frame, width=50, height=5, font=('Arial', 11), wrap='word')
        problem.pack(fill='x', pady=(4, 10))
        ttk.Label(frame, text='* Обязательные поля').pack(anchor='w')
        error = tk.StringVar()
        tk.Label(frame, textvariable=error, fg='#a12626', bg=BG, wraplength=410, justify='left').pack(anchor='w', pady=8)

        def save():
            try:
                order_id = self.db.create(entries[0].get(), entries[1].get(), problem.get('1.0', 'end-1c'))
            except (ValueError, sqlite3.Error) as exc:
                error.set(str(exc) if isinstance(exc, ValueError) else 'Не удалось сохранить. Проверьте доступ к базе.')
                return
            win.destroy()
            self.reset_filters()
            self.refresh(order_id)
            self.feedback.set(f'Заявка №{order_id} сохранена.')

        buttons = ttk.Frame(frame)
        buttons.pack(fill='x')
        ttk.Button(buttons, text='Отмена', command=win.destroy).pack(side='right')
        ttk.Button(buttons, text='Сохранить', style='Accent.TButton', command=save).pack(side='right', padx=8)
        entries[0].focus_set()

    def advance(self):
        order_id = self.selected_id()
        if order_id is None:
            return
        order = self.db.get(order_id)
        if order['status'] == 'Принята':
            win = self.dialog('Назначение мастера')
            frame = ttk.Frame(win, padding=24)
            frame.pack()
            ttk.Label(frame, text=f'Заявка №{order_id}: выберите мастера').pack(anchor='w', pady=(0, 10))
            technicians = {row['name']: row['id'] for row in self.db.technicians()}
            choice = ttk.Combobox(frame, values=list(technicians), state='readonly', width=32)
            choice.pack(fill='x', pady=(0, 12))
            def assign():
                if not choice.get():
                    messagebox.showwarning('Мастер не выбран', 'Выберите мастера из списка.', parent=win)
                    return
                if self.apply_advance(order_id, technicians[choice.get()], win):
                    win.destroy()
            ttk.Button(frame, text='Отмена', command=win.destroy).pack(side='right')
            ttk.Button(frame, text='Назначить', style='Accent.TButton', command=assign).pack(side='right', padx=8)
            choice.focus_set()
        elif order['status'] in STATUSES[1:3]:
            new_status = STATUSES[STATUSES.index(order['status']) + 1]
            if messagebox.askyesno('Подтверждение', f'Изменить статус заявки №{order_id} на «{new_status}»?', parent=self.root):
                self.apply_advance(order_id)

    def apply_advance(self, order_id, technician_id=None, parent=None):
        try:
            status = self.db.advance(order_id, technician_id)
        except (ValueError, sqlite3.Error) as exc:
            messagebox.showerror('Изменение не сохранено', str(exc) if isinstance(exc, ValueError)
                                 else 'Проверьте доступ к базе данных.', parent=parent or self.root)
            return False
        self.refresh(order_id)
        self.feedback.set(f'Заявка №{order_id}: {status}. Изменение сохранено.')
        return True

    def delete_order(self):
        # Подтверждение обязательно: восстановление удалённой заявки не предусмотрено.
        order_id = self.selected_id()
        if order_id is None:
            return
        try:
            order = self.db.get(order_id)
            if order['status'] != 'Выдана':
                raise ValueError('Удалить можно только выданную заявку.')
            confirmed = messagebox.askyesno(
                'Удаление заявки',
                f'Удалить заявку №{order_id} ({order["device"]})?\n\n'
                'Заявка и история изменений будут удалены без возможности восстановления.',
                icon='warning', default='no', parent=self.root)
            if not confirmed:
                self.feedback.set('Удаление отменено.')
                return
            self.db.delete_order(order_id)
        except (ValueError, sqlite3.Error) as exc:
            messagebox.showerror('Удаление не выполнено', str(exc) if isinstance(exc, ValueError)
                                 else 'Проверьте доступ к базе данных.', parent=self.root)
            return
        self.refresh()
        self.feedback.set(f'Заявка №{order_id} удалена.')

    def details(self):
        order_id = self.selected_id()
        if order_id is None:
            return
        order = self.db.get(order_id)
        win = self.dialog(f'Карточка заявки №{order_id}')
        frame = ttk.Frame(win, padding=24)
        frame.pack(fill='both', expand=True)
        ttk.Label(frame, text=f'Заявка №{order_id}  /  {order["status"]}', font=('Arial', 17, 'bold')).pack(anchor='w')
        for label, value in (('Клиент', order['customer']), ('Устройство', order['device']),
                             ('Мастер', order['technician'] or 'Не назначен'), ('Неисправность', order['problem'])):
            ttk.Label(frame, text=f'{label}: {value}', wraplength=500).pack(anchor='w', pady=5)
        ttk.Label(frame, text='История изменений', font=('Arial', 12, 'bold')).pack(anchor='w', pady=(14, 5))
        for entry in self.db.history(order_id):
            ttk.Label(frame, text=f'{entry["created_at"]}  —  {entry["event"]}', wraplength=500).pack(anchor='w', pady=3)
        ttk.Button(frame, text='Закрыть', command=win.destroy).pack(anchor='e', pady=(15, 0))

    def help(self):
        messagebox.showinfo('Как пользоваться RepairFlow',
            '1. Создайте заявку (Ctrl+N).\n2. Найдите её по номеру, клиенту или устройству (Ctrl+F).\n'
            '3. Выберите заявку и назначьте мастера.\n4. Отметьте готовность и выдачу.\n'
            '5. Откройте карточку для просмотра истории.\n6. Щёлкните заголовок столбца для сортировки.\n'
            '7. Выберите выданную заявку, нажмите «Удалить заявку» и подтвердите удаление.\n'
            'Esc закрывает формы без сохранения.', parent=self.root)

    def close(self):
        self.db.close()
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description='RepairFlow')
    parser.add_argument('--db', default=DEFAULT_DB, help='Путь к файлу SQLite')
    args = parser.parse_args()
    root = tk.Tk()
    try:
        database = Database(args.db)
    except sqlite3.Error:
        messagebox.showerror('Ошибка базы данных', 'Не удалось открыть базу. Проверьте путь и права доступа.')
        root.destroy()
        return
    RepairFlow(root, database)
    root.mainloop()


if __name__ == '__main__':
    main()
