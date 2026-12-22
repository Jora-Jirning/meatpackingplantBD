from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget,
                             QTableWidgetItem, QPushButton, QLabel, QDateEdit,
                             QGroupBox, QFormLayout)
from PyQt6.QtCore import QDate
from PyQt6.QtGui import QColor
from db.connection import get_connection


class FinanceTab(QWidget):
    #Вкладка «Финансы» — отчёт по доходам и расходам за период
    def __init__(self, user_data):
        super().__init__()
        self.user_data = user_data

        layout = QVBoxLayout()
        layout.addWidget(QLabel("Финансовый отчёт по доходам и расходам"))


        filter_box = QGroupBox("Период")
        filter_layout = QHBoxLayout()

        filter_layout.addWidget(QLabel("С:"))
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDate(QDate.currentDate().addMonths(-1))
        self.date_from.setDisplayFormat("dd.MM.yyyy")
        filter_layout.addWidget(self.date_from)

        filter_layout.addWidget(QLabel("По:"))
        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDate(QDate.currentDate())
        self.date_to.setDisplayFormat("dd.MM.yyyy")
        filter_layout.addWidget(self.date_to)

        self.apply_btn = QPushButton("Применить")
        self.apply_btn.clicked.connect(self.load_data)
        filter_layout.addWidget(self.apply_btn)

        self.reset_btn = QPushButton("Весь период")
        self.reset_btn.clicked.connect(self.reset_period)
        filter_layout.addWidget(self.reset_btn)

        filter_layout.addStretch()
        filter_box.setLayout(filter_layout)
        layout.addWidget(filter_box)


        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["Дата", "Тип", "Сумма, ₽", "Описание", "Документ"]
        )
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)


        summary_box = QGroupBox("Итоги за период")
        summary_layout = QFormLayout()

        self.income_label = QLabel("0.00 ₽")
        self.income_label.setStyleSheet("font-weight: bold; color: green;")

        self.expense_label = QLabel("0.00 ₽")
        self.expense_label.setStyleSheet("font-weight: bold; color: red;")

        self.profit_label = QLabel("0.00 ₽")
        self.profit_label.setStyleSheet("font-weight: bold; font-size: 14px;")

        self.count_label = QLabel("0")

        summary_layout.addRow("Всего доходов:", self.income_label)
        summary_layout.addRow("Всего расходов:", self.expense_label)
        summary_layout.addRow("Прибыль:", self.profit_label)
        summary_layout.addRow("Количество операций:", self.count_label)

        summary_box.setLayout(summary_layout)
        layout.addWidget(summary_box)

        self.setLayout(layout)
        self.load_data()

    def reset_period(self):

        self.date_from.setDate(QDate(2000, 1, 1))
        self.date_to.setDate(QDate.currentDate().addYears(1))
        self.load_data()

    def load_data(self):
        d_from = self.date_from.date().toString("yyyy-MM-dd")
        d_to = self.date_to.date().toString("yyyy-MM-dd") + " 23:59:59"

        conn = get_connection()
        if not conn:
            return
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT ft.id, ft.trans_date, ft.trans_type, ft.amount,
                       ft.description, ft.purchase_id, ft.sale_id
                FROM finance_transactions ft
                WHERE ft.trans_date BETWEEN %s AND %s
                ORDER BY ft.trans_date DESC
            """, (d_from, d_to))
            rows = cursor.fetchall()

            self.table.setRowCount(len(rows))
            total_income = 0.0
            total_expense = 0.0

            for i, row in enumerate(rows):
                fid, dt, ttype, amount, desc = row[0], row[1], row[2], float(row[3]), row[4]
                purchase_id, sale_id = row[5], row[6]

                doc = "—"
                if purchase_id:
                    doc = f"Закупка №{purchase_id}"
                elif sale_id:
                    doc = f"Продажа №{sale_id}"

                self.table.setItem(i, 0, QTableWidgetItem(dt.strftime('%d.%m.%Y %H:%M')))
                self.table.setItem(i, 1, QTableWidgetItem(ttype))
                self.table.setItem(i, 2, QTableWidgetItem(f"{amount:.2f}"))
                self.table.setItem(i, 3, QTableWidgetItem(desc or ""))
                self.table.setItem(i, 4, QTableWidgetItem(doc))

                # Цвет по типу
                if ttype == 'Доход':
                    self.table.item(i, 1).setForeground(QColor("green"))
                    self.table.item(i, 2).setForeground(QColor("green"))
                    total_income += amount
                else:
                    self.table.item(i, 1).setForeground(QColor("red"))
                    self.table.item(i, 2).setForeground(QColor("red"))
                    total_expense += amount

            self.table.resizeColumnsToContents()

            profit = total_income - total_expense

            self.income_label.setText(f"{total_income:.2f} ₽")
            self.expense_label.setText(f"{total_expense:.2f} ₽")
            self.profit_label.setText(f"{profit:.2f} ₽")
            self.profit_label.setStyleSheet(
                f"font-weight: bold; font-size: 14px; color: "
                f"{'green' if profit >= 0 else 'red'};"
            )
            self.count_label.setText(str(len(rows)))
        except Exception as e:
            print(f"Ошибка загрузки финансов: {e}")
        finally:
            if cursor: cursor.close()
            conn.close()