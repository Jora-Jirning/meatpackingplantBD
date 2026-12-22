STYLESHEET = """
QMainWindow, QWidget {
    background-color: #d9d9d9;
    color: #222;
}
QTabWidget::pane {
    border: 1px solid #888;
    background: #d9d9d9;
}
QTabBar::tab {
    background: #5a5a5a;
    color: white;
    padding: 8px 18px;
    border: 1px solid #333;
    border-bottom: none;
    font-weight: bold;
    min-width: 90px;
}
QTabBar::tab:selected {
    background: #3a3a3a;
}
QTabBar::tab:hover:!selected {
    background: #6a6a6a;
}
QTableWidget {
    background-color: #e8e8e8;
    alternate-background-color: #dcdcdc;
    gridline-color: #aaa;
    border: 1px solid #999;
}
QHeaderView::section {
    background-color: #c0c0c0;
    padding: 4px 8px;
    border: 1px solid #999;
    font-weight: bold;
}
QPushButton {
    background-color: #c0c0c0;
    border: 1px solid #777;
    padding: 5px 12px;
    color: #222;
}
QPushButton:hover {
    background-color: #d0d0d0;
}
QPushButton:pressed {
    background-color: #a0a0a0;
}
QWidget#topPanel {
    background-color: #5a5a5a;
}
QWidget#topPanel QPushButton {
    background-color: #c0c0c0;
    border: 1px solid #333;
}
QWidget#topPanel QLabel {
    color: white;
    background: transparent;
}
"""