from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget,
                             QTableWidgetItem, QPushButton, QLabel, QDialog,
                             QFormLayout, QComboBox, QDoubleSpinBox, QMessageBox,
                             QLineEdit, QPlainTextEdit)
from db.connection import get_connection
from ui.widgets import make_action_buttons, wrap_top_panel
from functools import partial


class AddProductDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Новая продукция")
        self.resize(350, 200)
        layout = QFormLayout()

        self.name_edit = QLineEdit()

        self.shelf_spin = QDoubleSpinBox()
        self.shelf_spin.setRange(1, 365)
        self.shelf_spin.setDecimals(0)
        self.shelf_spin.setSuffix(" дн.")
        self.shelf_spin.setValue(14)

        self.markup_spin = QDoubleSpinBox()
        self.markup_spin.setRange(0, 500)
        self.markup_spin.setDecimals(2)
        self.markup_spin.setSuffix(" %")
        self.markup_spin.setValue(20.0)

        layout.addRow("Название:", self.name_edit)
        layout.addRow("Срок годности:", self.shelf_spin)
        layout.addRow("Наценка:", self.markup_spin)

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
                "INSERT INTO products (name, shelf_life_days, markup_percent) "
                "VALUES (%s, %s, %s)",
                (name, int(self.shelf_spin.value()), self.markup_spin.value())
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


class IngredientRow(QWidget):
    def __init__(self, materials, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)

        self.material_combo = QComboBox()
        for mid, name, unit in materials:
            self.material_combo.addItem(f"{name} ({unit})", mid)
        self.material_combo.setMinimumWidth(200)

        self.amount_spin = QDoubleSpinBox()
        self.amount_spin.setRange(0.001, 100000)
        self.amount_spin.setDecimals(3)
        self.amount_spin.setValue(1.0)
        self.amount_spin.setFixedWidth(120)

        del_btn = QPushButton("✕")
        del_btn.setFixedWidth(30)
        del_btn.setStyleSheet("padding: 0px; margin: 0px;")
        del_btn.clicked.connect(self._remove)

        layout.addWidget(self.material_combo)
        layout.addWidget(self.amount_spin)
        layout.addWidget(del_btn)
        layout.addStretch()
        self.setLayout(layout)

    def _remove(self):
        if self.parent():
            self.parent().remove_ingredient_row(self)

    def get_data(self):
        return (self.material_combo.currentData(), self.amount_spin.value())


class IngredientsContainer(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.materials = []
        self.rows = []
        self.layout = QVBoxLayout()
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(self.layout)

    def set_materials(self, materials):
        self.materials = materials

    def add_row(self, material_id=None, amount=None):
        row = IngredientRow(self.materials, self)
        self.layout.addWidget(row)
        self.rows.append(row)
        if material_id is not None:
            idx = row.material_combo.findData(material_id)
            if idx >= 0:
                row.material_combo.setCurrentIndex(idx)
        if amount is not None:
            row.amount_spin.setValue(float(amount))
        return row

    def remove_ingredient_row(self, row):
        if row in self.rows:
            self.rows.remove(row)
            self.layout.removeWidget(row)
            row.deleteLater()

    def get_all(self):
        return [r.get_data() for r in self.rows]


class RecipeDialog(QDialog):
    #Форма добавления/редактирования рецептуры
    def __init__(self, parent=None, recipe_id=None):
        super().__init__(parent)
        self.recipe_id = recipe_id
        self.setWindowTitle(
            "Рецептура" if not recipe_id else f"Рецептура №{recipe_id}"
        )
        self.resize(600, 500)

        layout = QVBoxLayout()
        form = QFormLayout()

        prod_row = QHBoxLayout()
        self.product_combo = QComboBox()
        add_prod_btn = QPushButton("+")
        add_prod_btn.setFixedWidth(30)
        add_prod_btn.clicked.connect(self.add_product)
        prod_row.addWidget(self.product_combo)
        prod_row.addWidget(add_prod_btn)
        form.addRow("Продукция:", prod_row)

        self.desc_edit = QPlainTextEdit()
        self.desc_edit.setMaximumHeight(70)
        form.addRow("Описание:", self.desc_edit)

        layout.addLayout(form)

        layout.addWidget(QLabel("Ингредиенты (сырьё и количество):"))
        self.ingredients_container = IngredientsContainer(self)
        layout.addWidget(self.ingredients_container)

        add_ing_btn = QPushButton("+ Добавить ингредиент")
        add_ing_btn.clicked.connect(lambda: self.ingredients_container.add_row())
        layout.addWidget(add_ing_btn)

        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("ОК")
        cancel_btn = QPushButton("Отмена")
        ok_btn.clicked.connect(self.handle_save)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

        self.setLayout(layout)
        self.load_data()

    def load_data(self):
        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()

            cursor.execute("SELECT id, name FROM products ORDER BY name")
            for pid, name in cursor.fetchall():
                self.product_combo.addItem(name, pid)

            cursor.execute(
                "SELECT id, name, unit FROM raw_materials ORDER BY name"
            )
            materials = cursor.fetchall()
            self.ingredients_container.set_materials(materials)

            if self.recipe_id:
                cursor.execute(
                    "SELECT product_id, description FROM recipes WHERE id = %s",
                    (self.recipe_id,)
                )
                r = cursor.fetchone()
                if r:
                    idx = self.product_combo.findData(r[0])
                    if idx >= 0:
                        self.product_combo.setCurrentIndex(idx)
                    self.desc_edit.setPlainText(r[1] or "")

                cursor.execute(
                    "SELECT raw_material_id, amount FROM recipe_ingredients "
                    "WHERE recipe_id = %s",
                    (self.recipe_id,)
                )
                for mid, amount in cursor.fetchall():
                    self.ingredients_container.add_row(
                        material_id=mid, amount=amount
                    )
            else:
                self.ingredients_container.add_row()
        finally:
            if cursor:
                cursor.close()
            conn.close()

    def add_product(self):
        dlg = AddProductDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.product_combo.addItem(dlg.new_name, dlg.new_id)
            self.product_combo.setCurrentIndex(self.product_combo.count() - 1)

    def handle_save(self):
        product_id = self.product_combo.currentData()
        if not product_id:
            QMessageBox.warning(self, "Ошибка", "Выберите продукцию")
            return

        ingredients = self.ingredients_container.get_all()
        if not ingredients:
            QMessageBox.warning(self, "Ошибка", "Добавьте хотя бы один ингредиент")
            return

        material_ids = [m for m, _ in ingredients]
        if len(material_ids) != len(set(material_ids)):
            QMessageBox.warning(self, "Ошибка", "Ингредиенты не должны повторяться")
            return

        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            conn.start_transaction()

            if self.recipe_id:
                cursor.execute(
                    "UPDATE recipes SET product_id = %s, description = %s WHERE id = %s",
                    (product_id,
                     self.desc_edit.toPlainText().strip(),
                     self.recipe_id)
                )
                cursor.execute(
                    "DELETE FROM recipe_ingredients WHERE recipe_id = %s",
                    (self.recipe_id,)
                )
                rid = self.recipe_id
            else:
                cursor.execute(
                    "INSERT INTO recipes (product_id, description, user_id) "
                    "VALUES (%s, %s, %s)",
                    (product_id,
                     self.desc_edit.toPlainText().strip(),
                     self.parent().user_data['id'])
                )
                rid = cursor.lastrowid

            for material_id, amount in ingredients:
                cursor.execute(
                    "INSERT INTO recipe_ingredients "
                    "(recipe_id, raw_material_id, amount) "
                    "VALUES (%s, %s, %s)",
                    (rid, material_id, amount)
                )

            conn.commit()
            QMessageBox.information(self, "Готово", "Рецептура сохранена")
            self.accept()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить:\n{e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()


class RecipeTab(QWidget):
    #Вкладка «Рецептура»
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

        add_btn = QPushButton("+ Добавить рецептуру")
        add_btn.clicked.connect(self.open_add_dialog)

        panel_layout.addWidget(refresh_btn)
        panel_layout.addWidget(add_btn)
        panel_layout.addStretch()

        main_layout.addWidget(wrap_top_panel(panel_layout))


        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "№", "Продукция", "Срок годности",
            "Ингредиенты", "Наценка, %", "Действия"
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
                SELECT r.id,
                       p.name,
                       p.shelf_life_days,
                       GROUP_CONCAT(
                           CONCAT(rm.name, ' — ', ri.amount, ' ', rm.unit)
                           SEPARATOR '; '
                       ) AS ingredients,
                       p.markup_percent
                FROM recipes r
                JOIN products p ON r.product_id = p.id
                LEFT JOIN recipe_ingredients ri ON ri.recipe_id = r.id
                LEFT JOIN raw_materials rm ON ri.raw_material_id = rm.id
                GROUP BY r.id, p.name, p.shelf_life_days, p.markup_percent
                ORDER BY r.id
            """)
            rows = cursor.fetchall()
            self.table.setRowCount(len(rows))

            for i, row in enumerate(rows):
                rid = row[0]
                self.table.setItem(i, 0, QTableWidgetItem(str(rid)))
                self.table.setItem(i, 1, QTableWidgetItem(row[1]))
                self.table.setItem(i, 2, QTableWidgetItem(str(row[2])))
                self.table.setItem(i, 3, QTableWidgetItem(row[3] or ""))
                self.table.setItem(i, 4, QTableWidgetItem(f"{float(row[4]):.2f}"))

                self.table.setCellWidget(
                    i, 5,
                    make_action_buttons(
                        partial(self.edit_recipe, rid),
                        partial(self.delete_recipe, rid)
                    )
                )

            self.table.resizeColumnsToContents()
            self.table.setColumnWidth(5, 78)
        except Exception as e:
            print(f"Ошибка загрузки рецептур: {e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()

    def open_add_dialog(self):
        dlg = RecipeDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.load_data()

    def edit_recipe(self, rid):
        dlg = RecipeDialog(self, recipe_id=rid)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.load_data()

    def delete_recipe(self, rid):
        reply = QMessageBox.question(
            self, "Удаление",
            f"Удалить рецептуру №{rid}?\n"
            f"Ингредиенты рецептуры также будут удалены.",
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
            cursor.execute("DELETE FROM recipes WHERE id = %s", (rid,))
            conn.commit()
            self.load_data()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось удалить:\n{e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()