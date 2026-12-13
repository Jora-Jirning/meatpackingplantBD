from PyQt6.QtWidgets import QMainWindow, QLabel, QVBoxLayout, QWidget


class MainWindow(QMainWindow):
    def __init__(self, user_data):
        super().__init__()
        self.user_data = user_data
        #пока что тут заглушка

        self.setWindowTitle(f"ИС Мясокомбинат - {self.user_data['role_name']}")
        self.resize(1000, 700)


        central_widget = QWidget()
        layout = QVBoxLayout()

        welcome_text = f"Добро пожаловать, {self.user_data['username']}!\nВаша роль: {self.user_data['role_name']}"
        label = QLabel(welcome_text)


        label.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(label)

        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)