"""Автоматические проверки бизнес-логики на временной базе."""
import tempfile
import unittest
from pathlib import Path
from database import Database
from demo import seed


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'test.sqlite3'
        self.db = Database(self.path)

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def create(self):
        return self.db.create('Клиент', 'Ноутбук', 'Нет изображения')

    def test_create_and_history(self):
        order = self.create()
        self.assertEqual(self.db.get(order)['status'], 'Принята')
        self.assertEqual(len(self.db.history(order)), 1)

    def test_validation(self):
        for args in [('', 'ПК', 'Сбой'), ('Клиент', ' ', 'Сбой'), ('Клиент', 'ПК', ''), ('А' * 101, 'ПК', 'Сбой')]:
            with self.assertRaises(ValueError):
                self.db.create(*args)
        self.assertEqual(len(self.db.list_orders()), 0)

    def test_assignment_required(self):
        order = self.create()
        with self.assertRaises(ValueError):
            self.db.advance(order, 999)
        self.assertEqual(self.db.get(order)['status'], 'Принята')
        self.assertEqual(len(self.db.history(order)), 1)

    def test_full_workflow(self):
        order = self.create()
        master = self.db.technicians()[0]['id']
        for expected in ('В ремонте', 'Готова', 'Выдана'):
            self.assertEqual(self.db.advance(order, master), expected)
        self.assertEqual(self.db.get(order)['technician_id'], master)
        self.assertEqual(len(self.db.history(order)), 4)
        with self.assertRaises(ValueError):
            self.db.advance(order)

    def test_search_filter_counts(self):
        order = self.create()
        self.db.create('Другой', 'Принтер', 'Полосы')
        self.db.advance(order, self.db.technicians()[0]['id'])
        self.assertEqual(len(self.db.list_orders('НОУТБУК', 'В ремонте')), 1)
        self.assertEqual(len(self.db.list_orders('НОУТБУК', 'Принята')), 0)
        self.assertEqual(len(self.db.list_orders("' OR 1=1 --")), 0)
        self.assertEqual(self.db.counts()['В ремонте'], 1)

    def test_sorting(self):
        first = self.db.create('Яна', 'ПК', 'Сбой')
        second = self.db.create('анна', 'ПК', 'Сбой')
        self.assertEqual([r['id'] for r in self.db.list_orders(sort_by='customer', descending=False)], [second, first])
        self.assertEqual([r['id'] for r in self.db.list_orders(sort_by='customer')], [first, second])
        self.assertEqual(len(self.db.list_orders(sort_by='technician')), 2)

    def test_delete_issued_order_and_history(self):
        order = self.create()
        other = self.create()
        master = self.db.technicians()[0]['id']
        for _ in range(3):
            self.db.advance(order, master)
        self.db.delete_order(order)
        self.assertEqual(self.db.history(order), [])
        self.assertEqual(self.db.counts()['Выдана'], 0)
        self.assertEqual([r['id'] for r in self.db.list_orders()], [other])
        self.db.close()
        self.db = Database(self.path)
        with self.assertRaises(ValueError):
            self.db.get(order)
        self.assertEqual(self.db.history(order), [])

    def test_delete_rejects_unfinished_and_missing(self):
        order = self.create()
        master = self.db.technicians()[0]['id']
        for status in ('Принята', 'В ремонте', 'Готова'):
            self.assertEqual(self.db.get(order)['status'], status)
            history = self.db.history(order)
            with self.assertRaises(ValueError):
                self.db.delete_order(order)
            self.assertEqual(self.db.history(order), history)
            self.db.advance(order, master)
        self.db.delete_order(order)
        with self.assertRaises(ValueError):
            self.db.delete_order(order)

    def test_demo_does_not_restore_deleted_orders(self):
        seed(self.db)
        for row in self.db.list_orders():
            while self.db.get(row['id'])['status'] != 'Выдана':
                self.db.advance(row['id'], self.db.technicians()[0]['id'])
            self.db.delete_order(row['id'])
        seed(self.db)
        self.assertEqual(self.db.list_orders(), [])

    def test_persistence(self):
        order = self.create()
        self.db.close()
        self.db = Database(self.path)
        self.assertEqual(self.db.get(order)['device'], 'Ноутбук')


if __name__ == '__main__':
    unittest.main()
