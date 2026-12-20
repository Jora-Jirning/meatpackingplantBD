from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget,
                             QTableWidgetItem, QPushButton, QLabel, QDialog,
                             QFormLayout, QComboBox, QDoubleSpinBox, QMessageBox)
from PyQt6.QtCore import QDateTime
from db.connection import get_connection


class PurchaseDialog(QDialog):
    #Форма добавления новой закупки сырья
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Оформление закупки")
        self.resize(400, 250)

        layout = QFormLayout()

        self.supplier_combo = QComboBox()
        self.material_combo = QComboBox()
        self.weight_spin = QDoubleSpinBox()
        self.weight_spin.setRange(0.01, 100000.0)
        self.weight_spin.setDecimals(2)
        self.weight_spin.setSuffix(" кг")
        self.weight_spin.setValue(1.0)

        self.price_label = QLabel("—")
        self.total_label = QLabel("0.00 ₽")

        layout.addRow("Поставщик:", self.supplier_combo)
        layout.addRow("Сырьё:", self.material_combo)
        layout.addRow("Вес:", self.weight_spin)
        layout.addRow("Цена за кг:", self.price_label)
        layout.addRow("Итого:", self.total_label)

        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("ОК")
        cancel_btn = QPushButton("Отмена")
        ok_btn.clicked.connect(self.handle_save)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addRow(btn_layout)

        self.setLayout(layout)

        self.load_dictionaries()
        self.material_combo.currentIndexChanged.connect(self.update_total)
        self.weight_spin.valueChanged.connect(self.update_total)

    def load_dictionaries(self):
        conn = get_connection()
        if not conn:
            return
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT id, name FROM suppliers ORDER BY name")
            for sid, name in cursor.fetchall():
                self.supplier_combo.addItem(name, sid)

            cursor.execute("SELECT id, name, price_per_unit FROM raw_materials ORDER BY name")
            for mid, name, price in cursor.fetchall():
                self.material_combo.addItem(f"{name} ({price} ₽/кг)", (mid, float(price)))
            cursor.close()
        finally:
            conn.close()

    def update_total(self):
        data = self.material_combo.currentData()
        if not data:
            return
        _, price = data
        self.price_label.setText(f"{price:.2f} ₽")
        total = price * self.weight_spin.value()
        self.total_label.setText(f"{total:.2f} ₽")

    def handle_save(self):
        supplier_id = self.supplier_combo.currentData()
        material_data = self.material_combo.currentData()
        weight = self.weight_spin.value()

        if not supplier_id or not material_data:
            QMessageBox.warning(self, "Ошибка", "Выберите поставщика и сырьё")
            return

        material_id, price = material_data
        total_price = round(price * weight, 2)

        conn = get_connection()
        if not conn:
            QMessageBox.critical(self, "Ошибка", "Нет подключения к БД")
            return

        try:
            cursor = conn.cursor()
            conn.start_transaction()

            # 1. Создаём закупку
            cursor.execute("""
                INSERT INTO purchases 
                    (supplier_id, raw_material_id, weight, total_price, purchase_date, user_id)
                VALUES (%s, %s, %s, %s, NOW(), %s)
            """, (supplier_id, material_id, weight, total_price, self.parent().user_data['id']))
            purchase_id = cursor.lastrowid

            # 2. Создаём запись о расходе в финансах
            cursor.execute("""
                INSERT INTO finance_transactions
                    (trans_type, amount, trans_date, description, purchase_id)
                VALUES ('Расход', %s, NOW(), %s, %s)
            """, (total_price,
                  f"Закупка сырья #{purchase_id} ({weight} кг)",
                  purchase_id))

            conn.commit()
            QMessageBox.information(self, "Готово", f"Закупка оформлена на сумму {total_price:.2f} ₽")
            self.accept()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить закупку:\n{e}")
        finally:
            cursor.close()
            conn.close()


class PurchaseTab(QWidget):
    #Вкладка «Закупка» — история поставок
    def __init__(self, user_data):
        super().__init__()
        self.user_data = user_data

        layout = QVBoxLayout()

        title = QLabel("История закупок сырья")
        layout.addWidget(title)

        btn_layout = QHBoxLayout()
        self.refresh_btn = QPushButton("Обновить")
        self.refresh_btn.clicked.connect(self.load_data)
        self.add_btn = QPushButton("+ Оформить закупку")
        self.add_btn.clicked.connect(self.open_dialog)
        btn_layout.addWidget(self.refresh_btn)
        btn_layout.addWidget(self.add_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(
            ["№", "Дата", "Поставщик", "Сырьё", "Вес, кг", "Сумма, ₽", "Оформил"]
        )
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        self.setLayout(layout)
        self.load_data()

    def load_data(self):
        conn = get_connection()
        if not conn:
            return
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT p.id, p.purchase_date, s.name, rm.name,
                       p.weight, p.total_price, u.username
                FROM purchases p
                JOIN suppliers s ON p.supplier_id = s.id
                JOIN raw_materials rm ON p.raw_material_id = rm.id
                JOIN users u ON p.user_id = u.id
                ORDER BY p.purchase_date DESC
            """)
            rows = cursor.fetchall()
            self.table.setRowCount(len(rows))
            for i, row in enumerate(rows):
                self.table.setItem(i, 0, QTableWidgetItem(str(row[0])))
                self.table.setItem(i, 1, QTableWidgetItem(str(row[1])))
                self.table.setItem(i, 2, QTableWidgetItem(row[2]))
                self.table.setItem(i, 3, QTableWidgetItem(row[3]))
                self.table.setItem(i, 4, QTableWidgetItem(f"{float(row[4]):.2f}"))
                self.table.setItem(i, 5, QTableWidgetItem(f"{float(row[5]):.2f}"))
                self.table.setItem(i, 6, QTableWidgetItem(row[6]))
            self.table.resizeColumnsToContents()
            cursor.close()
        except Exception as e:
            print(f"Ошибка загрузки закупок: {e}")
        finally:
            conn.close()

    def open_dialog(self):
        dialog = PurchaseDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_data()