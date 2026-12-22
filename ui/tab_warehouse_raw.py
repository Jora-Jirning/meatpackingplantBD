from functools import partial
from datetime import datetime
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget,
                             QTableWidgetItem, QPushButton, QLabel, QMessageBox,
                             QDialog)
from PyQt6.QtGui import QColor
from db.connection import get_connection
from ui.widgets import make_action_buttons, wrap_top_panel
from ui.tab_purchase import PurchaseDialog


class WarehouseRawTab(QWidget):
    def __init__(self, user_data):
        super().__init__()
        self.user_data = user_data

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        panel_layout = QHBoxLayout()
        panel_layout.setContentsMargins(10, 8, 10, 8)
        refresh_btn = QPushButton("Обновить")
        refresh_btn.clicked.connect(self.load_data)
        panel_layout.addWidget(refresh_btn)
        panel_layout.addStretch()
        main_layout.addWidget(wrap_top_panel(panel_layout))

        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "Партия", "Сырьё", "Дата закупки", "Годен до",
            "Вес партии", "Остаток", "Статус", "Действия"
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
                WITH usage_per_material AS (
                    SELECT 
                        ri.raw_material_id,
                        SUM(pa.raw_weight_used * (ri.amount / rt.total_amount)) AS used
                    FROM processing_acts pa
                    JOIN recipe_ingredients ri ON ri.recipe_id = pa.recipe_id
                    JOIN (
                        SELECT recipe_id, SUM(amount) AS total_amount
                        FROM recipe_ingredients GROUP BY recipe_id
                    ) rt ON rt.recipe_id = pa.recipe_id
                    GROUP BY ri.raw_material_id
                ),
                batch_cumulative AS (
                    SELECT 
                        p.id,
                        p.purchase_date,
                        p.weight,
                        rm.name AS material_name,
                        rm.unit,
                        DATE_ADD(p.purchase_date,
                                 INTERVAL rm.shelf_life_days DAY) AS expiry_date,
                        COALESCE(upm.used, 0) AS total_used,
                        SUM(p.weight) OVER (
                            PARTITION BY p.raw_material_id
                            ORDER BY p.purchase_date ASC, p.id ASC
                            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                        ) AS cum_weight
                    FROM purchases p
                    JOIN raw_materials rm ON rm.id = p.raw_material_id
                    LEFT JOIN usage_per_material upm
                        ON upm.raw_material_id = p.raw_material_id
                )
                SELECT id, material_name, unit, purchase_date, expiry_date,
                       weight, total_used, cum_weight
                FROM batch_cumulative
                ORDER BY material_name, purchase_date ASC
            """
            cursor.execute(query)
            rows = cursor.fetchall()

            self.table.setRowCount(len(rows))
            now = datetime.now()

            for i, row in enumerate(rows):
                batch_id, mat_name, unit = row[0], row[1], row[2]
                purchase_dt, expiry_dt = row[3], row[4]
                weight, total_used, cum_weight = float(row[5]), float(row[6]), float(row[7])

                remaining = max(0.0, min(weight, cum_weight - total_used))

                days_left = (expiry_dt - now).days
                if remaining <= 0:
                    status, color = "Израсходовано", QColor("gray")
                elif days_left < 0:
                    status, color = f"ПРОСРОЧЕНО ({-days_left} дн.)", QColor("red")
                elif days_left <= 3:
                    status, color = f"Истекает ({days_left} дн.)", QColor("orange")
                else:
                    status, color = f"В норме ({days_left} дн.)", QColor("black")

                self.table.setItem(i, 0, QTableWidgetItem(str(batch_id)))
                self.table.setItem(i, 1, QTableWidgetItem(f"{mat_name} ({unit})"))
                self.table.setItem(i, 2, QTableWidgetItem(purchase_dt.strftime('%d.%m.%Y')))
                self.table.setItem(i, 3, QTableWidgetItem(expiry_dt.strftime('%d.%m.%Y')))
                self.table.setItem(i, 4, QTableWidgetItem(f"{weight:.2f}"))
                self.table.setItem(i, 5, QTableWidgetItem(f"{remaining:.2f}"))
                self.table.setItem(i, 6, QTableWidgetItem(status))
                self.table.item(i, 6).setForeground(color)

                self.table.setCellWidget(
                    i, 7,
                    make_action_buttons(
                        partial(self.edit_purchase, batch_id),
                        partial(self.delete_purchase, batch_id)
                    )
                )

            self.table.resizeColumnsToContents()
            self.table.setColumnWidth(7, 78)
        except Exception as e:
            print(f"Ошибка загрузки склада сырья: {e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()

    def edit_purchase(self, pid):
        dlg = PurchaseDialog(self, purchase_id=pid)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.load_data()

    def delete_purchase(self, pid):
        reply = QMessageBox.question(
            self, "Удаление",
            f"Удалить закупку №{pid}?\n"
            f"Связанная запись о расходе в финансах тоже удалится.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM purchases WHERE id = %s", (pid,))
            conn.commit()
            self.load_data()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось удалить:\n{e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()