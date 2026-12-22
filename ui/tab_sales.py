from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget,
                             QTableWidgetItem, QPushButton, QLabel, QDialog,
                             QFormLayout, QComboBox, QDoubleSpinBox, QMessageBox,
                             QLineEdit)
from db.connection import get_connection


class SaleDialog(QDialog):
    #Форма оформления продажи
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Оформление реализации")
        self.resize(500, 400)

        layout = QVBoxLayout()
        form = QFormLayout()

        self.batch_combo = QComboBox()
        form.addRow("Партия продукции:", self.batch_combo)

        self.customer_edit = QLineEdit()
        self.customer_edit.setPlaceholderText("Например: АО «Агроторг»")
        form.addRow("Заказчик:", self.customer_edit)

        self.weight_spin = QDoubleSpinBox()
        self.weight_spin.setRange(0.01, 100000.0)
        self.weight_spin.setDecimals(2)
        self.weight_spin.setSuffix(" кг")
        self.weight_spin.setValue(1.0)
        form.addRow("Вес к продаже:", self.weight_spin)

        layout.addLayout(form)


        self.info_label = QLabel("—")
        self.info_label.setStyleSheet("padding: 8px; background: #f0f0f0;")
        self.info_label.setWordWrap(True)
        layout.addWidget(self.info_label)

        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("ОК")
        cancel_btn = QPushButton("Отмена")
        ok_btn.clicked.connect(self.handle_save)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

        self.setLayout(layout)

        self.load_batches()
        self.batch_combo.currentIndexChanged.connect(self.update_info)
        self.weight_spin.valueChanged.connect(self.update_info)

    def load_batches(self):
        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute("""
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
                HAVING pb.weight - sold > 0.001
                ORDER BY pb.production_date DESC
            """)
            for row in cursor.fetchall():
                bid, name, prod_dt, exp_dt, weight, cost, markup, sold = row
                remaining = float(weight) - float(sold)
                self.batch_combo.addItem(
                    f"№{bid} — {name} (ост. {remaining:.2f} кг)",
                    {
                        'id': bid,
                        'name': name,
                        'expiry': exp_dt,
                        'cost': float(cost),
                        'markup': float(markup),
                        'remaining': remaining,
                    }
                )
        finally:
            if cursor: cursor.close()
            conn.close()

    def update_info(self):
        data = self.batch_combo.currentData()
        if not data:
            self.info_label.setText("Нет доступных партий для реализации")
            return

        weight = self.weight_spin.value()
        price = data['cost'] * (1 + data['markup'] / 100)
        total = weight * price

        if weight > data['remaining']:
            self.info_label.setText(
                f"⚠ Недостаточно продукции!\n"
                f"Остаток партии: {data['remaining']:.2f} кг\n"
                f"Запрошено: {weight:.2f} кг"
            )
            self.info_label.setStyleSheet("padding: 8px; background: #ffdddd;")
        else:
            self.info_label.setText(
                f"Продукт: {data['name']}\n"
                f"Себестоимость: {data['cost']:.2f} ₽/кг\n"
                f"Наценка: {data['markup']:.0f}%\n"
                f"Цена реализации: {price:.2f} ₽/кг\n"
                f"Итого к оплате: {total:.2f} ₽"
            )
            self.info_label.setStyleSheet("padding: 8px; background: #f0f0f0;")

    def handle_save(self):
        data = self.batch_combo.currentData()
        if not data:
            QMessageBox.warning(self, "Ошибка", "Нет доступных партий")
            return

        customer = self.customer_edit.text().strip()
        if not customer:
            QMessageBox.warning(self, "Ошибка", "Введите заказчика")
            return

        weight = self.weight_spin.value()
        if weight > data['remaining'] + 1e-6:
            QMessageBox.warning(
                self, "Ошибка",
                f"Недостаточно продукции на складе.\n"
                f"Остаток: {data['remaining']:.2f} кг"
            )
            return

        price = data['cost'] * (1 + data['markup'] / 100)
        total = round(weight * price, 2)

        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            conn.start_transaction()

            cursor.execute("""
                INSERT INTO sales
                    (product_batch_id, customer, weight, total_price, sale_date, user_id)
                VALUES (%s, %s, %s, %s, NOW(), %s)
            """, (data['id'], customer, weight, total, self.parent().user_data['id']))
            sale_id = cursor.lastrowid

            cursor.execute("""
                INSERT INTO finance_transactions
                    (trans_type, amount, trans_date, description, sale_id)
                VALUES ('Доход', %s, NOW(), %s, %s)
            """, (total, f"Продажа #{sale_id}: {data['name']} ({weight} кг) — {customer}", sale_id))

            conn.commit()
            QMessageBox.information(
                self, "Готово",
                f"Продажа оформлена.\nСумма: {total:.2f} ₽"
            )
            self.accept()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Не удалось оформить продажу:\n{e}")
        finally:
            if cursor: cursor.close()
            conn.close()


class SalesTab(QWidget):
    #Вкладка «Реализация» — история продаж
    def __init__(self, user_data):
        super().__init__()
        self.user_data = user_data

        layout = QVBoxLayout()
        layout.addWidget(QLabel("Реализация готовой продукции"))

        btn_layout = QHBoxLayout()
        refresh_btn = QPushButton("Обновить")
        refresh_btn.clicked.connect(self.load_data)
        add_btn = QPushButton("+ Оформить реализацию")
        add_btn.clicked.connect(self.open_dialog)
        btn_layout.addWidget(refresh_btn)
        btn_layout.addWidget(add_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "№", "Дата", "Продукт", "Партия", "Заказчик",
            "Вес, кг", "Сумма, ₽", "Оформил"
        ])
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
            cursor.execute("""
                SELECT s.id, s.sale_date, p.name, s.product_batch_id,
                       s.customer, s.weight, s.total_price, u.username
                FROM sales s
                JOIN product_batches pb ON s.product_batch_id = pb.id
                JOIN products p ON pb.product_id = p.id
                JOIN users u ON s.user_id = u.id
                ORDER BY s.sale_date DESC
            """)
            rows = cursor.fetchall()
            self.table.setRowCount(len(rows))
            for i, row in enumerate(rows):
                self.table.setItem(i, 0, QTableWidgetItem(str(row[0])))
                self.table.setItem(i, 1, QTableWidgetItem(row[1].strftime('%d.%m.%Y %H:%M')))
                self.table.setItem(i, 2, QTableWidgetItem(row[2]))
                self.table.setItem(i, 3, QTableWidgetItem(f"№{row[3]}"))
                self.table.setItem(i, 4, QTableWidgetItem(row[4]))
                self.table.setItem(i, 5, QTableWidgetItem(f"{float(row[5]):.2f}"))
                self.table.setItem(i, 6, QTableWidgetItem(f"{float(row[6]):.2f}"))
                self.table.setItem(i, 7, QTableWidgetItem(row[7]))
            self.table.resizeColumnsToContents()
        except Exception as e:
            print(f"Ошибка загрузки продаж: {e}")
        finally:
            if cursor: cursor.close()
            conn.close()

    def open_dialog(self):
        dlg = SaleDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.load_data()