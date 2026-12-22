from PyQt6.QtWidgets import QMainWindow, QTabWidget, QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt
from ui.tab_warehouse_raw import WarehouseRawTab
from ui.tab_purchase import PurchaseTab
from ui.tab_recipes import RecipeTab
from ui.tab_processing import ProcessingTab
from ui.tab_warehouse_products import WarehouseProductsTab
from ui.tab_sales import SalesTab
from ui.tab_users import UsersTab
from ui.tab_finance import FinanceTab


class MainWindow(QMainWindow):
    def __init__(self, user_data):
        super().__init__()
        self.user_data = user_data
        self.setWindowTitle(
            f"ИС Мясокомбинат — {user_data['role_name']} ({user_data['username']})"
        )
        self.resize(1100, 700)

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self.build_tabs()

    def build_tabs(self):
        role_id = self.user_data['role_id']

        if role_id == 1:  # Администратор — видит всё
            self.tabs.addTab(WarehouseRawTab(self.user_data), "Склад сырья")
            self.tabs.addTab(PurchaseTab(self.user_data), "Закупка")
            self.tabs.addTab(RecipeTab(self.user_data), "Рецептура")
            self.tabs.addTab(ProcessingTab(self.user_data), "Обработка сырья")
            self.tabs.addTab(WarehouseProductsTab(self.user_data), "Склад продуктов")
            self.tabs.addTab(SalesTab(self.user_data), "Реализация")
            self.tabs.addTab(UsersTab(self.user_data), "Пользователи")
            self.tabs.addTab(FinanceTab(self.user_data), "Финансы")

        elif role_id == 2:  # Технолог
            self.tabs.addTab(RecipeTab(self.user_data), "Рецептура")
            self.tabs.addTab(ProcessingTab(self.user_data), "Обработка сырья")

        elif role_id == 3:  # Менеджер закупок
            self.tabs.addTab(WarehouseRawTab(self.user_data), "Склад сырья")
            self.tabs.addTab(PurchaseTab(self.user_data), "Закупка")

        elif role_id == 4:  # Менеджер продаж
            self.tabs.addTab(WarehouseProductsTab(self.user_data), "Склад продуктов")
            self.tabs.addTab(SalesTab(self.user_data), "Реализация")

    def _placeholder(self, name):
        w = QWidget()
        layout = QVBoxLayout()
        label = QLabel(f"Вкладка «{name}» — в разработке")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)
        w.setLayout(layout)
        return w