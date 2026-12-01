"""Заполнение отдельной демонстрационной базы вымышленными заявками."""
from pathlib import Path
from database import Database


def seed(db):
    # Не восстанавливаем демонстрационные записи после их удаления.
    if db.connection.execute("SELECT 1 FROM sqlite_sequence WHERE name='orders'").fetchone():
        return
    samples = [
        ('Клиент 001', 'Ноутбук Acer', 'Не загружается система', 3),
        ('Клиент 002', 'Принтер Canon', 'Полосы при печати', 2),
        ('Клиент 003', 'Монитор LG', 'Мерцание изображения', 1),
        ('Клиент 004', 'Планшет Lenovo', 'Не работает сенсор', 0),
        ('Клиент 005', 'Клавиатура Logitech', 'Не работают клавиши', 1),
        ('Клиент 006', 'Ноутбук ASUS', 'Шум вентилятора', 0),
    ]
    technicians = db.technicians()
    for i, (customer, device, problem, stages) in enumerate(samples):
        order_id = db.create(customer, device, problem)
        for _ in range(stages):
            db.advance(order_id, technicians[i % len(technicians)]['id'])


if __name__ == '__main__':
    path = Path(__file__).with_name('demo.sqlite3')
    db = Database(path)
    seed(db)
    db.close()
    print(f'Демонстрационная база: {path}')
