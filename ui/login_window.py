from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QFormLayout,
                             QLineEdit, QPushButton, QMessageBox, QLabel)
from PyQt6.QtCore import Qt
from utils.auth import authenticate
from ui.main_window import MainWindow


class LoginWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Вход в систему - Мясокомбинат")
        self.resize(350, 200)


        layout = QVBoxLayout()


        title = QLabel("Авторизация")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        font = title.font()
        font.setPointSize(14)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)

        # Форма ввода
        form_layout = QFormLayout()
        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Введите логин")

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Введите пароль")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)  # Скрываем символы

        form_layout.addRow("Логин:", self.username_input)
        form_layout.addRow("Пароль:", self.password_input)

        layout.addLayout(form_layout)

        # Кнопка входа
        self.login_btn = QPushButton("Войти")
        self.login_btn.clicked.connect(self.handle_login)
        layout.addWidget(self.login_btn)

        self.setLayout(layout)

    def handle_login(self):
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()

        if not username or not password:
            QMessageBox.warning(self, "Ошибка", "Заполните все поля!")
            return


        user_data = authenticate(username, password)

        if user_data:
            # Успешный открывает главное окно и передает туда данные пользователя
            self.main_window = MainWindow(user_data)
            self.main_window.show()
            self.close()
        else:
            QMessageBox.critical(self, "Ошибка доступа", "Неверный логин или пароль!")
            self.password_input.clear()