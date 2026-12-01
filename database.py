"""Хранение заявок, справочника мастеров и истории изменений."""
import sqlite3
from datetime import datetime
from pathlib import Path

STATUSES = ('Принята', 'В ремонте', 'Готова', 'Выдана')
DEFAULT_DB = Path(__file__).with_name('repairflow.sqlite3')


class Database:
    def __init__(self, path=DEFAULT_DB):
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute('PRAGMA foreign_keys = ON')
        self.connection.executescript('''
            CREATE TABLE IF NOT EXISTS technicians (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE
            );
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer TEXT NOT NULL CHECK(length(trim(customer)) > 0),
                device TEXT NOT NULL CHECK(length(trim(device)) > 0),
                problem TEXT NOT NULL CHECK(length(trim(problem)) > 0),
                technician_id INTEGER REFERENCES technicians(id),
                status TEXT NOT NULL DEFAULT 'Принята'
                    CHECK(status IN ('Принята','В ремонте','Готова','Выдана')),
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL REFERENCES orders(id),
                event TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
        ''')
        with self.connection:
            self.connection.executemany('INSERT OR IGNORE INTO technicians(name) VALUES (?)',
                                        [(name,) for name in ('Иванов А.', 'Петрова М.', 'Смирнов Д.')])

    @staticmethod
    def now():
        return datetime.now().isoformat(sep=' ', timespec='minutes')

    def _log(self, order_id, event):
        # История и изменение заявки сохраняются в одной транзакции.
        self.connection.execute('INSERT INTO history(order_id,event,created_at) VALUES (?,?,?)',
                                (order_id, event, self.now()))

    def technicians(self):
        return self.connection.execute('SELECT id,name FROM technicians ORDER BY name').fetchall()

    def create(self, customer, device, problem):
        values = tuple(value.strip() for value in (customer, device, problem))
        if not all(values):
            raise ValueError('Заполните клиента, устройство и описание неисправности.')
        if any(len(value) > limit for value, limit in zip(values, (100, 100, 1000))):
            raise ValueError('Клиент и устройство — до 100 символов; описание — до 1000.')
        with self.connection:
            cursor = self.connection.execute('''INSERT INTO orders(customer,device,problem,created_at)
                VALUES (?,?,?,?)''', (*values, self.now()))
            order_id = cursor.lastrowid
            self._log(order_id, 'Заявка принята')
        return order_id

    def get(self, order_id):
        row = self.connection.execute('''SELECT o.*, t.name AS technician FROM orders o
            LEFT JOIN technicians t ON t.id=o.technician_id WHERE o.id=?''', (order_id,)).fetchone()
        if row is None:
            raise ValueError('Заявка не найдена.')
        return row

    def advance(self, order_id, technician_id=None):
        # Разрешён только следующий этап; для выданной заявки смена статуса запрещена.
        with self.connection:
            order = self.get(order_id)
            index = STATUSES.index(order['status'])
            if index == len(STATUSES) - 1:
                raise ValueError('Заявка уже выдана.')
            assigned = order['technician_id']
            if index == 0:
                technician = self.connection.execute('SELECT name FROM technicians WHERE id=?',
                                                     (technician_id,)).fetchone()
                if technician is None:
                    raise ValueError('Выберите мастера.')
                assigned = technician_id
            next_status = STATUSES[index + 1]
            self.connection.execute('UPDATE orders SET status=?, technician_id=? WHERE id=?',
                                    (next_status, assigned, order_id))
            self._log(order_id, f'Статус: {next_status}' + (f' / {technician["name"]}' if index == 0 else ''))
        return next_status

    def delete_order(self, order_id):
        # Блокируем запись до проверки статуса и удаляем историю в той же транзакции.
        with self.connection:
            self.connection.execute('BEGIN IMMEDIATE')
            order = self.get(order_id)
            if order['status'] != 'Выдана':
                raise ValueError('Удалить можно только выданную заявку.')
            self.connection.execute('DELETE FROM history WHERE order_id=?', (order_id,))
            self.connection.execute('DELETE FROM orders WHERE id=?', (order_id,))

    def list_orders(self, search='', status='Все', sort_by='id', descending=True):
        # Параметры передаются отдельно от SQL; поиск не исполняет введённый текст.
        query = '''SELECT o.*, t.name AS technician FROM orders o
                   LEFT JOIN technicians t ON t.id=o.technician_id
                   WHERE (instr(casefold(o.customer),casefold(?)) OR instr(casefold(o.device),casefold(?))
                   OR instr(CAST(o.id AS TEXT),?))'''
        # SQLite lower() ограничен ASCII, поэтому регистр Unicode обрабатываем в Python.
        self.connection.create_function('casefold', 1, lambda value: value.casefold())
        params = [search.strip()] * 3
        if status != 'Все':
            query += ' AND o.status=?'
            params.append(status)
        # Разрешённые выражения сортировки заданы явно, а не берутся из ввода.
        sort_columns = {'id': 'o.id', 'customer': 'casefold(o.customer)',
                        'device': 'casefold(o.device)', 'technician': "casefold(COALESCE(t.name, ''))",
                        'status': 'o.status', 'date': 'o.created_at'}
        column = sort_columns.get(sort_by, 'o.id')
        direction = 'DESC' if descending else 'ASC'
        return self.connection.execute(f'{query} ORDER BY {column} {direction}, o.id DESC', params).fetchall()

    def counts(self):
        counts = dict.fromkeys(STATUSES, 0)
        for row in self.connection.execute('SELECT status, count(*) AS total FROM orders GROUP BY status'):
            counts[row['status']] = row['total']
        return counts

    def history(self, order_id):
        return self.connection.execute('SELECT * FROM history WHERE order_id=? ORDER BY id DESC',
                                       (order_id,)).fetchall()

    def close(self):
        self.connection.close()
