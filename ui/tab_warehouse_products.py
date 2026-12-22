from datetime import datetime
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget,
                             QTableWidgetItem, QPushButton)
from PyQt6.QtGui import QColor
from db.connection import get_connection
from ui.widgets import wrap_top_panel


class WarehouseProductsTab(QWidget):
    #Вкладка «Склад продуктов» — партии готовой продукции
    def __init__(self, user_data):
        super().__init__()
        self.user_data = user_data

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)


        panel_layout = QHBoxLayout()
        panel_layout.setContentsMargins(10, 8, 10, 8)

        self.refresh_btn = QPushButton("Обновить")
        self.refresh_btn.clicked.connect(self.load_data)

        panel_layout.addWidget(self.refresh_btn)
        panel_layout.addStretch()

        main_layout.addWidget(wrap_top_panel(panel_layout))


        self.table = QTableWidget()
        self.table.setColumnCount(9)
        self.table.setHorizontalHeaderLabels([
            "Партия", "Продукт", "Дата произв.", "Годен до",
            "Произведено, кг", "Себест., ₽/кг", "Цена, ₽/кг",
            "Остаток, кг", "Статус"
        ])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.verticalHeader().setVisible(False)

        main_layout.addWidget(self.table)
        self.setLayout(main_layout)

        self.load_data()

    def load_data(self):
        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            query = """
                SELECT 
                    pb.id,
                    p.name,
                    pb.production_date,
                    DATE_ADD(pb.production_date, INTERVAL p.shelf_life_days DAY) AS expiry_date,
                    pb.weight,
                    pb.cost_price,
                    p.markup_percent,
                    COALESCE((SELECT SUM(weight) FROM sales WHERE product_batch_id = pb.id), 0) AS sold
                FROM product_batches pb
                JOIN products p ON pb.product_id = p.id
                ORDER BY pb.production_date DESC, pb.id DESC
            """
            cursor.execute(query)
            rows = cursor.fetchall()

            self.table.setRowCount(len(rows))
            now = datetime.now()

            for i, row in enumerate(rows):
                batch_id = row[0]
                prod_name = row[1]
                prod_dt = row[2]
                exp_dt = row[3]
                weight = float(row[4])
                cost_price = float(row[5])
                markup = float(row[6])
                sold = float(row[7])

                remaining = max(0.0, weight - sold)
                sale_price = cost_price * (1 + markup / 100)

                days_left = (exp_dt - now).days
                if remaining <= 0.001:
                    status, color = "Продано", QColor("gray")
                elif days_left < 0:
                    status, color = f"ПРОСРОЧЕНО ({-days_left} дн.)", QColor("red")
                elif days_left <= 3:
                    status, color = f"Истекает ({days_left} дн.)", QColor("orange")
                else:
                    status, color = f"В норме ({days_left} дн.)", QColor("black")

                self.table.setItem(i, 0, QTableWidgetItem(str(batch_id)))
                self.table.setItem(i, 1, QTableWidgetItem(prod_name))
                self.table.setItem(i, 2, QTableWidgetItem(prod_dt.strftime('%d.%m.%Y')))
                self.table.setItem(i, 3, QTableWidgetItem(exp_dt.strftime('%d.%m.%Y')))
                self.table.setItem(i, 4, QTableWidgetItem(f"{weight:.2f}"))
                self.table.setItem(i, 5, QTableWidgetItem(f"{cost_price:.2f}"))
                self.table.setItem(i, 6, QTableWidgetItem(f"{sale_price:.2f}"))
                self.table.setItem(i, 7, QTableWidgetItem(f"{remaining:.2f}"))
                self.table.setItem(i, 8, QTableWidgetItem(status))
                self.table.item(i, 8).setForeground(color)

            self.table.resizeColumnsToContents()
        except Exception as e:
            print(f"Ошибка загрузки склада продуктов: {e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()