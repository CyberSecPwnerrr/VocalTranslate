import copy
import json
import time

from .. import startup, system, tts
from ..config import DEFAULTS, merge
from . import fx
from ..audio import OUTPUT_RATE, Player, cable_needed, find_cable, find_device, list_devices
from ..languages import LANGUAGES, SOURCE_LANGUAGES, language_name, source_names
from ..paths import data_dir
from ..qt import (
    QComboBox,
    QDesktopServices,
    QDoubleSpinBox,
    QFileDialog,
    QMessageBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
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
from ..version import APP_NAME, AUTHORS, REPO_URL, SITE_URL, __version__
from ..presets import ASR_ENGINES, LATENCY, PRESETS, SENTENCE_MODELS, TRANSLATION_ENGINES
from ..presets import apply as apply_preset
from .anim import ActionButton, Segmented, StageChip, Waveform
from .dialogs import FishVoices, KeyCapture
from .widgets import EntryCard, Task, field, make_button, make_card, make_label, repolish, secret_field, switch_row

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
    muteRequested = Signal()
    pttChanged = Signal(bool)
    redetectRequested = Signal(int)
    languageChosen = Signal(int, str)
    replayRequested = Signal(int)
    overlayToggled = Signal(bool)
    modeChanged = Signal(str)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.cards = {}
        self.order = []
        self.log = {}
        self.speaking = set()
        self.stage = ""
        self.detected = {}
        self.languages = [(name, SOURCE_LANGUAGES[name]) for name in source_names()]
        self.actions_enabled = False
        self.running = False

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 22)
        root.setSpacing(16)

        header = QHBoxLayout()
        header.setSpacing(10)
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(make_label("Live", "h1"))
        self.status = make_label("Ready. Press Start and talk. You do not have to wait for the end of a sentence.", "status")
        titles.addWidget(self.status)
        header.addLayout(titles, 1)
        self.mute_button = make_button("Mute", "ghost")
        self.mute_button.clicked.connect(self.muteRequested.emit)
        self.mute_button.hide()
        header.addWidget(self.mute_button, 0, Qt.AlignmentFlag.AlignVCenter)
        self.talk_button = make_button("Hold to talk", "secondary")
        self.talk_button.setMinimumHeight(52)
        self.talk_button.pressed.connect(lambda: self.pttChanged.emit(True))
        self.talk_button.released.connect(lambda: self.pttChanged.emit(False))
        self.talk_button.hide()
        header.addWidget(self.talk_button, 0, Qt.AlignmentFlag.AlignVCenter)
        self.button = ActionButton("Start")
        self.button.clicked.connect(self.toggleRequested.emit)
        header.addWidget(self.button, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header)

        controls, controls_layout = make_card()
        controls_layout.setContentsMargins(20, 16, 20, 16)
        controls_layout.setSpacing(14)
        self.mode = Segmented(
            [("Interpreter", "interpreter"), ("Voice changer", "changer")], cfg.data.get("mode", "interpreter")
        )
        self.mode.changed.connect(self.mode_changed)
        controls_layout.addWidget(self.mode)
        row = QHBoxLayout()
        row.setSpacing(14)
        self.source_combo = QComboBox()
        self.source_combo.addItem("Auto-detect", "auto")
        for name, code in self.languages:
            self.source_combo.addItem(name, code)
        self.source_combo.currentIndexChanged.connect(self.source_changed)
        self.source_combo.setToolTip("Leave on Auto-detect, or lock a language if detection keeps getting it wrong")
        self.target_combo = QComboBox()
        for name, code in LANGUAGES.items():
            self.target_combo.addItem(name, code)
        index = self.target_combo.findData(cfg.data.get("target_language", "en"))
        self.target_combo.setCurrentIndex(index if index >= 0 else 0)
        self.target_combo.currentIndexChanged.connect(self.target_changed)
        row.addWidget(field("I speak", self.source_combo), 3)
        self.arrow = make_label("to", "arrow")
        self.arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(self.arrow, 0, Qt.AlignmentFlag.AlignBottom)
        self.target_field = field("They hear", self.target_combo)
        row.addWidget(self.target_field, 3)
        self.stop_speech = make_button("Stop speech", "ghost")
        self.stop_speech.setToolTip("Cut off whatever is being spoken right now and clear the queue")
        self.stop_speech.clicked.connect(self.stopSpeechRequested.emit)
        row.addWidget(self.stop_speech, 0, Qt.AlignmentFlag.AlignBottom)
        controls_layout.addLayout(row)
        root.addWidget(controls)

        stage = QFrame()
        stage.setObjectName("stage")
        stage_layout = QVBoxLayout(stage)
        stage_layout.setContentsMargins(20, 16, 20, 14)
        stage_layout.setSpacing(8)
        self.wave = Waveform()
        stage_layout.addWidget(self.wave)
        self.wave_them = Waveform(48)
        self.wave_them.setMinimumHeight(42)
        stage_layout.addWidget(self.wave_them)
        chips = QHBoxLayout()
        chips.setSpacing(8)
        self.chip_hear = StageChip("Hearing")
        self.chip_translate = StageChip("Translating")
        self.chip_speak = StageChip("Speaking")
        chips.addWidget(self.chip_hear)
        chips.addWidget(self.chip_translate)
        chips.addWidget(self.chip_speak)
        chips.addStretch(1)
        self.detected_label = make_label("", "lag")
        self.lag = make_label("", "lag")
        chips.addWidget(self.detected_label)
        chips.addSpacing(12)
        chips.addWidget(self.lag)
        stage_layout.addLayout(chips)
        self.partial = make_label("", "partial", True)
        self.partial.hide()
        stage_layout.addWidget(self.partial)
        self.partial_them = make_label("", "partial", True)
        self.partial_them.hide()
        stage_layout.addWidget(self.partial_them)
        self.engine_info = make_label("", "engineinfo")
        stage_layout.addWidget(self.engine_info)
        root.addWidget(stage)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        holder = QWidget()
        self.feed = QVBoxLayout(holder)
        self.feed.setContentsMargins(0, 0, 8, 0)
        self.feed.setSpacing(12)
        self.empty = make_label(
            "Nothing yet. Press Start and just talk. Every finished sentence is translated and spoken while you keep going.",
            "empty",
            True,
        )
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setMinimumHeight(120)
        self.feed.addWidget(self.empty)
        self.feed.addStretch(1)
        self.scroll.setWidget(holder)
        root.addWidget(self.scroll, 1)

        footer = QHBoxLayout()
        footer.setSpacing(12)
        self.hint = make_label("Use headphones if you turn on speaker monitoring, so your mic does not hear it.", "hint", True)
        footer.addWidget(self.hint, 1)
        overlay_row, self.overlay_switch = switch_row("Subtitle overlay", None, bool(cfg.data.get("overlay", False)))
        self.overlay_switch.toggled.connect(self.overlay_changed)
        footer.addWidget(overlay_row)
        self.export_button = make_button("Save transcript", "ghost")
        self.export_button.clicked.connect(self.export)
        footer.addWidget(self.export_button)
        self.clear_button = make_button("Clear list", "ghost")
        self.clear_button.clicked.connect(self.clear)
        footer.addWidget(self.clear_button)
        root.addLayout(footer)

        self.apply_mode()
        self.set_trigger(cfg.data.get("trigger", "auto"))
        self.set_speaker_visible(bool(cfg.data["speaker"].get("enabled", False)))

    def source_key(self):
        if self.cfg.data.get("mode") == "changer":
            return self.cfg.data["changer"].get("language", "auto")
        return self.cfg.data.get("source_language", "auto")

    def apply_mode(self):
        changer = self.cfg.data.get("mode") == "changer"
        self.source_combo.blockSignals(True)
        index = self.source_combo.findData(self.source_key())
        self.source_combo.setCurrentIndex(index if index >= 0 else 0)
        self.source_combo.blockSignals(False)
        self.target_field.setVisible(not changer)
        self.arrow.setVisible(not changer)

    def mode_changed(self, value):
        self.cfg.set("mode", value)
        self.apply_mode()
        self.modeChanged.emit(value)

    def reload_mode(self):
        self.mode.setValue(self.cfg.data.get("mode", "interpreter"))
        self.apply_mode()

    def source_changed(self, index):
        code = self.source_combo.itemData(index)
        if self.cfg.data.get("mode") == "changer":
            self.cfg.set_in("changer", "language", code)
        else:
            self.cfg.set("source_language", code)

    def target_changed(self, index):
        self.cfg.set("target_language", self.target_combo.itemData(index))

    def overlay_changed(self, value):
        self.cfg.set("overlay", bool(value))
        self.overlayToggled.emit(bool(value))

    def set_trigger(self, trigger):
        self.talk_button.setVisible(trigger == "ptt")

    def set_speaker_visible(self, visible):
        self.wave_them.setVisible(visible)
        if not visible:
            self.partial_them.hide()

    def set_muted(self, muted):
        self.mute_button.setText("Unmute" if muted else "Mute")

    def set_ptt_down(self, down):
        self.talk_button.setText("Talking ..." if down else "Hold to talk")

    def set_status(self, text):
        self.status.setText(text)

    def set_hint(self, text):
        self.hint.setText(text)

    def set_level(self, role, rms):
        (self.wave if role == "mic" else self.wave_them).push(rms)

    def set_stage(self, stage):
        self.stage = stage
        self.refresh_chips()

    def refresh_chips(self):
        self.chip_hear.set_on(self.stage == "transcribing")
        self.chip_translate.set_on(self.stage == "translating")
        self.chip_speak.set_on(bool(self.speaking))

    def set_partial(self, role, text):
        label = self.partial if role == "mic" else self.partial_them
        text = (text or "").strip()
        prefix = "Hearing you: " if role == "mic" else "Hearing them: "
        label.setText(prefix + text if text else "")
        label.setVisible(bool(text))

    def set_lag(self, seconds):
        self.lag.setText("Voice is %.1f s behind you" % seconds if seconds > 0 else "")

    def set_detected(self, role, code):
        if code:
            self.detected[role] = language_name(code)
        else:
            self.detected.pop(role, None)
        parts = []
        if "mic" in self.detected:
            parts.append("You: %s" % self.detected["mic"])
        if "speaker" in self.detected:
            parts.append("Them: %s" % self.detected["speaker"])
        self.detected_label.setText("   ".join(parts))

    def set_engine_info(self, text):
        self.engine_info.setText(text)

    def set_mode(self, mode):
        texts = {"idle": "Start", "starting": "Cancel", "running": "Stop", "stopping": "Stopping ..."}
        self.button.set_mode(mode, texts.get(mode, "Start"))
        self.wave.set_running(mode == "running")
        self.wave_them.set_running(mode == "running")
        self.running = mode == "running"
        self.mute_button.setVisible(mode == "running")
        self.mode.setEnabled(mode == "idle")
        if mode == "idle":
            self.speaking.clear()
            self.stage = ""
            self.refresh_chips()
            self.set_partial("mic", "")
            self.set_partial("speaker", "")
            self.set_lag(0)
            self.detected.clear()
            self.set_detected("mic", "")
            self.set_engine_info("")
            self.set_muted(False)
            self.set_ptt_down(False)

    def set_actions_enabled(self, enabled):
        self.actions_enabled = enabled
        for card in self.cards.values():
            card.set_enabled_actions(enabled)

    def upsert(self, data):
        self.log[data["id"]] = data
        if data["state"] == "speaking":
            self.speaking.add(data["id"])
        else:
            self.speaking.discard(data["id"])
        self.refresh_chips()
        card = self.cards.get(data["id"])
        if card is not None:
            card.update_data(data)
            return
        bar = self.scroll.verticalScrollBar()
        stick = bar.value() >= bar.maximum() - 40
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
            old_id = self.order.pop(0)
            old = self.cards.pop(old_id)
            old.setParent(None)
            old.deleteLater()
        if stick:
            QTimer.singleShot(60, lambda: bar.setValue(bar.maximum()))

    def clear(self):
        for card in self.cards.values():
            card.setParent(None)
            card.deleteLater()
        self.cards.clear()
        self.order.clear()
        self.speaking.clear()
        self.refresh_chips()
        self.empty.show()

    def transcript(self):
        lines = []
        for entry_id in sorted(self.log):
            data = self.log[entry_id]
            who = "You" if data.get("channel") == "mic" else "Them"
            route = data["lang_name"]
            if data.get("target_name") and data.get("target") != data.get("lang"):
                route += " to " + data["target_name"]
            lines.append("[%s] %s (%s)" % (data["time"], who, route))
            lines.append("  " + data["text"])
            if data["output"] and data["output"] != data["text"]:
                lines.append("  " + data["output"])
            lines.append("")
        return "\n".join(lines)

    def export(self):
        if not self.log:
            self.set_status("There is nothing to save yet.")
            return
        path, chosen = QFileDialog.getSaveFileName(self, "Save transcript", "transcript.txt", "Text files (*.txt)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(self.transcript())
        except Exception as exc:
            self.set_status("Could not save the transcript: %s" % exc)
            return
        self.set_status("Transcript saved.")


class VoicePage(QWidget):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.tasks = set()
        page, body = page_shell(
            "Voices",
            "Pick who speaks the translation. Online voices sound the best, the local voice works with no internet.",
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(page)

        speak_card, speak_layout = make_card()
        speak_row, self.speak_switch = switch_row(
            "Speak the result out loud",
            "Turn this off for subtitles only. Nothing is sent to a voice provider.",
            bool(cfg.data.get("speak_enabled", True)),
        )
        self.speak_switch.toggled.connect(lambda value: cfg.set("speak_enabled", bool(value)))
        speak_layout.addWidget(speak_row)
        body.addWidget(speak_card)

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
        self.fish_voices = FishVoices(self.cfg, self)
        layout.addWidget(self.fish_voices)
        model = QComboBox()
        bind_combo_text(model, self.cfg, "fish", "model", ["s2.1-pro-free", "s1", "speech-1.6", "speech-1.5"])
        layout.addWidget(field("Speech model", model))
        speed = QDoubleSpinBox()
        speed.setRange(0.5, 2.0)
        speed.setSingleStep(0.1)
        speed.setValue(float(self.cfg.data["fish"].get("speed", 1.0)))
        speed.valueChanged.connect(lambda value: self.cfg.set_in("fish", "speed", float(value)))
        layout.addWidget(field("Speaking speed", speed, "1.0 is normal. Higher is faster."))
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
        monitor_row, self.monitor_check = switch_row(
            "Also play the translation on my speakers or headphones", None, bool(cfg.data.get("monitor", False))
        )
        self.monitor_combo = QComboBox()
        layout.addWidget(field("Microphone (what you speak into)", self.input_combo))
        layout.addWidget(
            field(
                "Virtual microphone output",
                self.output_combo,
                "Automatic is right for almost everyone. It uses the VocalTranslate virtual microphone.",
            )
        )
        layout.addWidget(monitor_row)
        layout.addWidget(field("Monitor device", self.monitor_combo))
        row = QHBoxLayout()
        self.refresh_button = make_button("Refresh devices", "ghost")
        self.refresh_button.clicked.connect(self.refresh)
        row.addWidget(self.refresh_button)
        row.addStretch(1)
        layout.addLayout(row)
        body.addWidget(card)

        tune_card, tune_layout = make_card()
        tune_layout.addWidget(make_label("Microphone tuning", "h2"))
        tune_row = QHBoxLayout()
        tune_row.setSpacing(14)
        self.gain_spin = QDoubleSpinBox()
        self.gain_spin.setRange(0.5, 6.0)
        self.gain_spin.setSingleStep(0.1)
        self.gain_spin.setValue(float(cfg.data.get("mic_gain", 1.0)))
        self.gain_spin.valueChanged.connect(lambda value: cfg.set("mic_gain", float(value)))
        self.gate_spin = QDoubleSpinBox()
        self.gate_spin.setDecimals(3)
        self.gate_spin.setRange(0.0, 0.05)
        self.gate_spin.setSingleStep(0.001)
        self.gate_spin.setValue(float(cfg.data.get("noise_gate", 0.004)))
        self.gate_spin.valueChanged.connect(lambda value: cfg.set("noise_gate", float(value)))
        tune_row.addWidget(field("Input volume boost", self.gain_spin, "Raise it if your voice is quiet."), 1)
        tune_row.addWidget(field("Noise gate", self.gate_spin, "Raise it if background noise gets translated."), 1)
        tune_layout.addLayout(tune_row)
        body.addWidget(tune_card)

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
            self.refresh_button,
            self.monitor_check,
            self.cable_button,
            self.gain_spin,
        ):
            widget.setEnabled(not locked)
        self.monitor_combo.setEnabled((not locked) and self.monitor_check.isChecked())


CHOICES_ASR = [(label, key) for key, label in ASR_ENGINES.items()]
CHOICES_TRANSLATION = [(label, key) for key, label in TRANSLATION_ENGINES.items()]
CHOICES_SENTENCE = [(label, key) for key, label in SENTENCE_MODELS.items()]
CHOICES_DEVICE = [("Automatic (graphics card if found)", "auto"), ("Processor only", "cpu"), ("Graphics card (CUDA)", "cuda")]
CHOICES_FW = [
    ("Tiny - fastest", "tiny"),
    ("Base - balanced", "base"),
    ("Small - accurate", "small"),
    ("Medium - very accurate, heavy", "medium"),
    ("Large v3 turbo - best, needs a GPU", "large-v3-turbo"),
]


class EnginesPage(QWidget):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        page, body = page_shell(
            "Engines",
            "Pick the building blocks. Every one of them runs on your PC. Changes apply the next time you press Start.",
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(page)

        preset_card, preset_layout = make_card()
        preset_layout.addWidget(make_label("Quick setup", "h2"))
        self.preset = Segmented([(item["label"], key) for key, item in PRESETS.items()], self.current_preset())
        self.preset.changed.connect(self.preset_changed)
        preset_layout.addWidget(self.preset)
        self.preset_note = make_label(PRESETS.get(self.preset.value(), {}).get("note", "Custom mix of engines."), "hint", True)
        preset_layout.addWidget(self.preset_note)
        body.addWidget(preset_card)

        speech_card, speech_layout = make_card()
        speech_layout.addWidget(make_label("Speech recognition", "h2"))
        self.asr_combo = QComboBox()
        fill_choice(self.asr_combo, CHOICES_ASR, cfg.data.get("asr_engine", "sherpa-whisper"))
        speech_layout.addWidget(
            field(
                "Engine",
                self.asr_combo,
                "sherpa-onnx is small and quick. CTranslate2 (faster-whisper) is the most accurate and can use a graphics card. SenseVoice is best for Chinese, Japanese and Korean.",
            )
        )
        self.whisper_combo = QComboBox()
        fill_choice(self.whisper_combo, WHISPER_CHOICES, cfg.data.get("whisper_size", "base"))
        self.whisper_field = field("Model size", self.whisper_combo)
        speech_layout.addWidget(self.whisper_field)
        self.fw_combo = QComboBox()
        fill_choice(self.fw_combo, CHOICES_FW, cfg.data.get("fw_size", "base"))
        self.fw_field = field("Model size", self.fw_combo)
        speech_layout.addWidget(self.fw_field)
        body.addWidget(speech_card)

        translate_card, translate_layout = make_card()
        translate_layout.addWidget(make_label("Translation", "h2"))
        self.translation_combo = QComboBox()
        fill_choice(self.translation_combo, CHOICES_TRANSLATION, cfg.data.get("translation_engine", "argos"))
        translate_layout.addWidget(
            field(
                "Engine",
                self.translation_combo,
                "Argos downloads a tiny model per language pair. NLLB understands 40+ languages with one model and reads more naturally.",
            )
        )
        self.device_combo = QComboBox()
        fill_choice(self.device_combo, CHOICES_DEVICE, cfg.data.get("fw_device", "auto"))
        translate_layout.addWidget(
            field("Run CTranslate2 models on", self.device_combo, "Applies to faster-whisper and NLLB.")
        )
        body.addWidget(translate_card)

        live_card, live_layout = make_card()
        live_layout.addWidget(make_label("Live interpreting", "h2"))
        live_layout.addWidget(make_label("How quickly the translation starts", "muted"))
        self.latency = Segmented([(item["label"], key) for key, item in LATENCY.items()], cfg.data.get("latency", "balanced"))
        self.latency.changed.connect(lambda value: cfg.set("latency", value))
        live_layout.addWidget(self.latency)
        live_layout.addWidget(
            make_label(
                "Fast cuts at the smallest pauses and speaks sooner. Steady waits for longer phrases and sounds smoother.",
                "hint",
                True,
            )
        )
        self.sentence_combo = QComboBox()
        fill_choice(self.sentence_combo, CHOICES_SENTENCE, cfg.data.get("sentence_model", "sat"))
        live_layout.addWidget(
            field(
                "Sentence ending detection",
                self.sentence_combo,
                "A small language model finds where your sentences end, so each one is sent to the voice as soon as it is complete. It downloads once.",
            )
        )
        catch_row, self.catch_switch = switch_row(
            "Catch up when the voice falls behind",
            "Skips the oldest queued sentences instead of speaking ever further behind you.",
            bool(cfg.data.get("catch_up", True)),
        )
        live_layout.addWidget(catch_row)
        fix_row, self.fix_switch = switch_row(
            "Speak the corrected sentence after Detect again or Wrong language",
            None,
            bool(cfg.data.get("speak_corrections", True)),
        )
        live_layout.addWidget(fix_row)
        body.addWidget(live_card)

        gloss_card, gloss_layout = make_card()
        gloss_layout.addWidget(make_label("Word fixes", "h2"))
        gloss_layout.addWidget(
            make_label(
                "Names and terms the recognizer keeps getting wrong. One per line, written as wrong = right. "
                "They are fixed before translation.",
                "hint",
                True,
            )
        )
        self.glossary = QPlainTextEdit()
        self.glossary.setPlaceholderText("cybersec pawner = cybersecpwner")
        self.glossary.setPlainText(str(cfg.data.get("glossary", "")))
        self.glossary.setMinimumHeight(96)
        self.glossary.textChanged.connect(lambda: cfg.set("glossary", self.glossary.toPlainText()))
        gloss_layout.addWidget(self.glossary)
        body.addWidget(gloss_card)
        body.addStretch(1)

        self.asr_combo.currentIndexChanged.connect(lambda i: self.store("asr_engine", self.asr_combo.itemData(i)))
        self.whisper_combo.currentIndexChanged.connect(lambda i: self.store("whisper_size", self.whisper_combo.itemData(i)))
        self.fw_combo.currentIndexChanged.connect(lambda i: self.store("fw_size", self.fw_combo.itemData(i)))
        self.translation_combo.currentIndexChanged.connect(lambda i: self.store("translation_engine", self.translation_combo.itemData(i)))
        self.device_combo.currentIndexChanged.connect(lambda i: self.store("fw_device", self.device_combo.itemData(i)))
        self.sentence_combo.currentIndexChanged.connect(lambda i: self.store("sentence_model", self.sentence_combo.itemData(i)))
        self.catch_switch.toggled.connect(lambda value: cfg.set("catch_up", bool(value)))
        self.fix_switch.toggled.connect(lambda value: cfg.set("speak_corrections", bool(value)))
        self.sync_visibility()

    def current_preset(self):
        data = self.cfg.data
        for key, item in PRESETS.items():
            if all(data.get(name) == value for name, value in item["values"].items()):
                return key
        return ""

    def store(self, key, value):
        self.cfg.set(key, value)
        self.sync_visibility()
        match = self.current_preset()
        if match:
            self.preset.setValue(match)
            self.preset_note.setText(PRESETS[match]["note"])
        else:
            self.preset_note.setText("Custom mix of engines.")

    def sync_visibility(self):
        engine = self.cfg.data.get("asr_engine", "sherpa-whisper")
        self.whisper_field.setVisible(engine == "sherpa-whisper")
        self.fw_field.setVisible(engine == "faster-whisper")

    def preset_changed(self, key):
        apply_preset(self.cfg, key)
        self.preset_note.setText(PRESETS[key]["note"])
        self.reload()

    def reload(self):
        data = self.cfg.data
        pairs = (
            (self.asr_combo, data["asr_engine"]),
            (self.whisper_combo, data["whisper_size"]),
            (self.fw_combo, data["fw_size"]),
            (self.translation_combo, data["translation_engine"]),
        )
        for combo, value in pairs:
            combo.blockSignals(True)
            index = combo.findData(value)
            combo.setCurrentIndex(index if index >= 0 else 0)
            combo.blockSignals(False)
        self.latency.setValue(data["latency"])
        self.sync_visibility()

    def set_locked(self, locked):
        for widget in (
            self.preset,
            self.asr_combo,
            self.whisper_combo,
            self.fw_combo,
            self.translation_combo,
            self.device_combo,
            self.latency,
            self.sentence_combo,
        ):
            widget.setEnabled(not locked)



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
                "The larger recognition and translation models, and the local voices, like extra memory. Online voices need a working internet connection.",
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
        check_row, self.check_box = switch_row(
            "Check for updates when the app starts", None, bool(cfg.data.get("check_updates", True))
        )
        self.check_box.toggled.connect(lambda value: cfg.set("check_updates", bool(value)))
        auto_row, self.auto_box = switch_row(
            "Install new versions automatically when the app starts", None, bool(cfg.data.get("auto_install_updates", False))
        )
        self.auto_box.toggled.connect(lambda value: cfg.set("auto_install_updates", bool(value)))
        updates_layout.addWidget(check_row)
        updates_layout.addWidget(auto_row)

        self.upcoming_title = make_label("Coming up", "h2")
        self.upcoming_label = make_label("", "muted", True)
        self.upcoming_title.hide()
        self.upcoming_label.hide()
        updates_layout.addWidget(self.upcoming_title)
        updates_layout.addWidget(self.upcoming_label)
        body.addWidget(updates)

        keys, keys_layout = make_card()
        keys_layout.addWidget(make_label("Global shortcuts", "h2"))
        keys_row, self.keys_switch = switch_row(
            "Enable shortcuts that work in any app",
            "Needs the pynput package. Applies the next time you press Start.",
            bool(cfg.data["hotkeys"].get("enabled", False)),
        )
        self.keys_switch.toggled.connect(lambda value: cfg.set_in("hotkeys", "enabled", bool(value)))
        keys_layout.addWidget(keys_row)
        for title, name in (
            ("Push to talk (hold)", "ptt"),
            ("Mute or unmute microphone", "mute"),
            ("Stop speaking right now", "stop_speech"),
        ):
            row = QHBoxLayout()
            row.setSpacing(12)
            row.addWidget(make_label(title), 1)
            capture = KeyCapture(cfg.data["hotkeys"].get(name, ""))
            capture.changed.connect(lambda value, key=name: cfg.set_in("hotkeys", key, value))
            row.addWidget(capture)
            keys_layout.addLayout(row)
        body.addWidget(keys)

        general, general_layout = make_card()
        motion_row, self.motion_box = switch_row(
            "Reduce motion", "Turns off the moving background and hover effects.", bool(cfg.data.get("reduce_motion", False))
        )
        self.motion_box.toggled.connect(self.motion_changed)
        general_layout.addWidget(motion_row)
        general_layout.addWidget(make_label("General", "h2"))
        if startup.supported():
            startup_row, self.startup_box = switch_row("Launch VocalTranslate when Windows starts", None, startup.is_enabled())
            self.startup_box.toggled.connect(lambda value: startup.set_enabled(bool(value)))
            general_layout.addWidget(startup_row)
        backup = QHBoxLayout()
        backup.setSpacing(10)
        self.export_button = make_button("Export settings", "ghost")
        self.export_button.clicked.connect(self.export_settings)
        self.import_button = make_button("Import settings", "ghost")
        self.import_button.clicked.connect(self.import_settings)
        backup.addWidget(self.export_button)
        backup.addWidget(self.import_button)
        backup.addStretch(1)
        general_layout.addLayout(backup)
        general_layout.addWidget(
            make_label("Exports leave your API keys out. Importing keeps the keys you already saved and needs a restart.", "hint", True)
        )
        self.folder_button = make_button("Open data folder", "ghost")
        self.folder_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir()))))
        general_layout.addWidget(self.folder_button, 0, Qt.AlignmentFlag.AlignLeft)
        general_layout.addWidget(
            make_label("Models, settings and downloads live in that folder, next to the app.", "hint", True)
        )
        body.addWidget(general)
        body.addStretch(1)

    def motion_changed(self, value):
        self.cfg.set("reduce_motion", bool(value))
        fx.set_reduced(bool(value))

    def export_settings(self):
        path, chosen = QFileDialog.getSaveFileName(self, "Export settings", "vocaltranslate-settings.json", "JSON (*.json)")
        if not path:
            return
        data = copy.deepcopy(self.cfg.data)
        for section in data.values():
            if isinstance(section, dict) and "api_key" in section:
                section["api_key"] = ""
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2)
        except Exception as exc:
            QMessageBox.warning(self, APP_NAME, "Could not save the file: %s" % exc)
            return
        QMessageBox.information(self, APP_NAME, "Settings exported. Your API keys were left out on purpose.")

    def import_settings(self):
        path, chosen = QFileDialog.getOpenFileName(self, "Import settings", "", "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ValueError("This file is not a settings file.")
        except Exception as exc:
            QMessageBox.warning(self, APP_NAME, "Could not read the file: %s" % exc)
            return
        merged = merge(DEFAULTS, loaded)
        for name, section in merged.items():
            if isinstance(section, dict) and "api_key" in section and not section["api_key"]:
                section["api_key"] = self.cfg.data.get(name, {}).get("api_key", "")
        merged["tutorial_done"] = True
        self.cfg.data = merged
        self.cfg.save()
        QMessageBox.information(self, APP_NAME, "Settings imported. Restart VocalTranslate to apply them everywhere.")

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
                "Speech recognition, language detection, sentence splitting and translation all run on your computer. Only the voice "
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
