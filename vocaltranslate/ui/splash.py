import math
import time

from ..qt import (
    QApplication,
    QBrush,
    QColor,
    QEasingCurve,
    QFont,
    QPainter,
    QPen,
    QPixmap,
    QPropertyAnimation,
    QRectF,
    QTimer,
    QWidget,
    Qt,
)
from . import theme


class Splash(QWidget):
    def __init__(self, logo_path):
        super().__init__()
        flags = Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(400, 340)
        self.pixmap = QPixmap(logo_path)
        self.started = time.monotonic()
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.update)
        self.timer.start()
        screen = QApplication.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            self.move(area.x() + (area.width() - self.width()) // 2, area.y() + (area.height() - self.height()) // 2)

    def elapsed(self):
        return time.monotonic() - self.started

    def elapsed_ms(self):
        return int(self.elapsed() * 1000)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        t = self.elapsed()
        width = self.width()
        height = self.height()
        painter.setPen(QPen(QColor(theme.BORDER_HI), 1))
        painter.setBrush(QBrush(QColor(theme.BG)))
        painter.drawRoundedRect(QRectF(0.5, 0.5, width - 1, height - 1), 22, 22)
        lift = min(1.0, t / 0.9)
        ease = 1.0 - (1.0 - lift) ** 3
        size = 128 * (0.78 + 0.22 * ease)
        painter.setOpacity(ease)
        if not self.pixmap.isNull():
            painter.drawPixmap(QRectF((width - size) / 2.0, 52 + (1.0 - ease) * 14, size, size), self.pixmap, QRectF(self.pixmap.rect()))
        title = min(1.0, max(0.0, (t - 0.3) / 0.6))
        painter.setOpacity(title)
        font = QFont(self.font())
        font.setPixelSize(24)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QPen(QColor(theme.TEXT)))
        painter.drawText(QRectF(0, 196, width, 36), Qt.AlignmentFlag.AlignCenter, "VocalTranslate")
        font.setPixelSize(13)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QPen(QColor(theme.MUTED)))
        painter.drawText(QRectF(0, 232, width, 24), Qt.AlignmentFlag.AlignCenter, "Talk in your language. They hear theirs.")
        painter.setOpacity(1.0)
        bar_width = 150.0
        left = (width - bar_width) / 2.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(255, 255, 255, 22)))
        painter.drawRoundedRect(QRectF(left, 290, bar_width, 4), 2, 2)
        sweep = (math.sin(t * 3.2) + 1.0) / 2.0
        segment = 54.0
        painter.setBrush(QBrush(QColor(theme.ACCENT)))
        painter.drawRoundedRect(QRectF(left + sweep * (bar_width - segment), 290, segment, 4), 2, 2)
        painter.end()

    def finish(self):
        self.timer.stop()
        self.animation = QPropertyAnimation(self, b"windowOpacity", self)
        self.animation.setDuration(260)
        self.animation.setStartValue(1.0)
        self.animation.setEndValue(0.0)
        self.animation.setEasingCurve(QEasingCurve.Type.InCubic)
        self.animation.finished.connect(self.close)
        self.animation.start()
