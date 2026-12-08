import math
import sys
import time

from ..qt import (
    Property,
    QBrush,
    QColor,
    QCursor,
    QEasingCurve,
    QFrame,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QPushButton,
    QRadialGradient,
    QRectF,
    QTimer,
    QVariantAnimation,
    QWidget,
    Qt,
)
from . import theme
from .anim import color, mix, tween

REDUCED = False
CARD_RADIUS = 16.0


def set_reduced(value):
    global REDUCED
    REDUCED = bool(value)


def line(painter, x1, y1, x2, y2):
    painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def box(painter, x, y, width, height, radius=0.0):
    painter.drawRoundedRect(QRectF(x, y, width, height), radius, radius)


def arc(painter, x, y, width, height, start, span):
    painter.drawArc(QRectF(x, y, width, height), int(start * 16), int(span * 16))


def ring(painter, x, y, radius):
    painter.drawEllipse(QPointF(x, y), radius, radius)


def poly(painter, points, close=False):
    path = QPainterPath()
    path.moveTo(QPointF(points[0][0], points[0][1]))
    for x, y in points[1:]:
        path.lineTo(QPointF(x, y))
    if close:
        path.closeSubpath()
    painter.drawPath(path)


def icon_home(p):
    poly(p, [(3, 10), (10, 3.5), (17, 10)])
    poly(p, [(5, 8.6), (5, 16.5), (15, 16.5), (15, 8.6)])


def icon_live(p):
    box(p, 7.5, 2.5, 5, 9, 2.5)
    arc(p, 4.5, 6.5, 11, 8, 180, 180)
    line(p, 10, 14.5, 10, 17.5)
    line(p, 7, 17.5, 13, 17.5)


def icon_listen(p):
    arc(p, 3.5, 3.5, 13, 13, 0, 180)
    box(p, 3, 10.5, 3.5, 6, 1.5)
    box(p, 13.5, 10.5, 3.5, 6, 1.5)


def icon_changer(p):
    for x, half in ((3, 2), (6.5, 5), (10, 7), (13.5, 4), (17, 2)):
        line(p, x, 10 - half, x, 10 + half)


def icon_voices(p):
    box(p, 3, 4, 14, 10, 3)
    poly(p, [(7, 14), (7, 17.5), (10.5, 14)])


def icon_engines(p):
    box(p, 5, 5, 10, 10, 2)
    for offset in (8, 12):
        line(p, offset, 2.5, offset, 5)
        line(p, offset, 15, offset, 17.5)
        line(p, 2.5, offset, 5, offset)
        line(p, 15, offset, 17.5, offset)


def icon_downloads(p):
    line(p, 10, 3, 10, 13)
    poly(p, [(6, 9.5), (10, 13.5), (14, 9.5)])
    line(p, 4, 17, 16, 17)


def icon_audio(p):
    poly(p, [(3.5, 8), (7, 8), (11, 4.5), (11, 15.5), (7, 12), (3.5, 12)], True)
    arc(p, 10, 6.5, 6, 7, -60, 120)
    arc(p, 9, 4, 10, 12, -50, 100)


def icon_system(p):
    line(p, 3, 5, 5, 5)
    line(p, 9, 5, 17, 5)
    ring(p, 7, 5, 2)
    line(p, 3, 10, 11, 10)
    line(p, 15, 10, 17, 10)
    ring(p, 13, 10, 2)
    line(p, 3, 15, 7, 15)
    line(p, 11, 15, 17, 15)
    ring(p, 9, 15, 2)


def icon_about(p):
    ring(p, 10, 10, 7)
    line(p, 10, 9, 10, 14)
    line(p, 10, 6.6, 10, 6.7)


ICONS = {
    "home": icon_home,
    "live": icon_live,
    "listen": icon_listen,
    "changer": icon_changer,
    "voices": icon_voices,
    "engines": icon_engines,
    "downloads": icon_downloads,
    "audio": icon_audio,
    "system": icon_system,
    "about": icon_about,
}


class Aurora(QWidget):
    LAYERS = (
        (theme.ACCENT, 30, 0.62, 0.84, 0.04, 26.0, 0.0),
        ("#35d6c8", 22, 0.56, 0.10, 0.96, 34.0, 2.1),
        ("#7767ff", 20, 0.60, 0.58, 0.62, 44.0, 4.2),
    )

    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        self.pixmaps = []
        self.clock = 0.0
        self.last = time.monotonic()
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.step)

    def build(self):
        span = max(self.width(), self.height(), 400)
        self.pixmaps = []
        for base, alpha, scale, ax, ay, period, phase in self.LAYERS:
            size = max(64, int(span * scale))
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            gradient = QRadialGradient(size / 2.0, size / 2.0, size / 2.0)
            gradient.setColorAt(0.0, color(base, alpha))
            gradient.setColorAt(0.5, color(base, alpha // 3))
            gradient.setColorAt(1.0, color(base, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(gradient))
            painter.drawEllipse(0, 0, size, size)
            painter.end()
            self.pixmaps.append(pixmap)

    def resizeEvent(self, event):
        self.build()
        super().resizeEvent(event)

    def showEvent(self, event):
        self.last = time.monotonic()
        self.timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def step(self):
        now = time.monotonic()
        delta = min(0.25, now - self.last)
        self.last = now
        if REDUCED or not self.isVisible() or not self.window().isActiveWindow():
            return
        self.clock += delta
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(theme.BG))
        if not self.pixmaps:
            painter.end()
            return
        width = self.width()
        height = self.height()
        for pixmap, layer in zip(self.pixmaps, self.LAYERS):
            ax, ay, period, phase = layer[3], layer[4], layer[5], layer[6]
            angle = self.clock / period * 2.0 * math.pi + phase
            x = width * ax + math.cos(angle) * width * 0.07
            y = height * ay + math.sin(angle * 1.3) * height * 0.07
            painter.drawPixmap(int(x - pixmap.width() / 2.0), int(y - pixmap.height() / 2.0), pixmap)
        painter.end()


class GlowCard(QFrame):
    def __init__(self, hero=False):
        super().__init__()
        self.setObjectName("card")
        self.hero = hero
        self.level = 0.0
        self.target = 0.0
        self.spot = QPointF(0.0, 0.0)
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.step)

    def enterEvent(self, event):
        self.target = 1.0
        self.spot = QPointF(self.mapFromGlobal(QCursor.pos()))
        if not REDUCED:
            self.timer.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.target = 0.0
        if not REDUCED:
            self.timer.start()
        super().leaveEvent(event)

    def step(self):
        aim = QPointF(self.mapFromGlobal(QCursor.pos()))
        self.spot = self.spot + (aim - self.spot) * 0.28
        self.level += (self.target - self.level) * 0.18
        if abs(self.target - self.level) < 0.01:
            self.level = self.target
            if self.target == 0.0:
                self.timer.stop()
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, CARD_RADIUS, CARD_RADIUS)
        painter.setClipPath(path)
        top = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.top())
        top.setColorAt(0.0, QColor(255, 255, 255, 0))
        top.setColorAt(0.5, QColor(255, 255, 255, 40))
        top.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setPen(QPen(QBrush(top), 1.0))
        painter.drawLine(QPointF(rect.left() + CARD_RADIUS, rect.top() + 0.5), QPointF(rect.right() - CARD_RADIUS, rect.top() + 0.5))
        if self.hero:
            glow = QRadialGradient(QPointF(rect.left() + rect.width() * 0.14, rect.top()), rect.width() * 0.62)
            glow.setColorAt(0.0, color(theme.ACCENT, 38))
            glow.setColorAt(1.0, color(theme.ACCENT, 0))
            painter.fillRect(rect, QBrush(glow))
        if self.level > 0.01 and not REDUCED:
            spot = QRadialGradient(self.spot, 230.0)
            spot.setColorAt(0.0, color(theme.ACCENT, int(28 * self.level)))
            spot.setColorAt(1.0, color(theme.ACCENT, 0))
            painter.fillRect(rect, QBrush(spot))
        painter.setClipping(False)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self.hero:
            edge = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
            edge.setColorAt(0.0, color(theme.ACCENT, 150))
            edge.setColorAt(0.55, color("#35d6c8", 60))
            edge.setColorAt(1.0, color("#7767ff", 90))
            painter.setPen(QPen(QBrush(edge), 1.3))
            painter.drawPath(path)
        elif self.level > 0.01:
            painter.setPen(QPen(color(theme.ACCENT, int(80 * self.level)), 1.0))
            painter.drawPath(path)
        painter.end()


class SheenButton(QPushButton):
    def __init__(self, text, name):
        super().__init__(text)
        self.setObjectName(name)
        self.kind = name
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.glow_value = 0.0
        self.sweep_value = 1.5
        self.glow_animation = tween(self, b"glowv", 200)
        self.sweep_animation = QPropertyAnimation(self, b"sweepv", self)
        self.sweep_animation.setDuration(700)
        self.sweep_animation.setStartValue(-0.3)
        self.sweep_animation.setEndValue(1.3)
        self.sweep_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def read_glow(self):
        return self.glow_value

    def write_glow(self, value):
        self.glow_value = value
        self.update()

    glowv = Property(float, read_glow, write_glow)

    def read_sweep(self):
        return self.sweep_value

    def write_sweep(self, value):
        self.sweep_value = value
        self.update()

    sweepv = Property(float, read_sweep, write_sweep)

    def enterEvent(self, event):
        self.glow_animation.stop()
        self.glow_animation.setStartValue(self.glow_value)
        self.glow_animation.setEndValue(1.0)
        self.glow_animation.start()
        if self.kind == "primary" and not REDUCED and self.isEnabled():
            self.sweep_animation.stop()
            self.sweep_animation.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.glow_animation.stop()
        self.glow_animation.setStartValue(self.glow_value)
        self.glow_animation.setEndValue(0.0)
        self.glow_animation.start()
        super().leaveEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.isEnabled():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 10.0, 10.0)
        painter.setClipPath(path)
        if self.kind == "primary":
            if 0.0 <= self.sweep_value <= 1.3 and not REDUCED:
                x = -60.0 + (rect.width() + 120.0) * self.sweep_value
                band = QLinearGradient(x, 0.0, x + 70.0, 24.0)
                band.setColorAt(0.0, QColor(255, 255, 255, 0))
                band.setColorAt(0.5, QColor(255, 255, 255, 90))
                band.setColorAt(1.0, QColor(255, 255, 255, 0))
                painter.fillRect(rect, QBrush(band))
        elif self.glow_value > 0.01:
            painter.setClipping(False)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(color(theme.ACCENT, int(110 * self.glow_value)), 1.0))
            painter.drawPath(path)
            painter.setClipPath(path)
        if self.isDown():
            painter.fillPath(path, QColor(0, 0, 0, 46))
        painter.end()


class NavButton(QPushButton):
    def __init__(self, text, key):
        super().__init__(text)
        self.key = key
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedHeight(38)
        self.hover_value = 0.0
        self.check_value = 0.0
        self.hover_animation = tween(self, b"hoverv", 160)
        self.check_animation = tween(self, b"checkv", 260)
        self.toggled.connect(self.animate_check)

    def read_hover(self):
        return self.hover_value

    def write_hover(self, value):
        self.hover_value = value
        self.update()

    hoverv = Property(float, read_hover, write_hover)

    def read_check(self):
        return self.check_value

    def write_check(self, value):
        self.check_value = value
        self.update()

    checkv = Property(float, read_check, write_check)

    def animate_check(self, checked):
        self.check_animation.stop()
        self.check_animation.setStartValue(self.check_value)
        self.check_animation.setEndValue(1.0 if checked else 0.0)
        self.check_animation.start()

    def enterEvent(self, event):
        self.hover_animation.stop()
        self.hover_animation.setStartValue(self.hover_value)
        self.hover_animation.setEndValue(1.0)
        self.hover_animation.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hover_animation.stop()
        self.hover_animation.setStartValue(self.hover_value)
        self.hover_animation.setEndValue(0.0)
        self.hover_animation.start()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        width = self.width()
        height = self.height()
        rect = QRectF(0, 2, width, height - 4)
        painter.setPen(Qt.PenStyle.NoPen)
        hover = self.hover_value * (1.0 - self.check_value)
        if hover > 0.01:
            painter.setBrush(QColor(255, 255, 255, int(16 * hover)))
            painter.drawRoundedRect(rect, 11, 11)
        if self.check_value > 0.01:
            fill = QLinearGradient(rect.left(), 0, rect.right(), 0)
            fill.setColorAt(0.0, color(theme.ACCENT, int(40 * self.check_value)))
            fill.setColorAt(1.0, color(theme.ACCENT, int(6 * self.check_value)))
            painter.setBrush(QBrush(fill))
            painter.drawRoundedRect(rect, 11, 11)
        tone = mix(theme.MUTED, theme.ACCENT, self.check_value)
        tone = mix(tone, theme.TEXT, hover * 0.75)
        painter.save()
        painter.translate(16.0 + 2.5 * hover, (height - 20) / 2.0)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(tone, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        draw = ICONS.get(self.key)
        if draw is not None:
            draw(painter)
        painter.restore()
        font = self.font()
        font.setPixelSize(14)
        font.setWeight(font.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(QPen(tone))
        painter.drawText(
            QRectF(48.0 + 2.5 * hover, 0, width - 48.0, height),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            self.text(),
        )
        painter.end()


def slide_in(page, distance=16, duration=340):
    if REDUCED:
        return

    def go():
        animation = QPropertyAnimation(page, b"pos", page)
        animation.setDuration(duration)
        animation.setStartValue(QPoint(0, distance))
        animation.setEndValue(QPoint(0, 0))
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        page.slide_animation = animation
        animation.start()

    QTimer.singleShot(0, go)


def count_to(label, target, render):
    target = float(target)
    previous = float(getattr(label, "shown_value", 0.0))
    animation = getattr(label, "count_animation", None)
    if animation is not None:
        animation.stop()
    if REDUCED or not label.isVisible() or previous == target:
        label.shown_value = target
        label.setText(render(target))
        return
    animation = QVariantAnimation(label)
    animation.setStartValue(previous)
    animation.setEndValue(target)
    animation.setDuration(480)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def update(value):
        label.shown_value = float(value)
        label.setText(render(float(value)))

    animation.valueChanged.connect(update)
    label.count_animation = animation
    animation.start()


def style_window(widget):
    if sys.platform != "win32":
        return
    try:
        import ctypes

        handle = ctypes.c_void_p(int(widget.winId()))
        dwm = ctypes.windll.dwmapi

        def apply(attribute, value):
            data = ctypes.c_int(value)
            dwm.DwmSetWindowAttribute(handle, ctypes.c_uint(attribute), ctypes.byref(data), ctypes.sizeof(data))

        apply(20, 1)
        apply(35, 0x000F0C0B)
        apply(34, 0x002D2622)
        apply(36, 0x00F1EEEC)
    except Exception:
        pass
