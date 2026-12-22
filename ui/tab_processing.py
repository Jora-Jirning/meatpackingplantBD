from functools import partial
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget,
                             QTableWidgetItem, QPushButton, QLabel, QDialog,
                             QFormLayout, QComboBox, QDoubleSpinBox, QMessageBox,
                             QTextEdit)
from db.connection import get_connection
from ui.widgets import make_action_buttons, wrap_top_panel


class ProcessingDialog(QDialog):
    #Форма создания/редактирования производственного акта
    def __init__(self, parent=None, act_id=None):
        super().__init__(parent)
        self.act_id = act_id
        self.setWindowTitle("Обработка сырья" if not act_id else f"Обработка №{act_id}")
        self.resize(600, 550)

        layout = QVBoxLayout()
        form = QFormLayout()

        self.recipe_combo = QComboBox()
        form.addRow("Рецептура:", self.recipe_combo)

        self.raw_weight_spin = QDoubleSpinBox()
        self.raw_weight_spin.setRange(0.01, 100000.0)
        self.raw_weight_spin.setDecimals(2)
        self.raw_weight_spin.setSuffix(" кг")
        self.raw_weight_spin.setValue(10.0)
        form.addRow("Масса сырья (всего):", self.raw_weight_spin)

        self.product_weight_spin = QDoubleSpinBox()
        self.product_weight_spin.setRange(0.01, 100000.0)
        self.product_weight_spin.setDecimals(2)
        self.product_weight_spin.setSuffix(" кг")
        self.product_weight_spin.setValue(9.5)
        form.addRow("Масса продукции (выход):", self.product_weight_spin)

        layout.addLayout(form)

        layout.addWidget(QLabel("Прогноз обработки:"))
        self.info_text = QTextEdit()
        self.info_text.setReadOnly(True)
        self.info_text.setMaximumHeight(220)
        layout.addWidget(self.info_text)

        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("ОК")
        cancel_btn = QPushButton("Отмена")
        ok_btn.clicked.connect(self.handle_save)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

        self.setLayout(layout)
        self._all_ok = True

        self.load_recipes()
        self.recipe_combo.currentIndexChanged.connect(self.update_preview)
        self.raw_weight_spin.valueChanged.connect(self.update_preview)
        self.product_weight_spin.valueChanged.connect(self.update_preview)

        if act_id:
            self.load_act()

    def load_recipes(self):
        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT r.id, p.name
                FROM recipes r
                JOIN products p ON r.product_id = p.id
                ORDER BY p.name
            """)
            for rid, name in cursor.fetchall():
                self.recipe_combo.addItem(name, rid)
        finally:
            if cursor: cursor.close()
            conn.close()

    def load_act(self):
        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT recipe_id, raw_weight_used, product_weight_produced "
                "FROM processing_acts WHERE id = %s",
                (self.act_id,)
            )
            row = cursor.fetchone()
            if row:
                idx = self.recipe_combo.findData(row[0])
                if idx >= 0:
                    self.recipe_combo.setCurrentIndex(idx)
                self.raw_weight_spin.setValue(float(row[1]))
                self.product_weight_spin.setValue(float(row[2]))
                self.update_preview()
        finally:
            if cursor: cursor.close()
            conn.close()

    def update_preview(self):
        rid = self.recipe_combo.currentData()
        if not rid:
            self.info_text.clear()
            return

        raw_w = self.raw_weight_spin.value()
        prod_w = self.product_weight_spin.value()

        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()

            cursor.execute("""
                SELECT p.name, p.markup_percent
                FROM recipes r
                JOIN products p ON r.product_id = p.id
                WHERE r.id = %s
            """, (rid,))
            product_name, markup = cursor.fetchone()
            markup = float(markup)

            cursor.execute("""
                SELECT ri.raw_material_id, rm.name, rm.unit, ri.amount,
                       (SELECT SUM(amount) FROM recipe_ingredients WHERE recipe_id = %s) AS total_rec
                FROM recipe_ingredients ri
                JOIN raw_materials rm ON ri.raw_material_id = rm.id
                WHERE ri.recipe_id = %s
            """, (rid, rid))

            lines = ["Расход сырья по рецептуре:"]
            total_cost = 0.0
            all_ok = True

            for mat_id, mat_name, unit, amount, total_rec in cursor.fetchall():
                needed = raw_w * float(amount) / float(total_rec)

                cursor.execute("""
                    SELECT COALESCE((SELECT SUM(weight) FROM purchases WHERE raw_material_id = %s), 0)
                         - COALESCE((SELECT SUM(pa.raw_weight_used * (ri2.amount / rt.total_amount))
                                     FROM processing_acts pa
                                     JOIN recipe_ingredients ri2 ON ri2.recipe_id = pa.recipe_id
                                     JOIN (SELECT recipe_id, SUM(amount) AS total_amount
                                           FROM recipe_ingredients GROUP BY recipe_id) rt
                                         ON rt.recipe_id = pa.recipe_id
                                     WHERE ri2.raw_material_id = %s
                                       AND (%s IS NULL OR pa.id != %s)), 0)
                """, (mat_id, mat_id, self.act_id, self.act_id))
                available = float(cursor.fetchone()[0])

                cursor.execute("""
                    SELECT COALESCE(SUM(total_price) / NULLIF(SUM(weight), 0), 0)
                    FROM purchases WHERE raw_material_id = %s
                """, (mat_id,))
                avg_price = float(cursor.fetchone()[0])

                cost_for_mat = needed * avg_price
                total_cost += cost_for_mat

                ok = available >= needed
                if not ok:
                    all_ok = False

                status = "✓" if ok else "✗ НЕ ХВАТАЕТ"
                lines.append(
                    f"  {mat_name}: нужно {needed:.2f} {unit}, "
                    f"есть {available:.2f} {unit} {status} (≈{cost_for_mat:.2f} ₽)"
                )

            cost_price = total_cost / prod_w if prod_w > 0 else 0
            sale_price = cost_price * (1 + markup / 100)

            lines.append("")
            lines.append(f"Продукт: {product_name}")
            lines.append(f"Себестоимость: {cost_price:.2f} ₽/кг")
            lines.append(f"Наценка: {markup:.0f}%")
            lines.append(f"Цена реализации: {sale_price:.2f} ₽/кг")
            lines.append(f"Выручка от партии ({prod_w:.2f} кг): {prod_w * sale_price:.2f} ₽")

            if not all_ok:
                lines.append("")
                lines.append("⚠ Недостаточно сырья для выполнения обработки")

            self.info_text.setPlainText("\n".join(lines))
            self._all_ok = all_ok
        finally:
            if cursor: cursor.close()
            conn.close()

    def handle_save(self):
        rid = self.recipe_combo.currentData()
        if not rid:
            QMessageBox.warning(self, "Ошибка", "Выберите рецептуру")
            return

        if not self._all_ok:
            QMessageBox.warning(self, "Ошибка", "Недостаточно сырья для обработки")
            return

        raw_w = self.raw_weight_spin.value()
        prod_w = self.product_weight_spin.value()

        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()


            if self.act_id:
                cursor.execute("""
                    SELECT COALESCE(SUM(s.weight), 0)
                    FROM sales s
                    JOIN product_batches pb ON s.product_batch_id = pb.id
                    WHERE pb.processing_act_id = %s
                """, (self.act_id,))
                sold = float(cursor.fetchone()[0])
                if prod_w < sold:
                    QMessageBox.warning(
                        self, "Ошибка",
                        f"Нельзя уменьшить вес партии ниже проданного ({sold:.2f} кг)"
                    )
                    return

            cursor.execute("""
                SELECT ri.raw_material_id, ri.amount,
                       (SELECT SUM(amount) FROM recipe_ingredients WHERE recipe_id = %s) AS total_rec
                FROM recipe_ingredients ri
                WHERE ri.recipe_id = %s
            """, (rid, rid))
            ingredients = cursor.fetchall()

            total_cost = 0.0
            for mat_id, amount, total_rec in ingredients:
                needed = raw_w * float(amount) / float(total_rec)
                cursor.execute("""
                    SELECT COALESCE(SUM(total_price) / NULLIF(SUM(weight), 0), 0)
                    FROM purchases WHERE raw_material_id = %s
                """, (mat_id,))
                avg_price = float(cursor.fetchone()[0])
                total_cost += needed * avg_price

            cost_price = total_cost / prod_w if prod_w > 0 else 0

            conn.start_transaction()

            if self.act_id:
                cursor.execute("""
                    UPDATE processing_acts
                    SET recipe_id = %s,
                        raw_weight_used = %s,
                        product_weight_produced = %s
                    WHERE id = %s
                """, (rid, raw_w, prod_w, self.act_id))
                act_id = self.act_id
            else:
                cursor.execute("""
                    INSERT INTO processing_acts
                        (recipe_id, act_date, raw_weight_used,
                         product_weight_produced, status, user_id)
                    VALUES (%s, NOW(), %s, %s, 'Завершено', %s)
                """, (rid, raw_w, prod_w, self.parent().user_data['id']))
                act_id = cursor.lastrowid

            cursor.execute("SELECT product_id FROM recipes WHERE id = %s", (rid,))
            product_id = cursor.fetchone()[0]

            cursor.execute(
                "SELECT id FROM product_batches WHERE processing_act_id = %s",
                (act_id,)
            )
            batch = cursor.fetchone()

            if batch:
                cursor.execute("""
                    UPDATE product_batches
                    SET product_id = %s,
                        weight = %s,
                        cost_price = %s
                    WHERE id = %s
                """, (product_id, prod_w, round(cost_price, 2), batch[0]))
            else:
                cursor.execute("""
                    INSERT INTO product_batches
                        (product_id, processing_act_id, weight, cost_price, production_date)
                    VALUES (%s, %s, %s, %s, NOW())
                """, (product_id, act_id, prod_w, round(cost_price, 2)))

            conn.commit()
            QMessageBox.information(
                self, "Готово",
                f"Обработка выполнена.\nСебестоимость продукции: {cost_price:.2f} ₽/кг"
            )
            self.accept()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Не удалось выполнить обработку:\n{e}")
        finally:
            if cursor: cursor.close()
            conn.close()


class ProcessingTab(QWidget):
    #Вкладка «Обработка сырья» — список производственных актов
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
        add_btn = QPushButton("+ Обработать сырьё")
        add_btn.clicked.connect(self.open_dialog)
        panel_layout.addWidget(refresh_btn)
        panel_layout.addWidget(add_btn)
        panel_layout.addStretch()
        main_layout.addWidget(wrap_top_panel(panel_layout))

        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "№", "Дата", "Продукт", "Сырьё, кг",
            "Продукт, кг", "Себест., ₽/кг", "Выполнил", "Действия"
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
                SELECT pa.id, pa.act_date, p.name, pa.raw_weight_used,
                       pa.product_weight_produced,
                       COALESCE(pb.cost_price, 0),
                       u.username
                FROM processing_acts pa
                JOIN recipes r ON pa.recipe_id = r.id
                JOIN products p ON r.product_id = p.id
                LEFT JOIN product_batches pb ON pb.processing_act_id = pa.id
                JOIN users u ON pa.user_id = u.id
                ORDER BY pa.act_date DESC, pa.id DESC
            """)
            rows = cursor.fetchall()
            self.table.setRowCount(len(rows))
            for i, row in enumerate(rows):
                act_id = row[0]
                self.table.setItem(i, 0, QTableWidgetItem(str(act_id)))
                self.table.setItem(i, 1, QTableWidgetItem(row[1].strftime('%d.%m.%Y %H:%M')))
                self.table.setItem(i, 2, QTableWidgetItem(row[2]))
                self.table.setItem(i, 3, QTableWidgetItem(f"{float(row[3]):.2f}"))
                self.table.setItem(i, 4, QTableWidgetItem(f"{float(row[4]):.2f}"))
                self.table.setItem(i, 5, QTableWidgetItem(f"{float(row[5]):.2f}"))
                self.table.setItem(i, 6, QTableWidgetItem(row[6]))

                self.table.setCellWidget(
                    i, 7,
                    make_action_buttons(
                        partial(self.edit_act, act_id),
                        partial(self.delete_act, act_id)
                    )
                )
            self.table.resizeColumnsToContents()
            self.table.setColumnWidth(7, 78)
        except Exception as e:
            print(f"Ошибка загрузки обработок: {e}")
        finally:
            if cursor: cursor.close()
            conn.close()

    def open_dialog(self):
        dlg = ProcessingDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.load_data()

    def edit_act(self, act_id):
        dlg = ProcessingDialog(self, act_id=act_id)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.load_data()

    def delete_act(self, act_id):
        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COUNT(*)
                FROM sales s
                JOIN product_batches pb ON s.product_batch_id = pb.id
                WHERE pb.processing_act_id = %s
            """, (act_id,))
            sold_count = cursor.fetchone()[0]
            if sold_count > 0:
                QMessageBox.warning(
                    self, "Ошибка",
                    "Нельзя удалить обработку: продукция из этой партии уже продана."
                )
                return
        finally:
            if cursor: cursor.close()
            conn.close()

        reply = QMessageBox.question(
            self, "Удаление", f"Удалить обработку №{act_id}?",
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
            cursor.execute("DELETE FROM product_batches WHERE processing_act_id = %s", (act_id,))
            cursor.execute("DELETE FROM processing_acts WHERE id = %s", (act_id,))
            conn.commit()
            self.load_data()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось удалить:\n{e}")
        finally:
            if cursor: cursor.close()
            conn.close()