import html
import time

from ..qt import QApplication, QFrame, QLabel, QTimer, QVBoxLayout, QWidget, Qt, Signal

LIFETIME = 9.0
MAX_LINES = 3


class Overlay(QWidget):
    moved = Signal(int, int)

    def __init__(self):
        super().__init__()
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedWidth(760)
        self.enabled = False
        self.lines = []
        self.drag = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.panel = QFrame()
        self.panel.setStyleSheet(
            "QFrame { background: rgba(11, 12, 15, 218); border: 1px solid rgba(255, 255, 255, 36); border-radius: 16px; }"
            "QLabel { background: transparent; border: none; color: #eceef1; font-size: 20px; font-weight: 600; }"
        )
        self.body = QVBoxLayout(self.panel)
        self.body.setContentsMargins(22, 14, 22, 14)
        self.body.setSpacing(6)
        outer.addWidget(self.panel)
        self.timer = QTimer(self)
        self.timer.setInterval(700)
        self.timer.timeout.connect(self.prune)
        self.timer.start()

    def place(self, x, y):
        if x or y:
            self.move(x, y)
            return
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        self.move(area.x() + (area.width() - self.width()) // 2, area.y() + area.height() - 220)

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        if not self.enabled:
            self.clear()
            self.hide()

    def clear(self):
        for label, stamp in self.lines:
            self.body.removeWidget(label)
            label.setParent(None)
            label.deleteLater()
        self.lines = []

    def add(self, channel, text):
        if not self.enabled or not text.strip():
            return
        who = "You" if channel == "mic" else "Them"
        color = "#c8f25a" if channel == "mic" else "#f5b84b"
        label = QLabel('<span style="color:%s">%s</span>&nbsp;&nbsp;%s' % (color, who, html.escape(text)))
        label.setTextFormat(Qt.TextFormat.RichText)
        label.setWordWrap(True)
        self.body.addWidget(label)
        self.lines.append((label, time.monotonic()))
        while len(self.lines) > MAX_LINES:
            old, stamp = self.lines.pop(0)
            self.body.removeWidget(old)
            old.setParent(None)
            old.deleteLater()
        if not self.isVisible():
            self.place(*self.saved)
            self.show()
        self.adjustSize()

    saved = (0, 0)

    def prune(self):
        now = time.monotonic()
        keep = []
        for label, stamp in self.lines:
            if now - stamp > LIFETIME:
                self.body.removeWidget(label)
                label.setParent(None)
                label.deleteLater()
            else:
                keep.append((label, stamp))
        self.lines = keep
        if not self.lines and self.isVisible():
            self.hide()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            point = event.globalPosition().toPoint()
            self.drag = (point.x() - self.x(), point.y() - self.y())

    def mouseMoveEvent(self, event):
        if self.drag is not None:
            point = event.globalPosition().toPoint()
            self.move(point.x() - self.drag[0], point.y() - self.drag[1])

    def mouseReleaseEvent(self, event):
        if self.drag is not None:
            self.drag = None
            self.saved = (self.x(), self.y())
            self.moved.emit(self.x(), self.y())
