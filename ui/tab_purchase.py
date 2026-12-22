from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget,
                             QTableWidgetItem, QPushButton, QLabel, QDialog,
                             QFormLayout, QComboBox, QDoubleSpinBox, QMessageBox,
                             QLineEdit)
from db.connection import get_connection
from ui.widgets import make_action_buttons, wrap_top_panel
from functools import partial


class AddSupplierDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Новый поставщик")
        self.resize(350, 150)
        layout = QFormLayout()

        self.name_edit = QLineEdit()
        self.contact_edit = QLineEdit()
        layout.addRow("Название:", self.name_edit)
        layout.addRow("Контакты:", self.contact_edit)

        btn_layout = QHBoxLayout()
        ok = QPushButton("ОК")
        cancel = QPushButton("Отмена")
        ok.clicked.connect(self.handle_save)
        cancel.clicked.connect(self.reject)
        btn_layout.addWidget(ok)
        btn_layout.addWidget(cancel)
        layout.addRow(btn_layout)

        self.setLayout(layout)

    def handle_save(self):
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Ошибка", "Введите название")
            return

        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO suppliers (name, contact_info) VALUES (%s, %s)",
                (name, self.contact_edit.text().strip())
            )
            conn.commit()
            self.new_id = cursor.lastrowid
            self.new_name = name
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось добавить:\n{e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()


class AddMaterialDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Новое сырьё")
        self.resize(350, 220)
        layout = QFormLayout()

        self.name_edit = QLineEdit()
        self.unit_edit = QLineEdit("кг")

        self.price_spin = QDoubleSpinBox()
        self.price_spin.setRange(0.01, 1000000)
        self.price_spin.setDecimals(2)
        self.price_spin.setSuffix(" ₽")

        self.shelf_spin = QDoubleSpinBox()
        self.shelf_spin.setRange(1, 3650)
        self.shelf_spin.setDecimals(0)
        self.shelf_spin.setSuffix(" дн.")
        self.shelf_spin.setValue(7)

        layout.addRow("Название:", self.name_edit)
        layout.addRow("Ед. изм.:", self.unit_edit)
        layout.addRow("Цена за ед.:", self.price_spin)
        layout.addRow("Срок годности:", self.shelf_spin)

        btn_layout = QHBoxLayout()
        ok = QPushButton("ОК")
        cancel = QPushButton("Отмена")
        ok.clicked.connect(self.handle_save)
        cancel.clicked.connect(self.reject)
        btn_layout.addWidget(ok)
        btn_layout.addWidget(cancel)
        layout.addRow(btn_layout)

        self.setLayout(layout)

    def handle_save(self):
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Ошибка", "Введите название")
            return

        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO raw_materials "
                "(name, unit, price_per_unit, shelf_life_days) "
                "VALUES (%s, %s, %s, %s)",
                (name,
                 self.unit_edit.text().strip() or "кг",
                 self.price_spin.value(),
                 int(self.shelf_spin.value()))
            )
            conn.commit()
            self.new_id = cursor.lastrowid
            self.new_name = name
            self.new_price = self.price_spin.value()
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось добавить:\n{e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()


class PurchaseDialog(QDialog):
    """Форма добавления/редактирования закупки"""
    def __init__(self, parent=None, purchase_id=None):
        super().__init__(parent)
        self.purchase_id = purchase_id
        self.material_prices = {}
        self.setWindowTitle(
            "Оформление закупки" if not purchase_id else f"Закупка №{purchase_id}"
        )
        self.resize(450, 320)

        layout = QFormLayout()

        # Поставщик + кнопка добавления
        sup_row = QHBoxLayout()
        self.supplier_combo = QComboBox()
        add_sup_btn = QPushButton("+")
        add_sup_btn.setFixedWidth(30)
        add_sup_btn.setToolTip("Добавить поставщика")
        add_sup_btn.clicked.connect(self.add_supplier)
        sup_row.addWidget(self.supplier_combo)
        sup_row.addWidget(add_sup_btn)

        # Сырьё + кнопка добавления
        mat_row = QHBoxLayout()
        self.material_combo = QComboBox()
        add_mat_btn = QPushButton("+")
        add_mat_btn.setFixedWidth(30)
        add_mat_btn.setToolTip("Добавить сырьё")
        add_mat_btn.clicked.connect(self.add_material)
        mat_row.addWidget(self.material_combo)
        mat_row.addWidget(add_mat_btn)

        self.weight_spin = QDoubleSpinBox()
        self.weight_spin.setRange(0.01, 100000.0)
        self.weight_spin.setDecimals(2)
        self.weight_spin.setSuffix(" кг")
        self.weight_spin.setValue(1.0)

        self.price_label = QLabel("—")
        self.total_label = QLabel("0.00 ₽")

        layout.addRow("Поставщик:", sup_row)
        layout.addRow("Сырьё:", mat_row)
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

        if purchase_id:
            self.load_purchase()

    def load_dictionaries(self):
        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()

            cursor.execute("SELECT id, name FROM suppliers ORDER BY name")
            for sid, name in cursor.fetchall():
                self.supplier_combo.addItem(name, sid)

            cursor.execute(
                "SELECT id, name, price_per_unit FROM raw_materials ORDER BY name"
            )
            for mid, name, price in cursor.fetchall():
                price = float(price)
                self.material_prices[mid] = price
                self.material_combo.addItem(f"{name} ({price:.2f} ₽/кг)", mid)
        finally:
            if cursor:
                cursor.close()
            conn.close()

    def load_purchase(self):
        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT supplier_id, raw_material_id, weight "
                "FROM purchases WHERE id = %s",
                (self.purchase_id,)
            )
            row = cursor.fetchone()
            if row:
                sup_idx = self.supplier_combo.findData(row[0])
                if sup_idx >= 0:
                    self.supplier_combo.setCurrentIndex(sup_idx)

                mat_idx = self.material_combo.findData(row[1])
                if mat_idx >= 0:
                    self.material_combo.setCurrentIndex(mat_idx)

                self.weight_spin.setValue(float(row[2]))
                self.update_total()
        finally:
            if cursor:
                cursor.close()
            conn.close()

    def add_supplier(self):
        dlg = AddSupplierDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.supplier_combo.addItem(dlg.new_name, dlg.new_id)
            self.supplier_combo.setCurrentIndex(self.supplier_combo.count() - 1)

    def add_material(self):
        dlg = AddMaterialDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.material_prices[dlg.new_id] = dlg.new_price
            self.material_combo.addItem(
                f"{dlg.new_name} ({dlg.new_price:.2f} ₽/кг)",
                dlg.new_id
            )
            self.material_combo.setCurrentIndex(self.material_combo.count() - 1)
            self.update_total()

    def update_total(self):
        mid = self.material_combo.currentData()
        if mid is None:
            return
        price = self.material_prices.get(mid, 0.0)
        self.price_label.setText(f"{price:.2f} ₽")
        total = price * self.weight_spin.value()
        self.total_label.setText(f"{total:.2f} ₽")

    def handle_save(self):
        supplier_id = self.supplier_combo.currentData()
        material_id = self.material_combo.currentData()
        weight = self.weight_spin.value()

        if not supplier_id or material_id is None:
            QMessageBox.warning(self, "Ошибка", "Выберите поставщика и сырьё")
            return

        price = self.material_prices.get(material_id, 0.0)
        total_price = round(price * weight, 2)

        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            conn.start_transaction()

            if self.purchase_id:
                cursor.execute("""
                    UPDATE purchases
                    SET supplier_id = %s,
                        raw_material_id = %s,
                        weight = %s,
                        total_price = %s
                    WHERE id = %s
                """, (supplier_id, material_id, weight, total_price, self.purchase_id))

                cursor.execute("""
                    UPDATE finance_transactions
                    SET amount = %s,
                        description = %s
                    WHERE purchase_id = %s
                """, (total_price,
                      f"Закупка сырья #{self.purchase_id} ({weight:.2f} кг)",
                      self.purchase_id))
            else:
                cursor.execute("""
                    INSERT INTO purchases
                        (supplier_id, raw_material_id, weight, total_price,
                         purchase_date, user_id)
                    VALUES (%s, %s, %s, %s, NOW(), %s)
                """, (supplier_id, material_id, weight, total_price,
                      self.parent().user_data['id']))
                purchase_id = cursor.lastrowid

                cursor.execute("""
                    INSERT INTO finance_transactions
                        (trans_type, amount, trans_date, description, purchase_id)
                    VALUES ('Расход', %s, NOW(), %s, %s)
                """, (total_price,
                      f"Закупка сырья #{purchase_id} ({weight:.2f} кг)",
                      purchase_id))

            conn.commit()
            QMessageBox.information(
                self, "Готово", f"Закупка сохранена на сумму {total_price:.2f} ₽"
            )
            self.accept()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить:\n{e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()


class PurchaseTab(QWidget):
    #Вкладка «Закупка» — история поставок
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

        add_btn = QPushButton("+ Оформить закупку")
        add_btn.clicked.connect(self.open_add_dialog)

        panel_layout.addWidget(refresh_btn)
        panel_layout.addWidget(add_btn)
        panel_layout.addStretch()

        main_layout.addWidget(wrap_top_panel(panel_layout))

        # Таблица
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "№", "Дата", "Поставщик", "Сырьё",
            "Вес, кг", "Сумма, ₽", "Оформил", "Действия"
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
            cursor.execute("""
                SELECT p.id,
                       p.purchase_date,
                       s.name,
                       rm.name,
                       p.weight,
                       p.total_price,
                       u.username
                FROM purchases p
                JOIN suppliers s ON p.supplier_id = s.id
                JOIN raw_materials rm ON p.raw_material_id = rm.id
                JOIN users u ON p.user_id = u.id
                ORDER BY p.purchase_date DESC, p.id DESC
            """)
            rows = cursor.fetchall()

            self.table.setRowCount(len(rows))

            for i, row in enumerate(rows):
                pid = row[0]
                self.table.setItem(i, 0, QTableWidgetItem(str(pid)))
                self.table.setItem(
                    i, 1, QTableWidgetItem(row[1].strftime('%d.%m.%Y %H:%M'))
                )
                self.table.setItem(i, 2, QTableWidgetItem(row[2]))
                self.table.setItem(i, 3, QTableWidgetItem(row[3]))
                self.table.setItem(i, 4, QTableWidgetItem(f"{float(row[4]):.2f}"))
                self.table.setItem(i, 5, QTableWidgetItem(f"{float(row[5]):.2f}"))
                self.table.setItem(i, 6, QTableWidgetItem(row[6]))

                self.table.setCellWidget(
                    i, 7,
                    make_action_buttons(
                        partial(self.edit_purchase, pid),
                        partial(self.delete_purchase, pid)
                    )
                )

            self.table.resizeColumnsToContents()
            self.table.setColumnWidth(7, 78)

        except Exception as e:
            print(f"Ошибка загрузки закупок: {e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()

    def open_add_dialog(self):
        dlg = PurchaseDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.load_data()

    def edit_purchase(self, pid):
        dlg = PurchaseDialog(self, purchase_id=pid)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.load_data()

    def delete_purchase(self, pid):
        reply = QMessageBox.question(
            self, "Удаление",
            f"Удалить закупку №{pid}?\n"
            f"Связанная запись о расходе в финансах тоже будет удалена.",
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