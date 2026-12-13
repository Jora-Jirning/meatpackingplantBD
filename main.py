import sys
from PyQt6.QtWidgets import *
app = QApplication(sys.argv)
window = QWidget()
window.resize(300, 150)
window.show()
sys.exit(app.exec())
