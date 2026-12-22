import sys
from PyQt6.QtWidgets import QApplication
from ui.login_window import LoginWindow
from ui.styles import STYLESHEET

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLESHEET)

    window = LoginWindow()
    window.show()
    sys.exit(app.exec())