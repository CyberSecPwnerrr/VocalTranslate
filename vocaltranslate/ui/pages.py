import time

from .. import startup, system, tts
from ..audio import OUTPUT_RATE, Player, cable_needed, find_cable, find_device, list_devices
from ..languages import LANGUAGES, SOURCE_LANGUAGES, source_names
from ..paths import data_dir
from ..qt import (
    QCheckBox,
    QComboBox,
    QDesktopServices,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QProgressBar,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTimer,
    QUrl,
    QVBoxLayout,
    QWidget,
    Qt,
    Signal,
)
from ..version import AUTHORS, REPO_URL, SITE_URL, __version__
from .widgets import EntryCard, Task, field, make_button, make_card, make_label, repolish, secret_field

SAMPLES = {
    "en": "Hello, this is a voice test from VocalTranslate.",
    "es": "Hola, esta es una prueba de voz de VocalTranslate.",
    "de": "Hallo, das ist ein Stimmtest von VocalTranslate.",
    "fr": "Bonjour, ceci est un test de voix de VocalTranslate.",
    "it": "Ciao, questo e un test vocale di VocalTranslate.",
    "pt": "Ola, este e um teste de voz do VocalTranslate.",
    "nl": "Hallo, dit is een stemtest van VocalTranslate.",
    "pl": "Czesc, to jest test glosu VocalTranslate.",
    "tr": "Merhaba, bu VocalTranslate ses testidir.",
    "sv": "Hej, det har ar ett rosttest fran VocalTranslate.",
    "ru": "Привет, это тест голоса VocalTranslate.",
}

WHISPER_CHOICES = [
    ("Tiny - fastest, least accurate", "tiny"),
    ("Base - balanced (recommended)", "base"),
    ("Small - most accurate, needs a stronger PC", "small"),
]


def page_shell(title, subtitle):
    page = QWidget()
    outer = QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    inner = QWidget()
    body = QVBoxLayout(inner)
    body.setContentsMargins(32, 28, 32, 28)
    body.setSpacing(18)
    body.addWidget(make_label(title, "h1"))
    body.addWidget(make_label(subtitle, "muted", True))
    scroll.setWidget(inner)
    outer.addWidget(scroll)
    return page, body


def bind_line(edit, cfg, section, key):
    edit.setText(str(cfg.data[section].get(key, "")))
    edit.textChanged.connect(lambda value: cfg.set_in(section, key, value.strip(), save=False))
    edit.editingFinished.connect(cfg.save)


def bind_combo_text(combo, cfg, section, key, items):
    combo.setEditable(True)
    combo.addItems(items)
    combo.setCurrentText(str(cfg.data[section].get(key, "")))
    combo.currentTextChanged.connect(lambda value: cfg.set_in(section, key, value.strip()))


def fill_choice(combo, choices, current):
    combo.clear()
    for label, value in choices:
        combo.addItem(label, value)
    index = combo.findData(current)
    combo.setCurrentIndex(index if index >= 0 else 0)


class LivePage(QWidget):
    toggleRequested = Signal()
    stopSpeechRequested = Signal()
    redetectRequested = Signal(int)
    languageChosen = Signal(int, str)
    replayRequested = Signal(int)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.cards = {}
        self.order = []
        self.languages = [(name, SOURCE_LANGUAGES[name]) for name in source_names()]
        self.actions_enabled = False

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 22)
        root.setSpacing(18)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(make_label("Live translation", "h1"))
        self.status = make_label("Ready. Press Start and talk.", "status")
        titles.addWidget(self.status)
        header.addLayout(titles, 1)
        self.button = make_button("Start", "primary")
        self.button.setMinimumWidth(170)
        self.button.setMinimumHeight(50)
        self.button.setProperty("mode", "idle")
        self.button.clicked.connect(self.toggleRequested.emit)
        header.addWidget(self.button, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header)

        controls, controls_layout = make_card()
        controls_layout.setContentsMargins(20, 16, 20, 16)
        row = QHBoxLayout()
        row.setSpacing(16)
        self.source_combo = QComboBox()
        self.source_combo.addItem("Auto-detect", "auto")
        for name, code in self.languages:
            self.source_combo.addItem(name, code)
        index = self.source_combo.findData(cfg.data.get("source_language", "auto"))
        self.source_combo.setCurrentIndex(index if index >= 0 else 0)
        self.source_combo.currentIndexChanged.connect(self.source_changed)
        self.source_combo.setToolTip("Leave on Auto-detect, or lock a language if detection keeps getting it wrong")
        self.target_combo = QComboBox()
        for name, code in LANGUAGES.items():
            self.target_combo.addItem(name, code)
        index = self.target_combo.findData(cfg.data.get("target_language", "en"))
        self.target_combo.setCurrentIndex(index if index >= 0 else 0)
        self.target_combo.currentIndexChanged.connect(self.target_changed)
        self.level = QProgressBar()
        self.level.setObjectName("level")
        self.level.setRange(0, 100)
        self.level.setValue(0)
        self.level.setTextVisible(False)
        row.addWidget(field("I speak", self.source_combo), 2)
        row.addWidget(field("Translate into", self.target_combo), 2)
        meter = QWidget()
        meter_layout = QVBoxLayout(meter)
        meter_layout.setContentsMargins(0, 0, 0, 0)
        meter_layout.setSpacing(6)
        meter_layout.addWidget(make_label("Microphone level", "muted"))
        meter_layout.addSpacing(10)
        meter_layout.addWidget(self.level)
        meter_layout.addStretch(1)
        row.addWidget(meter, 2)
        self.stop_speech = make_button("Stop speech", "ghost")
        self.stop_speech.setToolTip("Cut off whatever is being spoken right now")
        self.stop_speech.clicked.connect(self.stopSpeechRequested.emit)
        row.addWidget(self.stop_speech, 0, Qt.AlignmentFlag.AlignBottom)
        controls_layout.addLayout(row)
        root.addWidget(controls)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        holder = QWidget()
        self.feed = QVBoxLayout(holder)
        self.feed.setContentsMargins(0, 0, 8, 0)
        self.feed.setSpacing(12)
        self.empty = make_label(
            "Nothing yet. Press Start, then talk. Each sentence shows up here with the language it was detected as.",
            "empty",
            True,
        )
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setMinimumHeight(160)
        self.feed.addWidget(self.empty)
        self.feed.addStretch(1)
        self.scroll.setWidget(holder)
        root.addWidget(self.scroll, 1)

        footer = QHBoxLayout()
        self.hint = make_label("Use headphones if you turn on speaker monitoring, so your mic does not hear it.", "hint", True)
        footer.addWidget(self.hint, 1)
        self.clear_button = make_button("Clear list", "ghost")
        self.clear_button.clicked.connect(self.clear)
        footer.addWidget(self.clear_button)
        root.addLayout(footer)

    def source_changed(self, index):
        self.cfg.set("source_language", self.source_combo.itemData(index))

    def target_changed(self, index):
        self.cfg.set("target_language", self.target_combo.itemData(index))

    def set_status(self, text):
        self.status.setText(text)

    def set_hint(self, text):
        self.hint.setText(text)

    def set_level(self, rms):
        value = min(100, int((rms ** 0.5) * 190))
        self.level.setValue(max(value, int(self.level.value() * 0.8)))

    def set_mode(self, mode):
        texts = {"idle": "Start", "starting": "Cancel", "running": "Stop", "stopping": "Stopping ..."}
        self.button.setText(texts.get(mode, "Start"))
        self.button.setProperty("mode", mode)
        self.button.setEnabled(mode != "stopping")
        repolish(self.button)
        if mode == "idle":
            self.level.setValue(0)

    def set_actions_enabled(self, enabled):
        self.actions_enabled = enabled
        for card in self.cards.values():
            card.set_enabled_actions(enabled)

    def upsert(self, data):
        card = self.cards.get(data["id"])
        if card is not None:
            card.update_data(data)
            return
        bar = self.scroll.verticalScrollBar()
        card = EntryCard(data, self.languages)
        card.set_enabled_actions(self.actions_enabled)
        card.redetect.connect(self.redetectRequested.emit)
        card.languageChosen.connect(self.languageChosen.emit)
        card.replay.connect(self.replayRequested.emit)
        self.empty.hide()
        self.feed.insertWidget(self.feed.count() - 1, card)
        self.cards[data["id"]] = card
        self.order.append(data["id"])
        limit = max(10, int(self.cfg.data.get("history_limit", 60)))
        while len(self.order) > limit:
            old = self.cards.pop(self.order.pop(0))
            old.setParent(None)
            old.deleteLater()
        QTimer.singleShot(40, lambda: bar.setValue(bar.maximum()))

    def clear(self):
        for card in self.cards.values():
            card.setParent(None)
            card.deleteLater()
        self.cards.clear()
        self.order.clear()
        self.empty.show()


class VoicePage(QWidget):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.tasks = set()
        page, body = page_shell(
            "Voice",
            "Pick who speaks the translation. Online voices sound the best, the local voice works with no internet.",
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(page)

        card, layout = make_card()
        self.provider_combo = QComboBox()
        for key, label in tts.labels().items():
            self.provider_combo.addItem(label, key)
        index = self.provider_combo.findData(cfg.data.get("voice_provider", "fish"))
        self.provider_combo.setCurrentIndex(index if index >= 0 else 0)
        layout.addWidget(field("Voice provider", self.provider_combo))
        self.stack = QStackedWidget()
        self.stack.addWidget(self.build_fish())
        self.stack.addWidget(self.build_elevenlabs())
        self.stack.addWidget(self.build_openai())
        self.stack.addWidget(self.build_local())
        layout.addWidget(self.stack)
        body.addWidget(card)
        self.provider_combo.currentIndexChanged.connect(self.provider_changed)
        self.stack.setCurrentIndex(max(0, self.provider_combo.currentIndex()))

        test_card, test_layout = make_card()
        test_layout.addWidget(make_label("Try the voice", "h2"))
        self.test_text = QLineEdit()
        self.test_text.setPlaceholderText("Leave empty to use a sample sentence in your target language")
        test_layout.addWidget(self.test_text)
        row = QHBoxLayout()
        self.test_button = make_button("Play test", "secondary")
        self.test_button.clicked.connect(self.run_test)
        self.test_result = make_label("", "hint", True)
        row.addWidget(self.test_button)
        row.addWidget(self.test_result, 1)
        test_layout.addLayout(row)
        body.addWidget(test_card)
        body.addStretch(1)

    def provider_changed(self, index):
        self.stack.setCurrentIndex(index)
        self.cfg.set("voice_provider", self.provider_combo.itemData(index))

    def build_fish(self):
        holder = QWidget()
        layout = QVBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        row, edit = secret_field("Fish Audio API key")
        bind_line(edit, self.cfg, "fish", "api_key")
        layout.addWidget(row)
        voice = QLineEdit()
        voice.setPlaceholderText("Voice model ID (client ID), leave empty for the default voice")
        bind_line(voice, self.cfg, "fish", "voice_id")
        layout.addWidget(field("Voice model ID", voice))
        model = QComboBox()
        bind_combo_text(model, self.cfg, "fish", "model", ["s2.1-pro-free", "s1", "speech-1.6", "speech-1.5"])
        layout.addWidget(field("Speech model", model))
        return holder

    def build_elevenlabs(self):
        holder = QWidget()
        layout = QVBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        row, edit = secret_field("ElevenLabs API key")
        bind_line(edit, self.cfg, "elevenlabs", "api_key")
        layout.addWidget(row)
        voice = QLineEdit()
        bind_line(voice, self.cfg, "elevenlabs", "voice_id")
        layout.addWidget(field("Voice ID", voice, "Copy it from your ElevenLabs voice library."))
        model = QComboBox()
        bind_combo_text(
            model,
            self.cfg,
            "elevenlabs",
            "model",
            ["eleven_multilingual_v2", "eleven_flash_v2_5", "eleven_turbo_v2_5"],
        )
        layout.addWidget(field("Model", model))
        return holder

    def build_openai(self):
        holder = QWidget()
        layout = QVBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        row, edit = secret_field("API key")
        bind_line(edit, self.cfg, "openai", "api_key")
        layout.addWidget(row)
        base = QLineEdit()
        bind_line(base, self.cfg, "openai", "base_url")
        layout.addWidget(field("Server address", base, "Works with OpenAI and with any server that offers the same speech API."))
        model = QComboBox()
        bind_combo_text(model, self.cfg, "openai", "model", ["gpt-4o-mini-tts", "tts-1", "tts-1-hd"])
        layout.addWidget(field("Model", model))
        voice = QComboBox()
        bind_combo_text(
            voice,
            self.cfg,
            "openai",
            "voice",
            ["alloy", "ash", "ballad", "coral", "echo", "fable", "nova", "onyx", "sage", "shimmer"],
        )
        layout.addWidget(field("Voice", voice))
        return holder

    def build_local(self):
        holder = QWidget()
        layout = QVBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        model = QLineEdit()
        bind_line(model, self.cfg, "local", "model")
        layout.addWidget(
            field(
                "Voice model",
                model,
                "Type auto to pick a voice that matches your target language. The voice downloads the first time you use it.",
            )
        )
        row = QHBoxLayout()
        row.setSpacing(14)
        speaker = QSpinBox()
        speaker.setRange(0, 999)
        speaker.setValue(int(self.cfg.data["local"].get("speaker", 0)))
        speaker.valueChanged.connect(lambda value: self.cfg.set_in("local", "speaker", int(value)))
        speed = QDoubleSpinBox()
        speed.setRange(0.5, 2.0)
        speed.setSingleStep(0.1)
        speed.setValue(float(self.cfg.data["local"].get("speed", 1.0)))
        speed.valueChanged.connect(lambda value: self.cfg.set_in("local", "speed", float(value)))
        row.addWidget(field("Speaker number", speaker), 1)
        row.addWidget(field("Speed", speed), 1)
        layout.addLayout(row)
        return holder

    def run_test(self):
        text = self.test_text.text().strip()
        if not text:
            text = SAMPLES.get(self.cfg.data.get("target_language", "en"), SAMPLES["en"])
        self.test_button.setEnabled(False)
        self.test_result.setText("Working. A local voice may download on the first test.")
        task = Task(play_test, self.cfg, text)
        self.tasks.add(task)
        task.done.connect(lambda result, error, item=task: self.test_done(item, result, error))
        task.start()

    def test_done(self, task, result, error):
        self.tasks.discard(task)
        self.test_button.setEnabled(True)
        if error is not None:
            self.test_result.setText("That did not work: %s" % error)
        else:
            self.test_result.setText(result)


def play_test(cfg, text):
    name = cfg.data["voice_provider"]
    provider = tts.create(name, cfg.data, cfg.data.get("target_language", "en"), lambda message: None)
    provider.prepare()
    data = tts.render(provider, text)
    if not data:
        raise RuntimeError("No audio came back from the voice provider.")
    player = Player(find_device(cfg.data.get("monitor_device", "default"), "output"))
    try:
        player.push(data)
        seconds = len(data) / (2.0 * OUTPUT_RATE)
        time.sleep(seconds + 0.5)
    finally:
        player.close()
    return "Played %.1f seconds of audio on your speakers." % seconds


class AudioPage(QWidget):
    cableInstallRequested = Signal()

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        page, body = page_shell(
            "Audio",
            "Choose your real microphone and where the translated voice goes. Your apps pick the virtual microphone.",
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(page)

        card, layout = make_card()
        self.input_combo = QComboBox()
        self.output_combo = QComboBox()
        self.monitor_check = QCheckBox("Also play the translation on my speakers or headphones")
        self.monitor_combo = QComboBox()
        layout.addWidget(field("Microphone (what you speak into)", self.input_combo))
        layout.addWidget(
            field(
                "Virtual microphone output",
                self.output_combo,
                "Automatic is right for almost everyone. It uses the VocalTranslate virtual microphone.",
            )
        )
        layout.addWidget(self.monitor_check)
        layout.addWidget(field("Monitor device", self.monitor_combo))
        row = QHBoxLayout()
        self.refresh_button = make_button("Refresh devices", "ghost")
        self.refresh_button.clicked.connect(self.refresh)
        row.addWidget(self.refresh_button)
        row.addStretch(1)
        layout.addLayout(row)
        body.addWidget(card)

        engine_card, engine_layout = make_card()
        self.size_combo = QComboBox()
        fill_choice(self.size_combo, WHISPER_CHOICES, cfg.data.get("whisper_size", "base"))
        self.size_combo.currentIndexChanged.connect(lambda i: cfg.set("whisper_size", self.size_combo.itemData(i)))
        engine_layout.addWidget(
            field(
                "Speech recognition model",
                self.size_combo,
                "Bigger models understand more accents and languages but need more memory. Changes apply the next time you press Start.",
            )
        )
        self.corrections = QCheckBox("Speak the corrected sentence when I use Detect again or Wrong language")
        self.corrections.setChecked(bool(cfg.data.get("speak_corrections", True)))
        self.corrections.toggled.connect(lambda value: cfg.set("speak_corrections", bool(value)))
        engine_layout.addWidget(self.corrections)
        body.addWidget(engine_card)

        cable_card, cable_layout = make_card()
        cable_layout.addWidget(make_label("Virtual audio cable", "h2"))
        self.cable_status = make_label("", "muted", True)
        cable_layout.addWidget(self.cable_status)
        self.cable_button = make_button("Install virtual audio cable", "secondary")
        self.cable_button.clicked.connect(self.cableInstallRequested.emit)
        cable_layout.addWidget(self.cable_button, 0, Qt.AlignmentFlag.AlignLeft)
        body.addWidget(cable_card)
        body.addStretch(1)

        self.refresh()
        self.monitor_check.setChecked(bool(cfg.data.get("monitor", False)))
        self.monitor_check.toggled.connect(self.monitor_toggled)
        self.input_combo.currentIndexChanged.connect(lambda i: cfg.set("input_device", self.input_combo.itemData(i)))
        self.output_combo.currentIndexChanged.connect(lambda i: cfg.set("output_device", self.output_combo.itemData(i)))
        self.monitor_combo.currentIndexChanged.connect(lambda i: cfg.set("monitor_device", self.monitor_combo.itemData(i)))
        self.monitor_toggled(self.monitor_check.isChecked())

    def monitor_toggled(self, value):
        self.cfg.set("monitor", bool(value))
        self.monitor_combo.setEnabled(bool(value))

    def fill_devices(self, combo, first, names, current, key):
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(first, key)
        for name in names:
            combo.addItem(name, name)
        index = combo.findData(current)
        combo.setCurrentIndex(index if index >= 0 else 0)
        combo.blockSignals(False)

    def refresh(self):
        self.fill_devices(self.input_combo, "System default microphone", list_devices("input"), self.cfg.data["input_device"], "default")
        outputs = list_devices("output")
        self.fill_devices(self.output_combo, "Automatic (virtual microphone)", outputs, self.cfg.data["output_device"], "auto")
        self.fill_devices(self.monitor_combo, "System default output", outputs, self.cfg.data["monitor_device"], "default")
        self.refresh_cable()

    def refresh_cable(self):
        if not cable_needed():
            self.cable_status.setText("Nothing to install here. VocalTranslate creates the virtual microphone itself.")
            self.cable_button.hide()
            return
        if find_cable() is not None:
            self.cable_status.setText("Installed. Pick the cable output as the microphone in Discord, Teams, OBS or any other app.")
            self.cable_button.hide()
        else:
            self.cable_status.setText(
                "Not found. The virtual microphone needs a free audio cable driver. "
                "Windows will ask for permission once."
            )
            self.cable_button.show()

    def set_busy_cable(self, busy):
        self.cable_button.setEnabled(not busy)

    def set_locked(self, locked):
        for widget in (
            self.input_combo,
            self.output_combo,
            self.size_combo,
            self.refresh_button,
            self.monitor_check,
            self.cable_button,
        ):
            widget.setEnabled(not locked)
        self.monitor_combo.setEnabled((not locked) and self.monitor_check.isChecked())


class SystemPage(QWidget):
    checkRequested = Signal()
    installRequested = Signal()

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        page, body = page_shell(
            "System",
            "How your PC compares with what VocalTranslate needs, plus updates and startup.",
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(page)

        specs, specs_layout = make_card()
        specs_layout.addWidget(make_label("Your PC", "h2"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(22)
        grid.setVerticalSpacing(10)
        for column, title in enumerate(["", "Your PC", "Minimum", "Recommended", ""]):
            grid.addWidget(make_label(title, "muted"), 0, column)
        for row, item in enumerate(system.report(), start=1):
            grid.addWidget(make_label(item["name"]), row, 0)
            grid.addWidget(make_label(item["value"]), row, 1)
            grid.addWidget(make_label(item["minimum"], "muted"), row, 2)
            grid.addWidget(make_label(item["recommended"], "muted"), row, 3)
            pill = make_label({"good": "Great", "ok": "OK", "low": "Below minimum"}[item["status"]], "pill")
            pill.setProperty("tone", item["status"])
            repolish(pill)
            grid.addWidget(pill, row, 4, Qt.AlignmentFlag.AlignLeft)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        grid.setColumnStretch(3, 1)
        specs_layout.addLayout(grid)
        specs_layout.addWidget(
            make_label(
                "The Small recognition model and the local voices like extra memory. Online voices need a working internet connection.",
                "hint",
                True,
            )
        )
        body.addWidget(specs)

        updates, updates_layout = make_card()
        updates_layout.addWidget(make_label("Updates", "h2"))
        self.version_label = make_label("You have version %s." % __version__, "muted")
        self.update_label = make_label("", "muted", True)
        updates_layout.addWidget(self.version_label)
        updates_layout.addWidget(self.update_label)
        row = QHBoxLayout()
        self.check_button = make_button("Check for updates", "secondary")
        self.check_button.clicked.connect(self.checkRequested.emit)
        self.install_button = make_button("Install update", "ghost")
        self.install_button.clicked.connect(self.installRequested.emit)
        self.install_button.hide()
        row.addWidget(self.check_button)
        row.addWidget(self.install_button)
        row.addStretch(1)
        updates_layout.addLayout(row)
        self.check_box = QCheckBox("Check for updates when the app starts")
        self.check_box.setChecked(bool(cfg.data.get("check_updates", True)))
        self.check_box.toggled.connect(lambda value: cfg.set("check_updates", bool(value)))
        self.auto_box = QCheckBox("Install new versions automatically when the app starts")
        self.auto_box.setChecked(bool(cfg.data.get("auto_install_updates", False)))
        self.auto_box.toggled.connect(lambda value: cfg.set("auto_install_updates", bool(value)))
        updates_layout.addWidget(self.check_box)
        updates_layout.addWidget(self.auto_box)
        self.upcoming_title = make_label("Coming up", "h2")
        self.upcoming_label = make_label("", "muted", True)
        self.upcoming_title.hide()
        self.upcoming_label.hide()
        updates_layout.addWidget(self.upcoming_title)
        updates_layout.addWidget(self.upcoming_label)
        body.addWidget(updates)

        general, general_layout = make_card()
        general_layout.addWidget(make_label("General", "h2"))
        self.startup_box = QCheckBox("Launch VocalTranslate when Windows starts")
        if startup.supported():
            self.startup_box.setChecked(startup.is_enabled())
            self.startup_box.toggled.connect(lambda value: startup.set_enabled(bool(value)))
            general_layout.addWidget(self.startup_box)
        else:
            self.startup_box.hide()
        self.folder_button = make_button("Open data folder", "ghost")
        self.folder_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir()))))
        general_layout.addWidget(self.folder_button, 0, Qt.AlignmentFlag.AlignLeft)
        general_layout.addWidget(
            make_label("Models, settings and downloads live in that folder, next to the app.", "hint", True)
        )
        body.addWidget(general)
        body.addStretch(1)

    def set_update_text(self, text):
        self.update_label.setText(text)

    def set_checking(self, busy):
        self.check_button.setEnabled(not busy)

    def set_install_visible(self, visible, label="Install update"):
        self.install_button.setText(label)
        self.install_button.setVisible(visible)

    def set_install_enabled(self, enabled):
        self.install_button.setEnabled(enabled)

    def set_upcoming(self, items):
        lines = []
        for item in items[:5]:
            line = "Version %s - %s" % (item.get("version", "?"), item.get("title", ""))
            if item.get("eta"):
                line += " (%s)" % item["eta"]
            lines.append(line)
        visible = bool(lines)
        self.upcoming_label.setText("\n".join(lines))
        self.upcoming_title.setVisible(visible)
        self.upcoming_label.setVisible(visible)


class AboutPage(QWidget):
    def __init__(self):
        super().__init__()
        page, body = page_shell("About", "VocalTranslate - speak your language, be heard in theirs.")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(page)

        card, layout = make_card()
        layout.addWidget(make_label("VocalTranslate %s" % __version__, "h2"))
        layout.addWidget(
            make_label(
                "A live translator that listens to you, works out the language, translates it on your PC and says it "
                "through a virtual microphone in the voice you choose.",
                "muted",
                True,
            )
        )
        layout.addWidget(make_label("Made by %s." % AUTHORS))
        row = QHBoxLayout()
        for text, url in (("GitHub", REPO_URL), ("Website", SITE_URL), ("Report a problem", REPO_URL + "/issues")):
            button = make_button(text, "ghost")
            button.clicked.connect(lambda checked=False, target=url: QDesktopServices.openUrl(QUrl(target)))
            row.addWidget(button)
        row.addStretch(1)
        layout.addLayout(row)
        body.addWidget(card)

        notes, notes_layout = make_card()
        notes_layout.addWidget(make_label("Good to know", "h2"))
        notes_layout.addWidget(
            make_label(
                "Speech recognition, language detection and translation all run on your computer. Only the voice "
                "provider you pick online (Fish Audio, ElevenLabs or an OpenAI compatible server) receives the text "
                "that gets spoken. The local voice sends nothing anywhere.",
                "muted",
                True,
            )
        )
        notes_layout.addWidget(
            make_label(
                "Free to use and show, not free to change or fork. See the LICENSE file for the exact terms.",
                "muted",
                True,
            )
        )
        body.addWidget(notes)
        body.addStretch(1)
