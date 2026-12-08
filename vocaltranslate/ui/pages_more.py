import sys

from .. import capture, catalog
from ..audio import cable_needed, list_devices
from ..languages import LANGUAGES, SOURCE_LANGUAGES, language_name, source_names
from ..qt import (
    QComboBox,
    QDesktopServices,
    QHBoxLayout,
    QLineEdit,
    QUrl,
    QVBoxLayout,
    QWidget,
    Qt,
    Signal,
)
from ..tts.local import CATALOG as PIPER
from .anim import Segmented
from .dialogs import KeyCapture, VoicePicker
from .pages import bind_line, page_shell
from .widgets import Task, field, make_button, make_card, make_label, repolish, secret_field, switch_row


def language_combo(include_auto, languages, current):
    combo = QComboBox()
    if include_auto:
        combo.addItem("Auto-detect", "auto")
    for name, code in languages:
        combo.addItem(name, code)
    index = combo.findData(current)
    combo.setCurrentIndex(index if index >= 0 else 0)
    return combo


class ListenPage(QWidget):
    enabledChanged = Signal(bool)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        settings = cfg.data["speaker"]
        page, body = page_shell(
            "Listen",
            "Second speaker input. Capture another person's voice from Discord, a call or a video, translate it into your language and hear it in your headphones.",
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(page)

        card, layout = make_card()
        row, self.enable_switch = switch_row(
            "Translate what other people say",
            "Runs next to your own microphone. Press Start on the Live page to begin.",
            bool(settings.get("enabled", False)),
        )
        self.enable_switch.toggled.connect(self.enable_changed)
        layout.addWidget(row)
        body.addWidget(card)

        source_card, source_layout = make_card()
        source_layout.addWidget(make_label("Where their voice comes from", "h2"))
        self.source_combo = QComboBox()
        source_layout.addWidget(field("Audio source", self.source_combo))
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.refresh_button = make_button("Refresh list", "ghost")
        self.refresh_button.clicked.connect(self.refresh)
        buttons.addWidget(self.refresh_button)
        if sys.platform == "win32":
            self.settings_button = make_button("Open Windows app volume settings", "ghost")
            self.settings_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("ms-settings:apps-volume")))
            buttons.addWidget(self.settings_button)
        buttons.addStretch(1)
        source_layout.addLayout(buttons)
        self.source_hint = make_label("", "hint", True)
        source_layout.addWidget(self.source_hint)
        body.addWidget(source_card)

        language_card, language_layout = make_card()
        language_layout.addWidget(make_label("Languages", "h2"))
        pair = QHBoxLayout()
        pair.setSpacing(14)
        self.their_combo = language_combo(True, [(name, SOURCE_LANGUAGES[name]) for name in source_names()], settings.get("source_language", "auto"))
        self.mine_combo = language_combo(False, list(LANGUAGES.items()), settings.get("target_language", "en"))
        pair.addWidget(field("They speak", self.their_combo), 1)
        pair.addWidget(field("I want to read and hear", self.mine_combo), 1)
        language_layout.addLayout(pair)
        body.addWidget(language_card)

        output_card, output_layout = make_card()
        output_layout.addWidget(make_label("What happens with it", "h2"))
        speak_row, self.speak_switch = switch_row(
            "Speak the translation in my headphones",
            "With this off you only get subtitles. It uses the voice from the Voices page.",
            bool(settings.get("speak", True)),
        )
        output_layout.addWidget(speak_row)
        self.output_combo = QComboBox()
        output_layout.addWidget(field("Play it on", self.output_combo))
        overlay_row, self.overlay_switch = switch_row(
            "Show their translation on the subtitle overlay", None, bool(settings.get("overlay", True))
        )
        output_layout.addWidget(overlay_row)
        body.addWidget(output_card)

        help_card, help_layout = make_card()
        help_layout.addWidget(make_label("How to capture Discord or any other app", "h2"))
        steps = [
            "Windows with the pyaudiowpatch package: pick Everything you hear. It captures the sound of the output device you choose, so Discord, a browser and games are all included. Use headphones so the translated voice is not captured again.",
            "Windows without it: open the app volume settings above and send the app, for example Discord, to a second audio device or cable. Then pick that device's input here.",
            "Linux: pick a Monitor of entry. It listens to what an output plays. Use pavucontrol to move one app to a chosen output.",
            "macOS: route the app through BlackHole or a similar loopback device, then pick it here.",
        ]
        for step in steps:
            help_layout.addWidget(make_label(step, "hint", True))
        body.addWidget(help_card)
        body.addStretch(1)

        self.refresh()
        self.source_combo.currentIndexChanged.connect(lambda i: cfg.set_in("speaker", "device", self.source_combo.itemData(i) or ""))
        self.their_combo.currentIndexChanged.connect(lambda i: cfg.set_in("speaker", "source_language", self.their_combo.itemData(i)))
        self.mine_combo.currentIndexChanged.connect(lambda i: cfg.set_in("speaker", "target_language", self.mine_combo.itemData(i)))
        self.speak_switch.toggled.connect(self.speak_changed)
        self.output_combo.currentIndexChanged.connect(lambda i: cfg.set_in("speaker", "output_device", self.output_combo.itemData(i)))
        self.overlay_switch.toggled.connect(lambda value: cfg.set_in("speaker", "overlay", bool(value)))
        self.speak_changed(self.speak_switch.isChecked())

    def enable_changed(self, value):
        self.cfg.set_in("speaker", "enabled", bool(value))
        self.enabledChanged.emit(bool(value))

    def speak_changed(self, value):
        self.cfg.set_in("speaker", "speak", bool(value))
        self.output_combo.setEnabled(bool(value))

    def refresh(self):
        current = self.cfg.data["speaker"].get("device", "")
        self.source_combo.blockSignals(True)
        self.source_combo.clear()
        self.source_combo.addItem("Choose a source ...", "")
        found = capture.sources()
        for label, spec in found:
            self.source_combo.addItem(label, spec)
        index = self.source_combo.findData(current)
        self.source_combo.setCurrentIndex(index if index >= 0 else 0)
        self.source_combo.blockSignals(False)
        has_loopback = any(spec.startswith(capture.LOOP) for label, spec in found)
        if sys.platform == "win32" and not has_loopback:
            self.source_hint.setText(
                "Capturing everything you hear needs the pyaudiowpatch package. Without it you can still pick a device such as Stereo Mix or a cable output."
            )
        else:
            self.source_hint.setText("Pick the source that carries the other person's voice.")
        outputs = list_devices("output")
        self.output_combo.blockSignals(True)
        self.output_combo.clear()
        self.output_combo.addItem("System default output", "default")
        for name in outputs:
            self.output_combo.addItem(name, name)
        index = self.output_combo.findData(self.cfg.data["speaker"].get("output_device", "default"))
        self.output_combo.setCurrentIndex(index if index >= 0 else 0)
        self.output_combo.blockSignals(False)

    def set_locked(self, locked):
        for widget in (self.enable_switch, self.source_combo, self.refresh_button, self.their_combo, self.mine_combo, self.speak_switch):
            widget.setEnabled(not locked)
        self.output_combo.setEnabled((not locked) and self.speak_switch.isChecked())


class ChangerPage(QWidget):
    modeChanged = Signal(str)
    triggerChanged = Signal(str)
    startRequested = Signal()
    pttChanged = Signal(bool)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.run_mode = "idle"
        page, body = page_shell(
            "Voice changer",
            "Everything for the voice changer is on this page. Set it up, press Start, hold your key and speak. Let go and your chosen voice says it right away.",
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(page)

        run_card, run_layout = make_card(True)
        top = QHBoxLayout()
        top.setSpacing(16)
        texts = QVBoxLayout()
        texts.setSpacing(4)
        self.status_title = make_label("Ready when you are", "h2")
        self.status_text = make_label("", "muted", True)
        texts.addWidget(self.status_title)
        texts.addWidget(self.status_text)
        top.addLayout(texts, 1)
        self.start_button = make_button("Start voice changer", "primary")
        self.start_button.setMinimumHeight(46)
        self.start_button.setMinimumWidth(200)
        self.start_button.clicked.connect(self.startRequested.emit)
        top.addWidget(self.start_button, 0, Qt.AlignmentFlag.AlignVCenter)
        run_layout.addLayout(top)
        self.talk_button = make_button("Hold to talk", "secondary")
        self.talk_button.setMinimumHeight(64)
        self.talk_button.pressed.connect(lambda: self.pttChanged.emit(True))
        self.talk_button.released.connect(lambda: self.pttChanged.emit(False))
        run_layout.addWidget(self.talk_button)
        self.heard = make_label("", "partial", True)
        run_layout.addWidget(self.heard)
        self.mic_hint = make_label("", "hint", True)
        run_layout.addWidget(self.mic_hint)
        self.mode_note = make_label("", "hint", True)
        run_layout.addWidget(self.mode_note)
        body.addWidget(run_card)

        fish_card, fish_layout = make_card()
        fish_layout.addWidget(make_label("Fish Audio", "h2"))
        key_row, key_edit = secret_field("API key")
        bind_line(key_edit, cfg, "fish", "api_key")
        fish_layout.addWidget(key_row)
        voice_row = QHBoxLayout()
        voice_row.setSpacing(10)
        self.voice_id = QLineEdit()
        self.voice_id.setPlaceholderText("Voice ID (client ID), or empty for the default voice")
        self.voice_id.setText(str(cfg.data["changer"].get("voice_id", "")))
        self.voice_id.textChanged.connect(lambda value: cfg.set_in("changer", "voice_id", value.strip(), save=False))
        self.voice_id.editingFinished.connect(cfg.save)
        self.find_button = make_button("Find voice", "secondary")
        self.find_button.clicked.connect(self.find_voice)
        voice_row.addWidget(self.voice_id, 1)
        voice_row.addWidget(self.find_button)
        fish_layout.addWidget(make_label("Voice", "muted"))
        fish_layout.addLayout(voice_row)
        self.voice_title = make_label(str(cfg.data["changer"].get("voice_title", "")), "hint")
        fish_layout.addWidget(self.voice_title)
        fish_layout.addWidget(
            make_label("The voice changer always uses Fish Audio. Everything here is saved in config.json next to the app.", "hint", True)
        )
        body.addWidget(fish_card)

        input_card, input_layout = make_card()
        input_layout.addWidget(make_label("Your speech", "h2"))
        self.language = language_combo(
            True, [(name, SOURCE_LANGUAGES[name]) for name in source_names()], cfg.data["changer"].get("language", "auto")
        )
        self.language.currentIndexChanged.connect(self.language_changed)
        input_layout.addWidget(field("Language I speak", self.language, "Auto-detect works, or pick it to be sure."))
        input_layout.addWidget(make_label("When should it speak?", "muted"))
        self.trigger = Segmented([("Auto detect my voice", "auto"), ("Push to talk", "ptt")], cfg.data.get("trigger", "auto"))
        self.trigger.changed.connect(self.trigger_changed)
        input_layout.addWidget(self.trigger)
        self.key_holder = QWidget()
        key_line = QHBoxLayout(self.key_holder)
        key_line.setContentsMargins(0, 0, 0, 0)
        key_line.setSpacing(12)
        key_line.addWidget(make_label("Push to talk key"), 1)
        self.key = KeyCapture(cfg.data["hotkeys"].get("ptt", ""))
        self.key.changed.connect(lambda value: cfg.set_in("hotkeys", "ptt", value))
        key_line.addWidget(self.key)
        input_layout.addWidget(self.key_holder)
        self.key_hint = make_label(
            "Hold the key and speak. When you let go, the whole sentence is spoken at once. The key works in any app while VocalTranslate runs (needs the pynput package), "
            "or while this window is focused without it. The Hold to talk button above always works.",
            "hint",
            True,
        )
        input_layout.addWidget(self.key_hint)
        body.addWidget(input_card)

        output_card, output_layout = make_card()
        output_layout.addWidget(make_label("Where the voice goes", "h2"))
        monitor_row, self.monitor_switch = switch_row(
            "Also play it in my headphones",
            "Lets you hear the changed voice yourself. The virtual microphone always gets it.",
            bool(cfg.data.get("monitor", False)),
        )
        self.monitor_switch.toggled.connect(lambda value: cfg.set("monitor", bool(value)))
        output_layout.addWidget(monitor_row)
        output_layout.addWidget(
            make_label(
                "In Discord, a game or a call, choose the virtual microphone (shown above once you press Start) as your microphone. The Audio page can install the cable driver.",
                "hint",
                True,
            )
        )
        body.addWidget(output_card)
        body.addStretch(1)
        self.sync()

    def mode_active(self):
        return self.cfg.data.get("mode") == "changer"

    def reload_mode(self):
        self.sync()

    def language_changed(self, index):
        self.cfg.set_in("changer", "language", self.language.itemData(index))

    def trigger_changed(self, value):
        self.cfg.set("trigger", value)
        self.triggerChanged.emit(value)
        self.sync()

    def sync(self):
        ptt = self.cfg.data.get("trigger", "auto") == "ptt"
        self.key_holder.setVisible(ptt)
        self.key_hint.setVisible(ptt)
        self.talk_button.setVisible(ptt)
        self.talk_button.setEnabled(ptt and self.run_mode == "running")
        texts = {"idle": "Start voice changer", "starting": "Cancel", "running": "Stop", "stopping": "Stopping ..."}
        self.start_button.setText(texts.get(self.run_mode, "Start voice changer"))
        self.start_button.setEnabled(self.run_mode != "stopping")
        if self.run_mode == "running":
            self.status_title.setText("Voice changer is live")
            self.status_text.setText(
                "Hold your key and speak, then let go to hear the new voice." if ptt else "Just talk. Each sentence is spoken in the new voice."
            )
        elif self.run_mode == "starting":
            self.status_title.setText("Starting ...")
            self.status_text.setText("Loading the listening model and connecting to Fish Audio.")
        elif self.run_mode == "stopping":
            self.status_title.setText("Stopping ...")
            self.status_text.setText("")
        else:
            self.status_title.setText("Ready when you are")
            self.status_text.setText("Add your Fish Audio key below, pick a voice and press Start. Nothing else is needed.")
        if self.mode_active() or self.run_mode != "idle":
            self.mode_note.setText("")
        else:
            self.mode_note.setText("Pressing Start here switches the app to voice changer mode. You can switch back on the Live page.")

    def set_run_mode(self, mode):
        self.run_mode = mode
        if mode == "idle":
            self.talk_button.setText("Hold to talk")
        self.sync()

    def set_ptt_down(self, down):
        self.talk_button.setText("Listening ... let go to speak" if down else "Hold to talk")
        if down:
            self.heard.setText("")

    def set_hint(self, text):
        self.mic_hint.setText(text)

    def record(self, data):
        if data.get("channel", "mic") != "mic" or not self.mode_active():
            return
        text = data.get("text") or ""
        if text and data.get("state") in ("translating", "waiting", "speaking", "done"):
            self.heard.setText("You said: %s" % text)

    def find_voice(self):
        dialog = VoicePicker(self, self.cfg, "")
        if dialog.exec() and dialog.chosen:
            voice_id, title = dialog.chosen
            self.voice_id.setText(voice_id)
            self.voice_title.setText(title)
            self.cfg.set_in("changer", "voice_title", title, save=False)
            self.cfg.save()

    def set_locked(self, locked):
        for widget in (self.trigger, self.language, self.monitor_switch, self.key):
            widget.setEnabled(not locked)


class ItemRow(QWidget):
    installRequested = Signal(str)
    removeRequested = Signal(str)

    def __init__(self, item):
        super().__init__()
        self.item = item
        self.running = False
        self.busy = False
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 4, 0, 4)
        row.setSpacing(12)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(make_label("%s   %s" % (item.title, item.size)))
        texts.addWidget(make_label(item.note, "hint", True))
        row.addLayout(texts, 1)
        self.pill = make_label("", "pill")
        row.addWidget(self.pill, 0, Qt.AlignmentFlag.AlignVCenter)
        self.install_button = make_button("Download", "secondary")
        self.install_button.clicked.connect(lambda: self.installRequested.emit(item.key))
        self.remove_button = make_button("Remove", "ghost")
        self.remove_button.clicked.connect(lambda: self.removeRequested.emit(item.key))
        row.addWidget(self.install_button)
        row.addWidget(self.remove_button)
        self.refresh()

    def refresh(self):
        try:
            present = bool(self.item.installed())
        except Exception:
            present = False
        self.present = present
        self.pill.setText("Installed" if present else "Not installed")
        self.pill.setProperty("tone", "good" if present else "ok")
        repolish(self.pill)
        self.apply()

    def apply(self):
        self.install_button.setVisible(not self.present)
        self.remove_button.setVisible(self.present and self.item.remove is not None)
        self.install_button.setEnabled(not self.busy)
        self.remove_button.setEnabled(not self.busy and not self.running)

    def set_busy(self, busy):
        self.busy = busy
        self.apply()

    def set_running(self, running):
        self.running = running
        self.apply()


class DownloadsPage(QWidget):
    installed = Signal(str)
    progress = Signal(str)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.rows = {}
        self.tasks = set()
        self.running = False
        page, body = page_shell(
            "Downloads",
            "Everything here is optional. Download only the engines and languages you want to use. Nothing is downloaded on its own.",
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(page)

        status_card, status_layout = make_card()
        self.status = make_label("Pick what you need below.", "status", True)
        status_layout.addWidget(self.status)
        body.addWidget(status_card)
        self.progress.connect(self.status.setText)

        groups = {}
        order = []
        for item in catalog.all_items():
            if item.key.startswith("piper:"):
                continue
            if item.group not in groups:
                groups[item.group] = []
                order.append(item.group)
            groups[item.group].append(item)
        if cable_needed():
            cable = catalog.get("cable")
            groups.setdefault(cable.group, []).append(cable)
            if cable.group not in order:
                order.append(cable.group)
        for group in order:
            card, layout = make_card()
            layout.addWidget(make_label(group, "h2"))
            for item in groups[group]:
                row = ItemRow(item)
                row.installRequested.connect(self.install)
                row.removeRequested.connect(self.remove)
                layout.addWidget(row)
                self.rows[item.key] = row
            body.addWidget(card)

        argos_card, argos_layout = make_card()
        argos_layout.addWidget(make_label("Argos translation packs", "h2"))
        argos_layout.addWidget(
            make_label(
                "One small pack per language pair, only needed when the Argos engine is selected. English is the hub, so English to your language plus your language to English covers most uses.",
                "hint",
                True,
            )
        )
        pair = QHBoxLayout()
        pair.setSpacing(12)
        everything = [("English", "en")] + [(name, code) for name, code in LANGUAGES.items() if code != "en"]
        self.from_combo = language_combo(False, everything, "en")
        self.to_combo = language_combo(False, everything, self.cfg.data.get("target_language", "en") if self.cfg.data.get("target_language") != "en" else "de")
        self.pack_button = make_button("Download pack", "secondary")
        self.pack_button.clicked.connect(self.install_pack)
        pair.addWidget(field("From", self.from_combo), 1)
        pair.addWidget(field("To", self.to_combo), 1)
        pair.addWidget(self.pack_button, 0, Qt.AlignmentFlag.AlignBottom)
        argos_layout.addLayout(pair)
        self.pack_list = QVBoxLayout()
        self.pack_list.setSpacing(6)
        argos_layout.addLayout(self.pack_list)
        body.addWidget(argos_card)

        piper_card, piper_layout = make_card()
        piper_layout.addWidget(make_label("Offline voices (Piper)", "h2"))
        piper_layout.addWidget(
            make_label("Voices that speak without internet or an account. Used when you pick the Local voice provider.", "hint", True)
        )
        voice_row = QHBoxLayout()
        voice_row.setSpacing(12)
        self.voice_combo = language_combo(False, [(language_name(code), code) for code in sorted(PIPER, key=language_name)], "en")
        self.voice_button = make_button("Download voice", "secondary")
        self.voice_button.clicked.connect(self.install_voice)
        voice_row.addWidget(field("Language", self.voice_combo), 1)
        voice_row.addWidget(self.voice_button, 0, Qt.AlignmentFlag.AlignBottom)
        piper_layout.addLayout(voice_row)
        self.voice_list = QVBoxLayout()
        self.voice_list.setSpacing(6)
        piper_layout.addLayout(self.voice_list)
        body.addWidget(piper_card)
        body.addStretch(1)
        self.reload_lists()

    def showEvent(self, event):
        self.refresh()
        super().showEvent(event)

    def refresh(self):
        for row in self.rows.values():
            row.refresh()
        self.reload_lists()

    def clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def reload_lists(self):
        self.clear_layout(self.pack_list)
        packs = sorted(catalog.argos_installed())
        if not packs:
            self.pack_list.addWidget(make_label("No packs installed.", "hint"))
        for source, target in packs:
            holder = QWidget()
            line = QHBoxLayout(holder)
            line.setContentsMargins(0, 0, 0, 0)
            line.addWidget(make_label("%s to %s" % (language_name(source), language_name(target))), 1)
            remove = make_button("Remove", "ghost")
            remove.setEnabled(not self.running)
            remove.clicked.connect(lambda checked=False, key="argos:%s:%s" % (source, target): self.remove(key))
            line.addWidget(remove)
            self.pack_list.addWidget(holder)
        self.clear_layout(self.voice_list)
        have = [code for code in sorted(PIPER, key=language_name) if catalog.get("piper:" + code).installed()]
        if not have:
            self.voice_list.addWidget(make_label("No offline voices installed.", "hint"))
        for code in have:
            holder = QWidget()
            line = QHBoxLayout(holder)
            line.setContentsMargins(0, 0, 0, 0)
            line.addWidget(make_label(language_name(code)), 1)
            remove = make_button("Remove", "ghost")
            remove.setEnabled(not self.running)
            remove.clicked.connect(lambda checked=False, key="piper:" + code: self.remove(key))
            line.addWidget(remove)
            self.voice_list.addWidget(holder)

    def install_pack(self):
        source = self.from_combo.currentData()
        target = self.to_combo.currentData()
        if source == target:
            self.status.setText("Pick two different languages.")
            return
        self.install("argos:%s:%s" % (source, target))

    def install_voice(self):
        self.install("piper:" + self.voice_combo.currentData())

    def set_busy(self, busy):
        for row in self.rows.values():
            row.set_busy(busy)
        self.pack_button.setEnabled(not busy)
        self.voice_button.setEnabled(not busy)

    def install(self, key):
        item = catalog.get(key)
        if item is None:
            return
        self.set_busy(True)
        self.progress.emit("Starting %s ..." % item.title)
        task = Task(catalog.install, key, self.progress.emit)
        self.tasks.add(task)
        task.done.connect(lambda result, error, value=task, name=key: self.install_done(value, name, result, error))
        task.start()

    def install_done(self, task, key, result, error):
        self.tasks.discard(task)
        self.set_busy(False)
        if error is not None:
            self.status.setText("That did not work: %s" % error)
        else:
            self.status.setText("%s is ready." % result)
            self.installed.emit(key)
        self.refresh()

    def remove(self, key):
        item = catalog.get(key)
        if item is None or item.remove is None:
            return
        self.set_busy(True)
        task = Task(item.remove)
        self.tasks.add(task)
        task.done.connect(lambda result, error, value=task: self.remove_done(value, item, error))
        task.start()

    def remove_done(self, task, item, error):
        self.tasks.discard(task)
        self.set_busy(False)
        if error is not None:
            self.status.setText("Could not remove it: %s" % error)
        else:
            self.status.setText("%s was removed." % item.title)
        self.refresh()

    def set_running(self, running):
        self.running = running
        for row in self.rows.values():
            row.set_running(running)
        self.reload_lists()
