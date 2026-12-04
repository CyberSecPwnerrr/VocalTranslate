BG = "#0d1017"
SIDEBAR = "#0a0d13"
PANEL = "#141922"
CARD = "#171d28"
FIELD = "#0f141c"
BORDER = "#242c3a"
TEXT = "#e8edf5"
MUTED = "#8a95a8"
ACCENT = "#6d5efc"
ACCENT2 = "#22d3ee"
GOOD = "#34d399"
WARN = "#fbbf24"
BAD = "#f87171"

TEMPLATE = """
* {
    font-family: "Segoe UI", "Inter", "SF Pro Text", "Helvetica Neue", Arial, sans-serif;
    font-size: 13px;
    color: %(TEXT)s;
}
QMainWindow, QDialog, QMessageBox {
    background: %(BG)s;
}
QWidget#root {
    background: %(BG)s;
}
QLabel {
    background: transparent;
}
QToolTip {
    background: %(PANEL)s;
    color: %(TEXT)s;
    border: 1px solid %(BORDER)s;
    padding: 6px 8px;
}
QFrame#sidebar {
    background: %(SIDEBAR)s;
    border-right: 1px solid %(BORDER)s;
}
QLabel#brand {
    font-size: 16px;
    font-weight: 700;
}
QLabel#version {
    color: %(MUTED)s;
    font-size: 11px;
}
QPushButton#nav {
    text-align: left;
    padding: 11px 16px;
    border: none;
    border-radius: 10px;
    background: transparent;
    color: %(MUTED)s;
    font-size: 14px;
    font-weight: 600;
}
QPushButton#nav:hover {
    background: rgba(255, 255, 255, 14);
    color: %(TEXT)s;
}
QPushButton#nav:checked {
    background: rgba(109, 94, 252, 46);
    color: %(TEXT)s;
}
QLabel#h1 {
    font-size: 26px;
    font-weight: 700;
}
QLabel#h2 {
    font-size: 15px;
    font-weight: 700;
}
QLabel#muted {
    color: %(MUTED)s;
}
QLabel#hint {
    color: %(MUTED)s;
    font-size: 12px;
}
QLabel#status {
    color: %(MUTED)s;
    font-size: 13px;
}
QLabel#badge {
    background: rgba(109, 94, 252, 60);
    border-radius: 9px;
    padding: 3px 10px;
    font-weight: 700;
    font-size: 12px;
}
QLabel#state {
    color: %(MUTED)s;
    font-size: 12px;
    font-weight: 600;
}
QLabel#state[tone="good"] {
    color: %(GOOD)s;
}
QLabel#state[tone="warn"] {
    color: %(WARN)s;
}
QLabel#state[tone="bad"] {
    color: %(BAD)s;
}
QLabel#source {
    color: %(MUTED)s;
    font-size: 13px;
}
QLabel#output {
    font-size: 17px;
    font-weight: 600;
}
QLabel#output[error="true"] {
    color: %(BAD)s;
    font-size: 13px;
    font-weight: 500;
}
QLabel#output[pending="true"] {
    color: %(MUTED)s;
    font-weight: 500;
}
QLabel#empty {
    color: %(MUTED)s;
    font-size: 14px;
}
QLabel#pill {
    border-radius: 9px;
    padding: 2px 10px;
    font-weight: 700;
    font-size: 12px;
    background: rgba(138, 149, 168, 40);
}
QLabel#pill[tone="good"] {
    background: rgba(52, 211, 153, 40);
    color: %(GOOD)s;
}
QLabel#pill[tone="ok"] {
    background: rgba(251, 191, 36, 36);
    color: %(WARN)s;
}
QLabel#pill[tone="low"] {
    background: rgba(248, 113, 113, 40);
    color: %(BAD)s;
}
QFrame#card {
    background: %(CARD)s;
    border: 1px solid %(BORDER)s;
    border-radius: 16px;
}
QFrame#entry {
    background: %(CARD)s;
    border: 1px solid %(BORDER)s;
    border-radius: 16px;
}
QFrame#entry:hover {
    border: 1px solid rgba(109, 94, 252, 140);
}
QFrame#banner {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(109, 94, 252, 70), stop:1 rgba(34, 211, 238, 50));
    border: 1px solid rgba(109, 94, 252, 150);
    border-radius: 12px;
}
QPushButton#primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 %(ACCENT)s, stop:1 %(ACCENT2)s);
    color: #ffffff;
    border: none;
    border-radius: 14px;
    padding: 12px 30px;
    font-size: 15px;
    font-weight: 700;
}
QPushButton#primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8174ff, stop:1 #4fe0f5);
}
QPushButton#primary:disabled {
    background: #2a3242;
    color: %(MUTED)s;
}
QPushButton#primary[mode="running"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ef4444, stop:1 #f97316);
}
QPushButton#primary[mode="starting"] {
    background: #3a4358;
}
QPushButton#secondary, QPushButton#ghost, QToolButton#ghostTool {
    background: %(PANEL)s;
    border: 1px solid %(BORDER)s;
    border-radius: 10px;
    padding: 7px 14px;
    font-weight: 600;
}
QPushButton#secondary:hover, QPushButton#ghost:hover, QToolButton#ghostTool:hover {
    border: 1px solid %(ACCENT)s;
}
QPushButton#secondary:disabled, QPushButton#ghost:disabled, QToolButton#ghostTool:disabled {
    color: #566073;
    border: 1px solid %(BORDER)s;
}
QToolButton#ghostTool::menu-indicator {
    image: none;
    width: 0px;
}
QPushButton#link {
    background: transparent;
    border: none;
    color: %(ACCENT2)s;
    font-weight: 600;
    padding: 4px 6px;
    text-align: left;
}
QPushButton#link:hover {
    text-decoration: underline;
}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background: %(FIELD)s;
    border: 1px solid %(BORDER)s;
    border-radius: 10px;
    padding: 8px 12px;
    selection-background-color: %(ACCENT)s;
    min-height: 20px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border: 1px solid %(ACCENT)s;
}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {
    color: #566073;
}
QComboBox::drop-down {
    border: none;
    width: 30px;
}
QComboBox::down-arrow {
    image: url(%(CHEVRON)s);
    width: 12px;
    height: 8px;
}
QComboBox QAbstractItemView {
    background: %(PANEL)s;
    border: 1px solid %(BORDER)s;
    selection-background-color: rgba(109, 94, 252, 90);
    outline: 0;
    padding: 4px;
}
QMenu {
    background: %(PANEL)s;
    border: 1px solid %(BORDER)s;
    border-radius: 10px;
    padding: 6px;
}
QMenu::item {
    padding: 7px 22px;
    border-radius: 6px;
}
QMenu::item:selected {
    background: rgba(109, 94, 252, 90);
}
QCheckBox {
    spacing: 10px;
    background: transparent;
}
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 6px;
    border: 1px solid #3a4558;
    background: %(FIELD)s;
}
QCheckBox::indicator:hover {
    border: 1px solid %(ACCENT)s;
}
QCheckBox::indicator:checked {
    background: %(ACCENT)s;
    border: 1px solid %(ACCENT)s;
    image: url(%(CHECK)s);
}
QProgressBar#level {
    background: %(FIELD)s;
    border: none;
    border-radius: 4px;
    min-height: 8px;
    max-height: 8px;
}
QProgressBar#level::chunk {
    border-radius: 4px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 %(GOOD)s, stop:0.7 %(ACCENT2)s, stop:1 %(WARN)s);
}
QScrollArea {
    background: transparent;
    border: none;
}
QScrollArea > QWidget > QWidget {
    background: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #2b3447;
    border-radius: 4px;
    min-height: 40px;
}
QScrollBar::handle:vertical:hover {
    background: #3a4660;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QFrame#line {
    background: %(BORDER)s;
    max-height: 1px;
    min-height: 1px;
}
"""


def stylesheet(assets):
    values = {
        "BG": BG,
        "SIDEBAR": SIDEBAR,
        "PANEL": PANEL,
        "CARD": CARD,
        "FIELD": FIELD,
        "BORDER": BORDER,
        "TEXT": TEXT,
        "MUTED": MUTED,
        "ACCENT": ACCENT,
        "ACCENT2": ACCENT2,
        "GOOD": GOOD,
        "WARN": WARN,
        "BAD": BAD,
        "CHEVRON": (assets / "chevron_down.png").as_posix(),
        "CHECK": (assets / "check.png").as_posix(),
    }
    return TEMPLATE % values
