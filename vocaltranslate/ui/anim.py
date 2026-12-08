import math

from ..qt import (
    Property,
    QBrush,
    QColor,
    QEasingCurve,
    QFont,
    QGraphicsOpacityEffect,
    QPainter,
    QPen,
    QPropertyAnimation,
    QPushButton,
    QRectF,
    QStackedWidget,
    QTimer,
    QWidget,
    Qt,
    Signal,
)
from . import theme


def color(value, alpha=255):
    out = QColor(value)
    out.setAlpha(alpha)
    return out


def mix(first, second, amount):
    amount = max(0.0, min(1.0, amount))
    a = QColor(first)
    b = QColor(second)
    return QColor(
        int(a.red() + (b.red() - a.red()) * amount),
        int(a.green() + (b.green() - a.green()) * amount),
        int(a.blue() + (b.blue() - a.blue()) * amount),
        int(a.alpha() + (b.alpha() - a.alpha()) * amount),
    )


def tween(owner, name, duration=180):
    animation = QPropertyAnimation(owner, name, owner)
    animation.setDuration(duration)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)
    return animation


def fade_in(widget, duration=280, delay=0):
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.0)
    widget.setGraphicsEffect(effect)
    animation = QPropertyAnimation(effect, b"opacity", widget)
    animation.setDuration(duration)
    animation.setStartValue(0.0)
    animation.setEndValue(1.0)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)
    animation.finished.connect(lambda: widget.setGraphicsEffect(None))
    widget.fade_animation = animation
    if delay > 0:
        QTimer.singleShot(delay, lambda: start_safely(animation))
    else:
        animation.start()


def start_safely(animation):
    try:
        animation.start()
    except RuntimeError:
        pass


def stagger(page, step=55, limit=8):
    from ..qt import QFrame

    cards = [item for item in page.findChildren(QFrame, "card") if item.isVisibleTo(page)]
    for position, card in enumerate(cards[:limit]):
        fade_in(card, 340, position * step)


class FadeStack(QStackedWidget):
    def fade_to(self, index):
        if index == self.currentIndex():
            return
        self.setCurrentIndex(index)
        page = self.currentWidget()
        if page is not None:
            from .fx import slide_in

            slide_in(page)
            stagger(page)


class Switch(QWidget):
    toggled = Signal(bool)

    def __init__(self, checked=False):
        super().__init__()
        self.setFixedSize(44, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.state = bool(checked)
        self.amount = 1.0 if self.state else 0.0
        self.animation = tween(self, b"progress", 170)

    def read_progress(self):
        return self.amount

    def write_progress(self, value):
        self.amount = value
        self.update()

    progress = Property(float, read_progress, write_progress)

    def isChecked(self):
        return self.state

    def setChecked(self, value):
        value = bool(value)
        if value == self.state:
            return
        self.state = value
        self.animation.stop()
        self.animation.setStartValue(self.amount)
        self.animation.setEndValue(1.0 if value else 0.0)
        self.animation.start()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.isEnabled() and self.rect().contains(event.position().toPoint()):
            self.setChecked(not self.state)
            self.toggled.emit(self.state)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = self.width()
        height = self.height()
        track = mix(theme.BORDER_HI, theme.ACCENT, self.amount)
        if not self.isEnabled():
            track.setAlpha(110)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(track))
        painter.drawRoundedRect(QRectF(0, 0, width, height), height / 2.0, height / 2.0)
        diameter = height - 8
        left = 4 + self.amount * (width - 8 - diameter)
        knob = mix(theme.TEXT, theme.ACCENT_INK, self.amount)
        painter.setBrush(QBrush(knob))
        painter.drawEllipse(QRectF(left, 4, diameter, diameter))
        painter.end()


class Segmented(QWidget):
    changed = Signal(str)

    def __init__(self, options, current):
        super().__init__()
        self.options = list(options)
        self.index = -1
        for position, (label, value) in enumerate(self.options):
            if value == current:
                self.index = position
        self.slide = float(max(self.index, 0))
        self.hover = -1
        self.setMinimumHeight(40)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.animation = tween(self, b"slider", 220)

    def read_slider(self):
        return self.slide

    def write_slider(self, value):
        self.slide = value
        self.update()

    slider = Property(float, read_slider, write_slider)

    def value(self):
        return self.options[self.index][1] if self.index >= 0 else ""

    def setValue(self, value):
        for position, (label, item) in enumerate(self.options):
            if item == value:
                self.move_to(position, False)
                return
        self.index = -1
        self.update()

    def move_to(self, position, notify):
        if position == self.index:
            return
        self.index = position
        self.animation.stop()
        self.animation.setStartValue(self.slide)
        self.animation.setEndValue(float(position))
        self.animation.start()
        if notify:
            self.changed.emit(self.options[position][1])

    def slot_at(self, x):
        count = max(1, len(self.options))
        return max(0, min(count - 1, int(x / (self.width() / float(count)))))

    def mouseMoveEvent(self, event):
        self.hover = self.slot_at(event.position().x())
        self.update()

    def leaveEvent(self, event):
        self.hover = -1
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self.move_to(self.slot_at(event.position().x()), True)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        count = max(1, len(self.options))
        width = self.width()
        height = self.height()
        painter.setPen(QPen(color(theme.BORDER), 1))
        painter.setBrush(QBrush(color(theme.FIELD)))
        painter.drawRoundedRect(QRectF(0.5, 0.5, width - 1, height - 1), 10, 10)
        cell = (width - 8) / float(count)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color(theme.ACCENT, 255 if self.index >= 0 else 0)))
        painter.drawRoundedRect(QRectF(4 + self.slide * cell, 4, cell, height - 8), 7, 7)
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setBold(True)
        painter.setFont(font)
        for position, (label, value) in enumerate(self.options):
            closeness = max(0.0, 1.0 - abs(self.slide - position)) if self.index >= 0 else 0.0
            if position == self.hover and closeness < 0.5:
                base = color(theme.TEXT)
            else:
                base = color(theme.MUTED)
            painter.setPen(QPen(mix(base, QColor(theme.ACCENT_INK), closeness)))
            painter.drawText(QRectF(4 + position * cell, 4, cell, height - 8), Qt.AlignmentFlag.AlignCenter, label)
        painter.end()


class Waveform(QWidget):
    def __init__(self, bars=56):
        super().__init__()
        self.count = bars
        self.history = [0.0] * bars
        self.level = 0.0
        self.running = False
        self.phase = 0.0
        self.setMinimumHeight(74)
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.tick)

    def push(self, rms):
        value = min(1.0, math.sqrt(max(0.0, rms)) * 2.4)
        self.level = max(value, self.level * 0.7)

    def set_running(self, running):
        self.running = bool(running)
        if self.running and not self.timer.isActive():
            self.timer.start()

    def tick(self):
        self.phase += 0.09
        self.level *= 0.86
        idle = 0.05 + 0.025 * math.sin(self.phase) if self.running else 0.0
        self.history.append(max(self.level, idle))
        self.history = self.history[-self.count :]
        self.update()
        if not self.running and max(self.history) < 0.01:
            self.timer.stop()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = self.width()
        height = self.height()
        slot = width / float(self.count)
        bar = max(2.0, slot * 0.5)
        middle = height / 2.0
        painter.setPen(Qt.PenStyle.NoPen)
        for index, value in enumerate(self.history):
            amount = index / float(max(1, self.count - 1))
            size = max(3.0, value * (height - 6))
            tone = mix(theme.FAINT, theme.ACCENT, min(1.0, value * 1.6) * (0.4 + 0.6 * amount))
            tone.setAlpha(int(70 + 185 * amount))
            painter.setBrush(QBrush(tone))
            left = index * slot + (slot - bar) / 2.0
            painter.drawRoundedRect(QRectF(left, middle - size / 2.0, bar, size), bar / 2.0, bar / 2.0)
        painter.end()


class StageChip(QWidget):
    def __init__(self, text):
        super().__init__()
        self.text = text
        self.amount = 0.0
        self.lit = False
        self.setFixedHeight(30)
        self.animation = tween(self, b"glow", 220)
        font = QFont(self.font())
        font.setPixelSize(12)
        font.setBold(True)
        self.setFont(font)
        self.setFixedWidth(self.fontMetrics().horizontalAdvance(text) + 42)

    def read_glow(self):
        return self.amount

    def write_glow(self, value):
        self.amount = value
        self.update()

    glow = Property(float, read_glow, write_glow)

    def set_on(self, on):
        if bool(on) == self.lit:
            return
        self.lit = bool(on)
        self.animation.stop()
        self.animation.setStartValue(self.amount)
        self.animation.setEndValue(1.0 if self.lit else 0.0)
        self.animation.start()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = self.width()
        height = self.height()
        fill = mix(QColor(255, 255, 255, 10), QColor(200, 242, 90, 34), self.amount)
        edge = mix(QColor(theme.BORDER), QColor(200, 242, 90, 120), self.amount)
        painter.setPen(QPen(edge, 1))
        painter.setBrush(QBrush(fill))
        painter.drawRoundedRect(QRectF(0.5, 0.5, width - 1, height - 1), height / 2.0, height / 2.0)
        dot = mix(theme.FAINT, theme.ACCENT, self.amount)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(dot))
        painter.drawEllipse(QRectF(13, height / 2.0 - 3.5, 7, 7))
        painter.setPen(QPen(mix(theme.MUTED, theme.TEXT, self.amount)))
        painter.drawText(QRectF(26, 0, width - 28, height), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text)
        painter.end()


class ActionButton(QPushButton):
    def __init__(self, text="Start"):
        super().__init__(text)
        self.mode = "idle"
        self.hover = 0.0
        self.phase = 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(176, 52)
        self.animation = tween(self, b"lift", 160)
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.pulse)

    def read_lift(self):
        return self.hover

    def write_lift(self, value):
        self.hover = value
        self.update()

    lift = Property(float, read_lift, write_lift)

    def set_mode(self, mode, text):
        self.mode = mode
        self.setText(text)
        self.setEnabled(mode != "stopping")
        if mode in ("starting", "running"):
            if not self.timer.isActive():
                self.timer.start()
        else:
            self.timer.stop()
        self.update()

    def pulse(self):
        self.phase += 0.08
        self.update()

    def enterEvent(self, event):
        self.animation.stop()
        self.animation.setStartValue(self.hover)
        self.animation.setEndValue(1.0)
        self.animation.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.animation.stop()
        self.animation.setStartValue(self.hover)
        self.animation.setEndValue(0.0)
        self.animation.start()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = self.width()
        height = self.height()
        rect = QRectF(1, 1, width - 2, height - 2)
        wave = 0.5 + 0.5 * math.sin(self.phase)
        if self.mode == "idle":
            fill = mix(theme.ACCENT, theme.ACCENT_HOVER, self.hover)
            ink = QColor(theme.ACCENT_INK)
            edge = QColor(0, 0, 0, 0)
        elif self.mode == "starting":
            fill = QColor(255, 255, 255, 14)
            ink = QColor(theme.TEXT)
            edge = mix(theme.BORDER_HI, theme.ACCENT, wave)
        elif self.mode == "running":
            fill = mix(QColor(255, 107, 94, 30), QColor(255, 107, 94, 52), self.hover)
            ink = QColor(theme.BAD)
            edge = QColor(255, 107, 94, int(90 + 110 * wave))
        else:
            fill = QColor(255, 255, 255, 10)
            ink = QColor(theme.FAINT)
            edge = QColor(theme.BORDER)
        painter.setPen(QPen(edge, 1.5))
        painter.setBrush(QBrush(fill))
        painter.drawRoundedRect(rect, 13, 13)
        painter.setPen(QPen(ink))
        font = QFont(self.font())
        font.setPixelSize(15)
        font.setBold(True)
        painter.setFont(font)
        offset = 0
        if self.mode in ("running", "starting"):
            offset = 10
            radius = 3.5 + 1.5 * wave
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(ink))
            painter.drawEllipse(QRectF(26 - radius, height / 2.0 - radius, radius * 2, radius * 2))
            painter.setPen(QPen(ink))
        painter.drawText(QRectF(offset, 0, width, height), Qt.AlignmentFlag.AlignCenter, self.text())
        painter.end()
