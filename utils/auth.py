import hashlib
from db.connection import get_connection


def hash_password(password: str) -> str:
    #Возвращает SHA-256 хеш пароля
    return hashlib.sha256(password.encode('utf-8')).hexdigest()


def authenticate(username: str, password: str):
    #Проверяет логин и пароль.
    conn = get_connection()
    if not conn:
        return None

    try:
        cursor = conn.cursor(dictionary=True)
        pwd_hash = hash_password(password)

        # Ищем пользователя с таким логином и хешем пароля
        query = """
            SELECT u.id, u.username, u.role_id, r.name as role_name 
            FROM users u
            JOIN roles r ON u.role_id = r.id
            WHERE u.username = %s AND u.password_hash = %s
        """
        cursor.execute(query, (username, pwd_hash))
        user = cursor.fetchone()

        if user:
            # Возвращаем словарь с данными пользователя
            return {
                'id': user['id'],
                'username': user['username'],
                'role_id': user['role_id'],
                'role_name': user['role_name']
            }
        return None
    except Exception as e:
        print(f"Ошибка авторизации: {e}")
        return None
    finally:
        cursor.close()
        conn.close()