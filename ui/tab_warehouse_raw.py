from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QTableWidget,
                             QTableWidgetItem, QPushButton, QHBoxLayout, QLabel)
from db.connection import get_connection


class WarehouseRawTab(QWidget):
    def __init__(self, user_data):
        super().__init__()
        self.user_data = user_data

        layout = QVBoxLayout()

        title = QLabel("Склад сырья — текущие остатки")
        layout.addWidget(title)

        btn_layout = QHBoxLayout()
        self.refresh_btn = QPushButton("Обновить")
        self.refresh_btn.clicked.connect(self.load_data)
        btn_layout.addWidget(self.refresh_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Наименование", "Ед. изм.", "Цена за ед., ₽", "Остаток"]
        )
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        self.setLayout(layout)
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
                    rm.id,
                    rm.name,
                    rm.unit,
                    rm.price_per_unit,
                    COALESCE(pur.total, 0) AS purchased,
                    COALESCE(usg.total, 0) AS used,
                    COALESCE(pur.total, 0) - COALESCE(usg.total, 0) AS remaining
                FROM raw_materials rm
                LEFT JOIN (
                    SELECT raw_material_id, SUM(weight) AS total
                    FROM purchases
                    GROUP BY raw_material_id
                ) pur ON pur.raw_material_id = rm.id
                LEFT JOIN (
                    SELECT 
                        ri.raw_material_id,
                        SUM(pa.raw_weight_used * (ri.amount / rt.total_amount)) AS total
                    FROM processing_acts pa
                    JOIN recipe_ingredients ri ON ri.recipe_id = pa.recipe_id
                    JOIN (
                        SELECT recipe_id, SUM(amount) AS total_amount
                        FROM recipe_ingredients
                        GROUP BY recipe_id
                    ) rt ON rt.recipe_id = pa.recipe_id
                    GROUP BY ri.raw_material_id
                ) usg ON usg.raw_material_id = rm.id
                ORDER BY rm.name
            """
            cursor.execute(query)
            rows = cursor.fetchall()

            self.table.setRowCount(len(rows))
            for i, row in enumerate(rows):
                self.table.setItem(i, 0, QTableWidgetItem(str(row[0])))
                self.table.setItem(i, 1, QTableWidgetItem(row[1]))
                self.table.setItem(i, 2, QTableWidgetItem(row[2]))
                self.table.setItem(i, 3, QTableWidgetItem(f"{float(row[3]):.2f}"))
                remaining = float(row[6]) if row[6] is not None else 0.0
                self.table.setItem(i, 4, QTableWidgetItem(f"{remaining:.2f}"))

            self.table.resizeColumnsToContents()
        except Exception as e:
            print(f"Ошибка загрузки склада сырья: {e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()