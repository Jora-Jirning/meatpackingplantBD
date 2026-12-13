import mysql.connector
from mysql.connector import Error
import config

def get_connection():
    #Функция для получения подключения к базе данных
    try:
        connection = mysql.connector.connect(
            host=config.DB_HOST,
            user=config.DB_USER,
            password=config.DB_PASSWORD,
            database=config.DB_NAME
        )
        if connection.is_connected():
            return connection
    except Error as e:
        print(f"Ошибка подключения к БД: {e}")
        return None
