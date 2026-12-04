import threading

from ..qt import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QObject,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
    Qt,
    Signal,
)

STATE_TEXT = {
    "queued": "Queued",
    "translating": "Translating",
    "speaking": "Speaking",
    "done": "Done",
    "error": "Needs attention",
}

STATE_TONE = {
    "queued": "",
    "translating": "warn",
    "speaking": "good",
    "done": "good",
    "error": "bad",
}


def repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def make_label(text="", name=None, wrap=False):
    label = QLabel(text)
    if name:
        label.setObjectName(name)
    if wrap:
        label.setWordWrap(True)
    return label


def make_button(text, name="secondary"):
    button = QPushButton(text)
    button.setObjectName(name)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def make_card():
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(22, 20, 22, 20)
    layout.setSpacing(14)
    return frame, layout


def field(title, widget, hint=None):
    holder = QWidget()
    layout = QVBoxLayout(holder)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    layout.addWidget(make_label(title, "muted"))
    layout.addWidget(widget)
    if hint:
        layout.addWidget(make_label(hint, "hint", True))
    return holder


def secret_field(title, hint=None):
    edit = QLineEdit()
    edit.setEchoMode(QLineEdit.EchoMode.Password)
    holder = QWidget()
    outer = QVBoxLayout(holder)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(6)
    outer.addWidget(make_label(title, "muted"))
    row = QHBoxLayout()
    row.setSpacing(8)
    row.addWidget(edit, 1)
    toggle = make_button("Show", "ghost")
    toggle.setFixedWidth(72)

    def flip():
        hidden = edit.echoMode() == QLineEdit.EchoMode.Password
        edit.setEchoMode(QLineEdit.EchoMode.Normal if hidden else QLineEdit.EchoMode.Password)
        toggle.setText("Hide" if hidden else "Show")

    toggle.clicked.connect(flip)
    row.addWidget(toggle)
    outer.addLayout(row)
    if hint:
        outer.addWidget(make_label(hint, "hint", True))
    return holder, edit


class Task(QObject):
    done = Signal(object, object)

    def __init__(self, function, *args):
        super().__init__()
        self.function = function
        self.args = args

    def start(self):
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        try:
            result = self.function(*self.args)
        except Exception as exc:
            self.done.emit(None, exc)
            return
        self.done.emit(result, None)


class EntryCard(QFrame):
    redetect = Signal(int)
    languageChosen = Signal(int, str)
    replay = Signal(int)

    def __init__(self, data, languages):
        super().__init__()
        self.setObjectName("entry")
        self.entry_id = data["id"]
        self.state = "queued"
        self.enabled = True
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(10)
        self.badge = make_label("", "badge")
        self.clock = make_label("", "muted")
        self.state_label = make_label("", "state")
        top.addWidget(self.badge)
        top.addWidget(self.clock)
        top.addStretch(1)
        top.addWidget(self.state_label)
        root.addLayout(top)

        self.source = make_label("", "source", True)
        self.output = make_label("", "output", True)
        flags = Qt.TextInteractionFlag.TextSelectableByMouse
        self.source.setTextInteractionFlags(flags)
        self.output.setTextInteractionFlags(flags)
        root.addWidget(self.source)
        root.addWidget(self.output)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.detect_button = make_button("Detect again", "ghost")
        self.detect_button.setToolTip("Run language detection again with a second opinion")
        self.fix_button = QToolButton()
        self.fix_button.setObjectName("ghostTool")
        self.fix_button.setText("Wrong language")
        self.fix_button.setToolTip("Choose the spoken language yourself and redo this sentence")
        self.fix_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fix_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.fix_button)
        for name, code in languages:
            action = menu.addAction(name)
            action.triggered.connect(lambda checked=False, value=code: self.languageChosen.emit(self.entry_id, value))
        self.fix_button.setMenu(menu)
        self.replay_button = make_button("Replay", "ghost")
        self.replay_button.setToolTip("Say the translation again")
        actions.addWidget(self.detect_button)
        actions.addWidget(self.fix_button)
        actions.addWidget(self.replay_button)
        actions.addStretch(1)
        root.addLayout(actions)

        self.detect_button.clicked.connect(lambda: self.redetect.emit(self.entry_id))
        self.replay_button.clicked.connect(lambda: self.replay.emit(self.entry_id))
        self.update_data(data)

    def update_data(self, data):
        self.state = data["state"]
        label = data["lang_name"]
        if data["locked"]:
            label += " - set by you"
        self.badge.setText(label)
        self.clock.setText(data["time"])
        self.source.setText(data["text"])
        pending = False
        error = False
        if data["output"]:
            self.output.setText(data["output"])
        elif data["state"] == "error":
            self.output.setText(data["error"] or "Something went wrong.")
            error = True
        else:
            self.output.setText("Working on it ...")
            pending = True
        self.output.setProperty("error", "true" if error else "false")
        self.output.setProperty("pending", "true" if pending else "false")
        repolish(self.output)
        if data["state"] == "error" and data["output"]:
            self.state_label.setText(data["error"][:60] or STATE_TEXT["error"])
        else:
            self.state_label.setText(STATE_TEXT.get(data["state"], ""))
        self.state_label.setProperty("tone", STATE_TONE.get(data["state"], ""))
        repolish(self.state_label)
        self.refresh_buttons()

    def set_enabled_actions(self, enabled):
        self.enabled = enabled
        self.refresh_buttons()

    def refresh_buttons(self):
        busy = self.state in ("queued", "translating", "speaking")
        usable = self.enabled and not busy
        self.detect_button.setEnabled(usable)
        self.fix_button.setEnabled(usable)
        self.replay_button.setEnabled(usable and self.output.property("error") != "true")
