from PyQt6.QtWidgets import QWidget, QHBoxLayout, QPushButton


def make_action_buttons(on_edit, on_delete):
    #Кнопки карндаша и крестика для строки таблицы
    w = QWidget()
    w.setStyleSheet("background: transparent;")
    layout = QHBoxLayout(w)
    layout.setContentsMargins(2, 2, 2, 2)
    layout.setSpacing(2)

    if on_edit is not None:
        btn_edit = QPushButton("✎")
        btn_edit.setFixedSize(30, 26)
        btn_edit.setStyleSheet(
            "padding: 0px; margin: 0px; "
            "font-family: 'Segoe UI Symbol', sans-serif; font-size: 14px;"
        )
        btn_edit.setToolTip("Редактировать")
        btn_edit.clicked.connect(lambda: on_edit())
        layout.addWidget(btn_edit)

    btn_del = QPushButton("✕")
    btn_del.setFixedSize(30, 26)
    btn_del.setStyleSheet(
        "padding: 0px; margin: 0px; "
        "font-family: 'Segoe UI Symbol', sans-serif; font-size: 14px;"
    )
    btn_del.setToolTip("Удалить")
    btn_del.clicked.connect(lambda: on_delete())
    layout.addWidget(btn_del)

    return w


def wrap_top_panel(layout):
    #Тёмная панель сверху вкладки
    w = QWidget()
    w.setObjectName("topPanel")
    w.setLayout(layout)
    return w