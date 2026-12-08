from .. import catalog, fishvoices, hotkeys
from ..languages import LANGUAGES, language_name
from ..qt import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
    Qt,
    Signal,
)
from .widgets import Task, make_button, make_label


class DownloadDialog(QDialog):
    progress = Signal(str)

    def __init__(self, parent, entries):
        super().__init__(parent)
        self.setWindowTitle("Download what you need")
        self.setModal(True)
        self.setMinimumWidth(560)
        self.entries = entries
        self.boxes = []
        self.task = None
        self.keys = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 22)
        layout.setSpacing(12)
        layout.addWidget(make_label("A few things are not on this PC yet", "h2"))
        layout.addWidget(
            make_label(
                "Nothing is downloaded unless you say so. Tick what you want, or open the Downloads page "
                "to pick other models first.",
                "muted",
                True,
            )
        )
        for item, required in entries:
            holder = QWidget()
            row = QVBoxLayout(holder)
            row.setContentsMargins(0, 6, 0, 6)
            row.setSpacing(2)
            box = QCheckBox("%s  (%s)  %s" % (item.title, item.size, "required" if required else "optional"))
            box.setChecked(True)
            row.addWidget(box)
            row.addWidget(make_label(item.note, "hint", True))
            layout.addWidget(holder)
            self.boxes.append((box, item, required))
        self.status = make_label("", "status", True)
        layout.addWidget(self.status)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.cancel_button = make_button("Cancel", "ghost")
        self.cancel_button.clicked.connect(self.reject)
        self.skip_button = make_button("Start without them", "secondary")
        self.skip_button.clicked.connect(self.skip)
        self.skip_button.setVisible(not any(required for item, required in entries))
        self.go_button = make_button("Download and start", "primary")
        self.go_button.clicked.connect(self.go)
        buttons.addWidget(self.cancel_button)
        buttons.addStretch(1)
        buttons.addWidget(self.skip_button)
        buttons.addWidget(self.go_button)
        layout.addLayout(buttons)
        self.progress.connect(self.status.setText)

    def skip(self):
        self.accept()

    def set_busy(self, busy):
        for box, item, required in self.boxes:
            box.setEnabled(not busy)
        self.go_button.setEnabled(not busy)
        self.skip_button.setEnabled(not busy)
        self.cancel_button.setEnabled(not busy)

    def go(self):
        chosen = [item for box, item, required in self.boxes if box.isChecked()]
        for box, item, required in self.boxes:
            if required and not box.isChecked():
                self.status.setText("%s is required to start. Tick it, or cancel." % item.title)
                return
        if not chosen:
            self.accept()
            return
        self.keys = [item.key for item in chosen]
        self.set_busy(True)
        self.task = Task(self.work, self.keys)
        self.task.done.connect(self.finished)
        self.task.start()

    def work(self, keys):
        for key in keys:
            catalog.install(key, self.progress.emit)
        return keys

    def finished(self, result, error):
        self.set_busy(False)
        if error is not None:
            self.status.setText("That download failed: %s" % error)
            return
        self.accept()


FISH_LANGS = [
    ("Any language", ""),
    ("English", "en"),
    ("Chinese", "zh"),
    ("Japanese", "ja"),
    ("German", "de"),
    ("French", "fr"),
    ("Spanish", "es"),
    ("Korean", "ko"),
    ("Arabic", "ar"),
    ("Russian", "ru"),
    ("Dutch", "nl"),
    ("Italian", "it"),
    ("Polish", "pl"),
    ("Portuguese", "pt"),
]


def fish_language(code):
    code = (code or "").split("-")[0]
    if code == "zt":
        return "zh"
    return code if code in [value for label, value in FISH_LANGS] else ""


class VoicePicker(QDialog):
    def __init__(self, parent, cfg, language=""):
        super().__init__(parent)
        self.cfg = cfg
        self.chosen = None
        self.task = None
        self.setWindowTitle("Find a Fish Audio voice")
        self.setModal(True)
        self.setMinimumSize(620, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 22)
        layout.setSpacing(12)
        layout.addWidget(make_label("Find a voice", "h2"))
        layout.addWidget(make_label("Search the Fish Audio voice library by name, then pick the one you like.", "muted", True))
        row = QHBoxLayout()
        row.setSpacing(10)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Search voices, for example: calm narrator")
        self.query.returnPressed.connect(self.search)
        self.language = QComboBox()
        for label, value in FISH_LANGS:
            self.language.addItem(label, value)
        index = self.language.findData(fish_language(language))
        self.language.setCurrentIndex(index if index >= 0 else 0)
        self.search_button = make_button("Search", "primary")
        self.search_button.clicked.connect(self.search)
        row.addWidget(self.query, 1)
        row.addWidget(self.language)
        row.addWidget(self.search_button)
        layout.addLayout(row)
        self.mine = QCheckBox("Only voices I created")
        layout.addWidget(self.mine)
        self.results = QListWidget()
        self.results.itemDoubleClicked.connect(self.pick_item)
        layout.addWidget(self.results, 1)
        self.status = make_label("", "hint", True)
        layout.addWidget(self.status)
        manual = QHBoxLayout()
        manual.setSpacing(10)
        self.manual = QLineEdit()
        self.manual.setPlaceholderText("Or paste a voice ID")
        self.manual_button = make_button("Use this ID", "ghost")
        self.manual_button.clicked.connect(self.use_manual)
        manual.addWidget(self.manual, 1)
        manual.addWidget(self.manual_button)
        layout.addLayout(manual)
        buttons = QHBoxLayout()
        cancel = make_button("Cancel", "ghost")
        cancel.clicked.connect(self.reject)
        self.use_button = make_button("Use selected voice", "primary")
        self.use_button.clicked.connect(self.pick_selected)
        buttons.addWidget(cancel)
        buttons.addStretch(1)
        buttons.addWidget(self.use_button)
        layout.addLayout(buttons)
        self.search()

    def search(self):
        key = str(self.cfg.data["fish"].get("api_key", "")).strip()
        self.search_button.setEnabled(False)
        self.status.setText("Searching ...")
        self.task = Task(
            fishvoices.search,
            key,
            self.query.text().strip(),
            self.language.currentData() or "",
            1,
            20,
            self.mine.isChecked(),
        )
        self.task.done.connect(self.search_done)
        self.task.start()

    def search_done(self, result, error):
        self.search_button.setEnabled(True)
        self.results.clear()
        if error is not None:
            self.status.setText("Search failed: %s" % error)
            return
        voices, total = result
        if not voices:
            self.status.setText("No voices matched. Try a shorter search.")
            return
        for voice in voices:
            detail = ", ".join(voice.languages[:4]) or "language not listed"
            if voice.author:
                detail += "  |  by " + voice.author
            if voice.uses:
                detail += "  |  %d uses" % voice.uses
            item = QListWidgetItem("%s\n%s" % (voice.title, detail))
            item.setData(Qt.ItemDataRole.UserRole, voice)
            self.results.addItem(item)
        self.results.setCurrentRow(0)
        self.status.setText("Showing %d of %d voices." % (len(voices), total))

    def pick_item(self, item):
        voice = item.data(Qt.ItemDataRole.UserRole)
        if voice is not None:
            self.chosen = (voice.id, voice.title)
            self.accept()

    def pick_selected(self):
        item = self.results.currentItem()
        if item is None:
            self.status.setText("Pick a voice from the list first.")
            return
        self.pick_item(item)

    def use_manual(self):
        value = self.manual.text().strip()
        if not value:
            self.status.setText("Paste a voice ID first.")
            return
        self.chosen = (value, "Custom voice")
        self.accept()


class FishVoices(QWidget):
    def __init__(self, cfg, parent_window):
        super().__init__()
        self.cfg = cfg
        self.parent_window = parent_window
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(make_label("Default voice", "muted"))
        row = QHBoxLayout()
        row.setSpacing(10)
        self.default_id = QLineEdit()
        self.default_id.setPlaceholderText("Voice ID, or empty for Fish Audio's default voice")
        self.default_id.setText(str(cfg.data["fish"].get("voice_id", "")))
        self.default_id.textChanged.connect(lambda value: cfg.set_in("fish", "voice_id", value.strip(), save=False))
        self.default_id.editingFinished.connect(cfg.save)
        self.default_button = make_button("Find voice", "secondary")
        self.default_button.clicked.connect(self.pick_default)
        row.addWidget(self.default_id, 1)
        row.addWidget(self.default_button)
        layout.addLayout(row)
        self.default_title = make_label(str(cfg.data["fish"].get("voice_title", "")), "hint")
        layout.addWidget(self.default_title)
        layout.addWidget(make_label("A different voice for each language", "muted"))
        layout.addWidget(
            make_label(
                "When the translation is spoken in a language listed here, that voice is used. Any other language uses the default voice.",
                "hint",
                True,
            )
        )
        self.rows = QVBoxLayout()
        self.rows.setSpacing(8)
        layout.addLayout(self.rows)
        add_row = QHBoxLayout()
        add_row.setSpacing(10)
        self.language_combo = QComboBox()
        for name, code in LANGUAGES.items():
            self.language_combo.addItem(name, code)
        self.add_button = make_button("Find a voice for this language", "secondary")
        self.add_button.clicked.connect(self.add_voice)
        add_row.addWidget(self.language_combo, 1)
        add_row.addWidget(self.add_button)
        layout.addLayout(add_row)
        self.reload()

    def voices(self):
        return self.cfg.data["fish"].setdefault("voices", {})

    def pick_default(self):
        dialog = VoicePicker(self.parent_window, self.cfg, self.cfg.data.get("target_language", "en"))
        if dialog.exec() and dialog.chosen:
            voice_id, title = dialog.chosen
            self.default_id.setText(voice_id)
            self.default_title.setText(title)
            self.cfg.set_in("fish", "voice_title", title, save=False)
            self.cfg.save()

    def add_voice(self):
        code = self.language_combo.currentData()
        dialog = VoicePicker(self.parent_window, self.cfg, code)
        if dialog.exec() and dialog.chosen:
            voice_id, title = dialog.chosen
            self.voices()[code] = {"id": voice_id, "title": title}
            self.cfg.save()
            self.reload()

    def remove_voice(self, code):
        self.voices().pop(code, None)
        self.cfg.save()
        self.reload()

    def reload(self):
        while self.rows.count():
            item = self.rows.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        voices = self.voices()
        if not voices:
            self.rows.addWidget(make_label("No language specific voices yet.", "hint"))
            return
        for code, entry in sorted(voices.items(), key=lambda pair: language_name(pair[0])):
            holder = QWidget()
            row = QHBoxLayout(holder)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(10)
            row.addWidget(make_label(language_name(code), "badge"))
            row.addWidget(make_label(str(entry.get("title", "")) or str(entry.get("id", "")), "source"), 1)
            remove = make_button("Remove", "ghost")
            remove.clicked.connect(lambda checked=False, value=code: self.remove_voice(value))
            row.addWidget(remove)
            self.rows.addWidget(holder)


class KeyCapture(QPushButton):
    changed = Signal(str)
    captured = Signal(str)

    def __init__(self, key):
        super().__init__()
        self.setObjectName("ghost")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.key = key
        self.listener = None
        self.refresh()
        self.clicked.connect(self.begin)
        self.captured.connect(self.finish)

    def refresh(self):
        self.setText((self.key or "not set").upper())

    def begin(self):
        if not hotkeys.available():
            self.setText("Needs pynput")
            return
        self.setText("Press a key ...")
        self.listener = hotkeys.capture_next(self.captured.emit)

    def finish(self, name):
        self.key = name
        self.refresh()
        self.changed.emit(name)
