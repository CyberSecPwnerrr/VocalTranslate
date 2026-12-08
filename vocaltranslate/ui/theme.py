BG = "#0b0c0f"
SIDEBAR = "#08090b"
PANEL = "#121418"
CARD = "#15181d"
FIELD = "#0e1014"
BORDER = "#22262d"
BORDER_HI = "#343942"
TEXT = "#eceef1"
MUTED = "#8b919c"
FAINT = "#5b616c"
ACCENT = "#c8f25a"
ACCENT_HOVER = "#d6f77f"
ACCENT_INK = "#0b0c0f"
GOOD = "#c8f25a"
WARN = "#f5b84b"
BAD = "#ff6b5e"

TEMPLATE = """
* {
    font-family: "Segoe UI Variable Text", "Segoe UI", "Inter", "SF Pro Text", "Helvetica Neue", Arial, sans-serif;
    font-size: 13px;
    color: %(TEXT)s;
    outline: none;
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
    border: 1px solid %(BORDER_HI)s;
    padding: 6px 9px;
}
QFrame#sidebar {
    background: rgba(8, 9, 11, 150);
    border-right: 1px solid rgba(255, 255, 255, 14);
}
QFrame#indicator {
    background: %(ACCENT)s;
    border-radius: 2px;
}
QLabel#brand {
    font-size: 16px;
    font-weight: 700;
}
QLabel#version {
    color: %(FAINT)s;
    font-size: 11px;
}
QPushButton#nav {
    text-align: left;
    padding: 9px 18px;
    border: none;
    border-radius: 9px;
    background: transparent;
    color: %(MUTED)s;
    font-size: 14px;
    font-weight: 600;
}
QPushButton#nav:hover {
    background: rgba(255, 255, 255, 12);
    color: %(TEXT)s;
}
QPushButton#nav:checked {
    background: rgba(200, 242, 90, 18);
    color: %(ACCENT)s;
}
QLabel#h1 {
    font-size: 28px;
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
    color: %(FAINT)s;
    font-size: 12px;
}
QLabel#status {
    color: %(MUTED)s;
    font-size: 13px;
}
QLabel#partial {
    color: %(MUTED)s;
    font-size: 14px;
    font-style: italic;
}
QLabel#lag {
    color: %(MUTED)s;
    font-size: 12px;
}
QLabel#engineinfo {
    color: %(FAINT)s;
    font-size: 11px;
}
QLabel#empty {
    color: %(FAINT)s;
    font-size: 14px;
    padding: 30px;
}
QFrame#card {
    background: rgba(255, 255, 255, 9);
    border: 1px solid rgba(255, 255, 255, 20);
    border-radius: 16px;
}
QFrame#stage {
    background: rgba(255, 255, 255, 7);
    border: 1px solid rgba(255, 255, 255, 18);
    border-radius: 16px;
}
QFrame#entry {
    background: rgba(255, 255, 255, 9);
    border: 1px solid rgba(255, 255, 255, 20);
    border-radius: 16px;
}
QFrame#banner {
    background: rgba(200, 242, 90, 16);
    border: 1px solid rgba(200, 242, 90, 70);
    border-radius: 12px;
}
QLabel#badge {
    background: rgba(255, 255, 255, 14);
    color: %(TEXT)s;
    border-radius: 6px;
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#target {
    background: rgba(200, 242, 90, 22);
    color: %(ACCENT)s;
    border-radius: 6px;
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#who {
    background: rgba(255, 255, 255, 14);
    color: %(MUTED)s;
    border-radius: 6px;
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#who[channel="speaker"] {
    background: rgba(245, 184, 75, 28);
    color: %(WARN)s;
}
QPlainTextEdit {
    background: %(FIELD)s;
    border: 1px solid %(BORDER)s;
    border-radius: 9px;
    padding: 9px 12px;
    selection-background-color: %(ACCENT)s;
    selection-color: %(ACCENT_INK)s;
}
QPlainTextEdit:focus {
    border: 1px solid %(ACCENT)s;
}
QListWidget {
    background: %(FIELD)s;
    border: 1px solid %(BORDER)s;
    border-radius: 10px;
    padding: 4px;
}
QListWidget::item {
    padding: 10px 12px;
    border-radius: 8px;
}
QListWidget::item:hover {
    background: rgba(255, 255, 255, 10);
}
QListWidget::item:selected {
    background: rgba(200, 242, 90, 26);
    color: %(ACCENT)s;
}
QFrame#tile {
    background: rgba(255, 255, 255, 9);
    border: 1px solid rgba(255, 255, 255, 20);
    border-radius: 16px;
}
QLabel#stat {
    font-size: 26px;
    font-weight: 700;
    color: %(ACCENT)s;
}
QLabel#statname {
    color: %(FAINT)s;
    font-size: 11px;
    font-weight: 700;
}
QProgressBar#tour {
    background: %(FIELD)s;
    border: none;
    border-radius: 3px;
    min-height: 6px;
    max-height: 6px;
    text-align: center;
}
QProgressBar#tour::chunk {
    background: %(ACCENT)s;
    border-radius: 3px;
}
QLabel#section {
    color: %(FAINT)s;
    font-size: 11px;
    font-weight: 700;
    padding: 8px 4px 2px 4px;
}
QLabel#arrow {
    color: %(FAINT)s;
    font-size: 12px;
}
QLabel#source {
    color: %(MUTED)s;
    font-size: 14px;
}
QLabel#output {
    color: %(TEXT)s;
    font-size: 17px;
    font-weight: 600;
}
QLabel#output[pending="true"] {
    color: %(FAINT)s;
    font-weight: 400;
    font-style: italic;
}
QLabel#output[error="true"] {
    color: %(BAD)s;
    font-size: 13px;
    font-weight: 500;
}
QLabel#state {
    font-size: 11px;
    font-weight: 700;
    color: %(MUTED)s;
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
QLabel#pill {
    border-radius: 9px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 700;
    background: rgba(255, 255, 255, 14);
}
QLabel#pill[tone="good"] {
    background: rgba(200, 242, 90, 26);
    color: %(GOOD)s;
}
QLabel#pill[tone="ok"] {
    background: rgba(245, 184, 75, 26);
    color: %(WARN)s;
}
QLabel#pill[tone="low"] {
    background: rgba(255, 107, 94, 26);
    color: %(BAD)s;
}
QPushButton#secondary {
    background: rgba(255, 255, 255, 12);
    border: 1px solid rgba(255, 255, 255, 28);
    border-radius: 10px;
    padding: 9px 18px;
    font-weight: 600;
}
QPushButton#secondary:hover {
    background: rgba(255, 255, 255, 22);
}
QPushButton#secondary:disabled {
    color: %(FAINT)s;
    border-color: %(BORDER)s;
    background: transparent;
}
QPushButton#primary {
    background: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 1, stop: 0 %(ACCENT)s, stop: 1 #8ff0b0);
    color: %(ACCENT_INK)s;
    border: none;
    border-radius: 10px;
    padding: 9px 18px;
    font-weight: 700;
}
QPushButton#primary:hover {
    background: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 1, stop: 0 %(ACCENT_HOVER)s, stop: 1 #a6f6c0);
}
QPushButton#primary:disabled {
    background: %(BORDER)s;
    color: %(FAINT)s;
}
QPushButton#ghost, QToolButton#ghostTool {
    background: transparent;
    border: 1px solid rgba(255, 255, 255, 22);
    border-radius: 10px;
    padding: 6px 12px;
    color: %(MUTED)s;
    font-weight: 600;
    font-size: 12px;
}
QPushButton#ghost:hover, QToolButton#ghostTool:hover {
    border-color: %(BORDER_HI)s;
    color: %(TEXT)s;
    background: rgba(255, 255, 255, 10);
}
QPushButton#ghost:disabled, QToolButton#ghostTool:disabled {
    color: %(FAINT)s;
    border-color: %(BORDER)s;
    background: transparent;
}
QToolButton#ghostTool::menu-indicator {
    image: none;
    width: 0px;
}
QLineEdit, QSpinBox, QDoubleSpinBox {
    background: rgba(0, 0, 0, 80);
    border: 1px solid rgba(255, 255, 255, 20);
    border-radius: 10px;
    padding: 9px 12px;
    selection-background-color: %(ACCENT)s;
    selection-color: %(ACCENT_INK)s;
}
QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {
    border-color: %(BORDER_HI)s;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: 1px solid %(ACCENT)s;
}
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {
    color: %(FAINT)s;
}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    width: 0px;
    border: none;
}
QComboBox {
    background: rgba(0, 0, 0, 80);
    border: 1px solid rgba(255, 255, 255, 20);
    border-radius: 10px;
    padding: 9px 12px;
    min-height: 18px;
}
QComboBox::drop-down {
    border: none;
    width: 30px;
}
QComboBox::down-arrow {
    image: url("%(CHEVRON)s");
    width: 12px;
    height: 8px;
}
QComboBox QAbstractItemView {
    background: %(PANEL)s;
    border: 1px solid %(BORDER_HI)s;
    border-radius: 8px;
    padding: 4px;
    selection-background-color: rgba(200, 242, 90, 30);
    selection-color: %(ACCENT)s;
    outline: none;
}
QMenu {
    background: %(PANEL)s;
    border: 1px solid %(BORDER_HI)s;
    border-radius: 10px;
    padding: 6px;
}
QMenu::item {
    padding: 7px 22px;
    border-radius: 6px;
}
QMenu::item:selected {
    background: rgba(200, 242, 90, 30);
    color: %(ACCENT)s;
}
QCheckBox {
    spacing: 10px;
    background: transparent;
}
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 1px solid %(BORDER_HI)s;
    background: %(FIELD)s;
}
QCheckBox::indicator:checked {
    background: %(ACCENT)s;
    border-color: %(ACCENT)s;
    image: url("%(CHECK)s");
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
    width: 8px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: %(BORDER_HI)s;
    border-radius: 3px;
    min-height: 36px;
}
QScrollBar::handle:vertical:hover {
    background: %(FAINT)s;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical, QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
    height: 0px;
}
QMessageBox QLabel {
    color: %(TEXT)s;
}
QMessageBox QPushButton {
    background: rgba(255, 255, 255, 12);
    border: 1px solid %(BORDER_HI)s;
    border-radius: 8px;
    padding: 7px 18px;
    min-width: 70px;
}
QMessageBox QPushButton:hover {
    background: rgba(255, 255, 255, 22);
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
        "BORDER_HI": BORDER_HI,
        "TEXT": TEXT,
        "MUTED": MUTED,
        "FAINT": FAINT,
        "ACCENT": ACCENT,
        "ACCENT_HOVER": ACCENT_HOVER,
        "ACCENT_INK": ACCENT_INK,
        "GOOD": GOOD,
        "WARN": WARN,
        "BAD": BAD,
        "CHEVRON": (assets / "chevron_down.png").as_posix(),
        "CHECK": (assets / "check.png").as_posix(),
    }
    return TEMPLATE % values
