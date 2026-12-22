from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget,
                             QTableWidgetItem, QPushButton, QLabel, QDialog,
                             QFormLayout, QComboBox, QMessageBox, QLineEdit)
from db.connection import get_connection
from utils.auth import hash_password
from ui.widgets import make_action_buttons, wrap_top_panel
from functools import partial


class UserDialog(QDialog):
    #Форма добавления/редактирования пользователя
    def __init__(self, parent=None, user_id=None):
        super().__init__(parent)
        self.user_id = user_id
        self.setWindowTitle(
            "Пользователь" if not user_id else f"Пользователь №{user_id}"
        )
        self.resize(400, 260)

        layout = QFormLayout()

        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("Логин")
        layout.addRow("Логин:", self.username_edit)

        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        if user_id:
            self.password_edit.setPlaceholderText("Оставьте пустым, чтобы не менять")
        else:
            self.password_edit.setPlaceholderText("Пароль")
        layout.addRow("Пароль:", self.password_edit)

        self.role_combo = QComboBox()
        layout.addRow("Роль:", self.role_combo)

        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("ОК")
        cancel_btn = QPushButton("Отмена")
        ok_btn.clicked.connect(self.handle_save)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addRow(btn_layout)

        self.setLayout(layout)
        self.load_roles()

        if user_id:
            self.load_user()

    def load_roles(self):
        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT id, name FROM roles ORDER BY id")
            for rid, name in cursor.fetchall():
                self.role_combo.addItem(name, rid)
        finally:
            if cursor:
                cursor.close()
            conn.close()

    def load_user(self):
        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT username, role_id FROM users WHERE id = %s",
                (self.user_id,)
            )
            row = cursor.fetchone()
            if row:
                self.username_edit.setText(row[0])
                idx = self.role_combo.findData(row[1])
                if idx >= 0:
                    self.role_combo.setCurrentIndex(idx)
        finally:
            if cursor:
                cursor.close()
            conn.close()

    def handle_save(self):
        username = self.username_edit.text().strip()
        password = self.password_edit.text().strip()
        role_id = self.role_combo.currentData()

        if not username:
            QMessageBox.warning(self, "Ошибка", "Введите логин")
            return
        if not role_id:
            QMessageBox.warning(self, "Ошибка", "Выберите роль")
            return
        if not self.user_id and not password:
            QMessageBox.warning(self, "Ошибка", "Введите пароль")
            return
        if self.user_id == 1 and role_id != 1:
            QMessageBox.warning(
                self, "Ошибка",
                "Нельзя снять роль администратора с главного пользователя admin"
            )
            return

        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()

            if self.user_id:
                cursor.execute(
                    "SELECT id FROM users WHERE username = %s AND id != %s",
                    (username, self.user_id)
                )
            else:
                cursor.execute(
                    "SELECT id FROM users WHERE username = %s", (username,)
                )

            if cursor.fetchone():
                QMessageBox.warning(
                    self, "Ошибка", f"Пользователь «{username}» уже существует"
                )
                return

            if self.user_id:
                if password:
                    cursor.execute(
                        "UPDATE users SET username = %s, password_hash = %s, "
                        "role_id = %s WHERE id = %s",
                        (username, hash_password(password), role_id, self.user_id)
                    )
                else:
                    cursor.execute(
                        "UPDATE users SET username = %s, role_id = %s WHERE id = %s",
                        (username, role_id, self.user_id)
                    )
            else:
                cursor.execute(
                    "INSERT INTO users (username, password_hash, role_id) "
                    "VALUES (%s, %s, %s)",
                    (username, hash_password(password), role_id)
                )

            conn.commit()
            QMessageBox.information(self, "Готово", "Пользователь сохранён")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить:\n{e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()


class UsersTab(QWidget):
    #Вкладка «Пользователи» — учётные записи
    def __init__(self, user_data):
        super().__init__()
        self.user_data = user_data

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Тёмная панель
        panel_layout = QHBoxLayout()
        panel_layout.setContentsMargins(10, 8, 10, 8)

        refresh_btn = QPushButton("Обновить")
        refresh_btn.clicked.connect(self.load_data)

        add_btn = QPushButton("+ Добавить пользователя")
        add_btn.clicked.connect(self.open_add_dialog)

        panel_layout.addWidget(refresh_btn)
        panel_layout.addWidget(add_btn)
        panel_layout.addStretch()

        main_layout.addWidget(wrap_top_panel(panel_layout))

        # Таблица
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["ID", "Логин", "Роль", "Действия"])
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
                SELECT u.id, u.username, r.name
                FROM users u
                JOIN roles r ON u.role_id = r.id
                ORDER BY u.id
            """)
            rows = cursor.fetchall()
            self.table.setRowCount(len(rows))

            for i, row in enumerate(rows):
                uid = row[0]
                self.table.setItem(i, 0, QTableWidgetItem(str(uid)))
                self.table.setItem(i, 1, QTableWidgetItem(row[1]))
                self.table.setItem(i, 2, QTableWidgetItem(row[2]))

                self.table.setCellWidget(
                    i, 3,
                    make_action_buttons(
                        partial(self.edit_user, uid),
                        partial(self.delete_user, uid)
                    )
                )

            self.table.resizeColumnsToContents()
            self.table.setColumnWidth(3, 78)
        except Exception as e:
            print(f"Ошибка загрузки пользователей: {e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()

    def open_add_dialog(self):
        dlg = UserDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.load_data()

    def edit_user(self, uid):
        dlg = UserDialog(self, user_id=uid)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.load_data()

    def delete_user(self, uid):
        if uid == self.user_data['id']:
            QMessageBox.warning(self, "Ошибка", "Нельзя удалить самого себя")
            return
        if uid == 1:
            QMessageBox.warning(
                self, "Ошибка", "Нельзя удалить главного администратора"
            )
            return

        reply = QMessageBox.question(
            self, "Удаление", f"Удалить пользователя №{uid}?",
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
            cursor.execute("""
                SELECT
                    (SELECT COUNT(*) FROM purchases WHERE user_id = %s) +
                    (SELECT COUNT(*) FROM recipes WHERE user_id = %s) +
                    (SELECT COUNT(*) FROM processing_acts WHERE user_id = %s) +
                    (SELECT COUNT(*) FROM sales WHERE user_id = %s) AS cnt
            """, (uid, uid, uid, uid))
            cnt = cursor.fetchone()[0]
            if cnt > 0:
                QMessageBox.warning(
                    self, "Ошибка",
                    f"Пользователь связан с {cnt} документами.\n"
                    f"Удаление невозможно (нарушится целостность данных)."
                )
                return

            cursor.execute("DELETE FROM users WHERE id = %s", (uid,))
            conn.commit()
            self.load_data()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось удалить:\n{e}")
        finally:
            if cursor:
                cursor.close()
            conn.close()