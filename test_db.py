# test_db.py
from db.connection import get_connection


def test_connection():
    conn = get_connection()
    if conn:
        print("✅ Успешное подключение к базе данных!")

        cursor = conn.cursor()

        # Проверим, что пользователи загрузились
        cursor.execute("SELECT id, username, role_id FROM users")
        users = cursor.fetchall()
        print("\nПользователи в БД:")
        for u in users:
            print(f"ID: {u[0]}, Логин: {u[1]}, ID Роли: {u[2]}")

        cursor.close()
        conn.close()
    else:
        print("❌ Не удалось подключиться к базе.")


if __name__ == "__main__":
    test_connection()