import sys

from .. import catalog, deps, hotkeys, updater
from ..audio import cable_needed, find_cable
from ..cable import install_cable
from ..engine import Engine
from ..paths import assets_dir
from ..qt import (
    QApplication,
    QDesktopServices,
    QEasingCurve,
    QFrame,
    QHBoxLayout,
    QIcon,
    QKeySequence,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPixmap,
    QPropertyAnimation,
    QRect,
    QShortcut,
    QTimer,
    QUrl,
    QVBoxLayout,
    QWidget,
    Qt,
    Signal,
)
from ..version import APP_NAME, RELEASES_URL, __version__
from .anim import FadeStack, fade_in
from .fx import Aurora, NavButton, style_window
from .deps_dialog import DepsDialog
from .dialogs import DownloadDialog
from .home import HomePage
from .overlay import Overlay
from .palette import PaletteDialog
from .pages import AboutPage, AudioPage, EnginesPage, LivePage, SystemPage, VoicePage
from .pages_more import ChangerPage, DownloadsPage, ListenPage
from .tutorial import TutorialDialog
from .widgets import Task, make_button, make_label

NAV = [
    ("HOME", None),
    ("Home", "home"),
    ("TRANSLATE", None),
    ("Live", "live"),
    ("Listen", "listen"),
    ("Voice changer", "changer"),
    ("SET UP", None),
    ("Voices", "voices"),
    ("Engines", "engines"),
    ("Downloads", "downloads"),
    ("Audio", "audio"),
    ("APP", None),
    ("System", "system"),
    ("About", "about"),
]


class MainWindow(QMainWindow):
    updateProgress = Signal(str)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.engine = Engine(cfg)
        self.tasks = set()
        self.release = None
        self.installing = False
        self.nav_buttons = {}
        self.index = {}
        self.prompted = set()
        self.overlay_seen = set()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(assets_dir() / "icon.png")))
        self.resize(1160, 800)
        self.setMinimumSize(980, 720)

        root = Aurora()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.build_sidebar())

        column = QVBoxLayout()
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.banner_holder = self.build_banner()
        column.addWidget(self.banner_holder)
        self.stack = FadeStack()
        column.addWidget(self.stack, 1)
        layout.addLayout(column, 1)

        self.home = HomePage(cfg)
        self.live = LivePage(cfg)
        self.listen = ListenPage(cfg)
        self.changer = ChangerPage(cfg)
        self.voice = VoicePage(cfg)
        self.engines = EnginesPage(cfg)
        self.downloads = DownloadsPage(cfg)
        self.audio = AudioPage(cfg)
        self.system = SystemPage(cfg)
        self.about = AboutPage()
        pages = {
            "home": self.home,
            "live": self.live,
            "listen": self.listen,
            "changer": self.changer,
            "voices": self.voice,
            "engines": self.engines,
            "downloads": self.downloads,
            "audio": self.audio,
            "system": self.system,
            "about": self.about,
        }
        for key in self.nav_buttons:
            self.index[key] = self.stack.count()
            self.stack.addWidget(pages[key])
        self.stack.setCurrentIndex(0)
        self.nav_buttons["home"].setChecked(True)
        QTimer.singleShot(0, self.place_indicator)

        self.overlay = Overlay()
        self.overlay.saved = tuple(int(value) for value in cfg.data.get("overlay_pos", [0, 0])[:2]) if len(cfg.data.get("overlay_pos", [])) >= 2 else (0, 0)
        self.overlay.set_enabled(bool(cfg.data.get("overlay", False)))
        self.overlay.moved.connect(self.overlay_moved)

        self.home.toggleRequested.connect(self.toggle)
        self.home.navigate.connect(self.show_page)
        self.home.depsRequested.connect(self.open_deps)
        self.home.tutorialRequested.connect(lambda: self.open_tutorial(0))
        self.home.searchRequested.connect(self.open_palette)
        self.engine.entryChanged.connect(self.home.record)
        self.downloads.installed.connect(self.home.refresh)
        self.live.toggleRequested.connect(self.toggle)
        QShortcut(QKeySequence("Ctrl+K"), self).activated.connect(self.open_palette)
        QShortcut(QKeySequence("F1"), self).activated.connect(lambda: self.open_tutorial(0))
        self.tour = None
        self.live.stopSpeechRequested.connect(self.engine.stop_speech)
        self.live.muteRequested.connect(self.engine.toggle_mute)
        self.live.pttChanged.connect(self.engine.set_ptt)
        self.live.redetectRequested.connect(self.engine.redetect)
        self.live.languageChosen.connect(self.engine.set_language)
        self.live.replayRequested.connect(self.engine.replay)
        self.live.overlayToggled.connect(self.overlay.set_enabled)
        self.live.modeChanged.connect(lambda value: self.changer.reload_mode())
        self.changer.modeChanged.connect(lambda value: self.live.reload_mode())
        self.changer.triggerChanged.connect(self.live.set_trigger)
        self.listen.enabledChanged.connect(self.live.set_speaker_visible)
        self.downloads.installed.connect(self.engine.retry_missing)
        self.engine.statusChanged.connect(self.live.set_status)
        self.engine.hintReady.connect(self.live.set_hint)
        self.engine.hintReady.connect(self.changer.set_hint)
        self.changer.startRequested.connect(self.start_changer)
        self.changer.pttChanged.connect(self.engine.set_ptt)
        self.engine.pttChanged.connect(self.changer.set_ptt_down)
        self.engine.entryChanged.connect(self.changer.record)
        self.engine.stageChanged.connect(self.live.set_stage)
        self.engine.partialChanged.connect(self.live.set_partial)
        self.engine.lagChanged.connect(self.live.set_lag)
        self.engine.languageChanged.connect(self.live.set_detected)
        self.engine.engineInfo.connect(self.live.set_engine_info)
        self.engine.levelChanged.connect(self.live.set_level)
        self.engine.entryChanged.connect(self.live.upsert)
        self.engine.entryChanged.connect(self.overlay_entry)
        self.engine.runningChanged.connect(self.running_changed)
        self.engine.errorRaised.connect(self.error_raised)
        self.engine.missingModel.connect(self.missing_model)
        self.engine.muteChanged.connect(self.live.set_muted)
        self.engine.pttChanged.connect(self.live.set_ptt_down)
        self.audio.cableInstallRequested.connect(self.install_cable_clicked)
        self.system.checkRequested.connect(lambda: self.check_updates(True))
        self.system.installRequested.connect(self.install_update)
        self.updateProgress.connect(self.update_progress)

        self.update_timer = QTimer(self)
        self.update_timer.setInterval(6 * 60 * 60 * 1000)
        self.update_timer.timeout.connect(self.periodic_check)
        self.update_timer.start()
        if cfg.data.get("check_updates", True):
            QTimer.singleShot(2500, lambda: self.check_updates(False))
        if not cfg.data.get("tutorial_done", False):
            QTimer.singleShot(2600, lambda: self.open_tutorial(0))

    def build_sidebar(self):
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(232)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(16, 22, 16, 18)
        layout.setSpacing(4)
        brand = QHBoxLayout()
        brand.setSpacing(10)
        icon = QLabel()
        pixmap = QPixmap(str(assets_dir() / "logo.png"))
        icon.setPixmap(pixmap.scaled(38, 38, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        brand.addWidget(icon)
        brand.addWidget(make_label(APP_NAME, "brand"), 1)
        layout.addLayout(brand)
        layout.addSpacing(8)
        for label, key in NAV:
            if key is None:
                layout.addWidget(make_label(label, "section"))
                continue
            button = NavButton(label, key)
            button.clicked.connect(lambda checked=False, value=key: self.show_page(value))
            layout.addWidget(button)
            self.nav_buttons[key] = button
        layout.addStretch(1)
        tools = QHBoxLayout()
        tools.setSpacing(8)
        search = make_button("Search", "ghost")
        search.setToolTip("Quick search (Ctrl+K)")
        search.clicked.connect(self.open_palette)
        guide = make_button("Tour", "ghost")
        guide.setToolTip("Guided tour (F1)")
        guide.clicked.connect(lambda: self.open_tutorial(0))
        tools.addWidget(search, 1)
        tools.addWidget(guide, 1)
        layout.addLayout(tools)
        layout.addSpacing(6)
        layout.addWidget(make_label("Version %s" % __version__, "version"))
        self.indicator = QFrame(side)
        self.indicator.setObjectName("indicator")
        self.indicator.setGeometry(0, 0, 4, 24)
        self.indicator.hide()
        self.indicator_animation = QPropertyAnimation(self.indicator, b"geometry", self)
        self.indicator_animation.setDuration(260)
        self.indicator_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        return side

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, "chrome_done", False):
            self.chrome_done = True
            style_window(self)

    def play_intro(self):
        for position, button in enumerate(self.nav_buttons.values()):
            fade_in(button, 320, 90 + position * 45)

    def current_key(self):
        position = self.stack.currentIndex()
        for key, value in self.index.items():
            if value == position:
                return key
        return "home"

    def indicator_rect(self, key):
        button = self.nav_buttons[key]
        height = 24
        return QRect(0, button.y() + (button.height() - height) // 2, 4, height)

    def place_indicator(self):
        self.indicator.setGeometry(self.indicator_rect(self.current_key()))
        self.indicator.show()
        self.indicator.raise_()

    def build_banner(self):
        holder = QWidget()
        outer = QVBoxLayout(holder)
        outer.setContentsMargins(32, 18, 32, 0)
        frame = QFrame()
        frame.setObjectName("banner")
        row = QHBoxLayout(frame)
        row.setContentsMargins(18, 12, 14, 12)
        row.setSpacing(10)
        self.banner_label = make_label("", None, True)
        row.addWidget(self.banner_label, 1)
        self.banner_update = make_button("Update now", "ghost")
        self.banner_update.clicked.connect(self.install_update)
        self.banner_notes = make_button("What is new", "ghost")
        self.banner_notes.clicked.connect(self.open_notes)
        self.banner_close = make_button("Later", "ghost")
        self.banner_close.clicked.connect(holder.hide)
        row.addWidget(self.banner_update)
        row.addWidget(self.banner_notes)
        row.addWidget(self.banner_close)
        outer.addWidget(frame)
        holder.hide()
        return holder

    def show_page(self, key):
        self.stack.fade_to(self.index[key])
        for name, button in self.nav_buttons.items():
            button.setChecked(name == key)
        self.indicator_animation.stop()
        self.indicator_animation.setStartValue(self.indicator.geometry())
        self.indicator_animation.setEndValue(self.indicator_rect(key))
        self.indicator_animation.start()

    def voice_needed(self):
        data = self.cfg.data
        if data.get("speak_enabled", True):
            return True
        return bool(data["speaker"].get("enabled")) and bool(data["speaker"].get("speak", True))

    def validate(self):
        data = self.cfg.data
        provider = data["voice_provider"]
        changer = data.get("mode") == "changer"
        if changer and not data["fish"]["api_key"].strip():
            return "Enter your Fish Audio API key on the Voice changer page first.", "changer"
        if self.voice_needed() and not changer:
            if provider == "fish" and not data["fish"]["api_key"].strip():
                return "Enter your Fish Audio API key on the Voices page first.", "voices"
            if provider == "elevenlabs":
                if not data["elevenlabs"]["api_key"].strip():
                    return "Enter your ElevenLabs API key on the Voices page first.", "voices"
                if not data["elevenlabs"]["voice_id"].strip():
                    return "Enter an ElevenLabs voice ID on the Voices page first.", "voices"
            if provider == "openai":
                base = data["openai"]["base_url"].strip().rstrip("/")
                if base in ("", "https://api.openai.com/v1") and not data["openai"]["api_key"].strip():
                    return "Enter your OpenAI API key on the Voices page first.", "voices"
        if data["speaker"].get("enabled") and not data["speaker"].get("device"):
            return "Pick the audio source for the second speaker on the Listen page first.", "listen"
        return None

    def set_mode(self, mode):
        self.live.set_mode(mode)
        self.home.set_mode(mode)
        self.changer.set_run_mode(mode)

    def set_locked(self, locked):
        self.audio.set_locked(locked)
        self.engines.set_locked(locked)
        self.listen.set_locked(locked)
        self.changer.set_locked(locked)
        self.downloads.set_running(locked)

    def start_changer(self):
        if not self.engine.active and self.cfg.data.get("mode") != "changer":
            self.cfg.set("mode", "changer")
            self.changer.modeChanged.emit("changer")
            self.changer.sync()
        self.toggle()

    def toggle(self):
        if self.engine.active:
            self.set_mode("stopping")
            self.engine.stop()
            return
        problem = self.validate()
        if problem is not None:
            QMessageBox.warning(self, APP_NAME, problem[0])
            self.show_page(problem[1])
            return
        install = False
        if cable_needed() and self.cfg.data["output_device"] == "auto" and find_cable() is None:
            name = "VB-Cable" if sys.platform == "win32" else "BlackHole"
            answer = QMessageBox.question(
                self,
                APP_NAME,
                "The virtual microphone needs a free audio cable driver (%s), and it is not installed yet.\n\n"
                "Download and install it now? Windows or macOS will ask for permission." % name,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            install = True
        if not self.fetch_packages():
            return
        if not self.fetch_missing():
            return
        self.cfg.save()
        self.set_mode("starting")
        self.live.set_actions_enabled(False)
        self.set_locked(True)
        self.engine.start(install)

    def fetch_packages(self):
        pending = deps.missing(deps.for_config(self.cfg.data))
        if not pending:
            return True
        dialog = DepsDialog(self, pending)
        dialog.exec()
        self.downloads.refresh()
        left = deps.missing(deps.for_config(self.cfg.data) - deps.SOFT)
        if left:
            QMessageBox.warning(
                self,
                APP_NAME,
                "%s is still missing. Install it, or switch that option off in the settings." % left[0].title,
            )
            return False
        return True

    def fetch_missing(self):
        try:
            entries = catalog.missing(self.cfg.data)
        except Exception:
            return True
        if not entries:
            return True
        dialog = DownloadDialog(self, entries)
        if not dialog.exec():
            return False
        try:
            left = [item for item, required in catalog.missing(self.cfg.data) if required]
        except Exception:
            left = []
        if left:
            QMessageBox.warning(self, APP_NAME, "%s is still missing, so it cannot start yet." % left[0].title)
            self.show_page("downloads")
            return False
        self.downloads.refresh()
        return True

    def running_changed(self, running):
        if running:
            self.set_mode("running")
            self.live.set_actions_enabled(True)
            self.set_locked(True)
        else:
            self.set_mode("idle")
            self.live.set_actions_enabled(False)
            self.set_locked(False)
            self.audio.refresh_cable()
            self.overlay.clear()
            self.overlay_seen.clear()

    def error_raised(self, message):
        QMessageBox.critical(self, APP_NAME, message)

    def overlay_entry(self, data):
        if not self.overlay.enabled or data["id"] in self.overlay_seen:
            return
        if data["state"] not in ("waiting", "speaking", "done") or not data["output"]:
            return
        if data["channel"] == "speaker" and not self.cfg.data["speaker"].get("overlay", True):
            return
        self.overlay_seen.add(data["id"])
        self.overlay.add(data["channel"], data["output"])

    def overlay_moved(self, x, y):
        self.cfg.set("overlay_pos", [int(x), int(y)])

    def missing_model(self, key, label):
        if key in self.prompted:
            return
        self.prompted.add(key)
        answer = QMessageBox.question(
            self,
            APP_NAME,
            "%s is needed to translate what was just said, and it is not on this PC yet.\n\nDownload it now?" % label,
        )
        if answer != QMessageBox.StandardButton.Yes:
            self.live.set_status("%s is missing. You can get it on the Downloads page." % label)
            return
        self.live.set_status("Downloading %s ..." % label)
        self.run_task(
            Task(catalog.install, key, self.engine.statusChanged.emit),
            lambda result, error, name=key: self.missing_done(name, label, error),
        )

    def missing_done(self, key, label, error):
        if error is not None:
            self.prompted.discard(key)
            QMessageBox.warning(self, APP_NAME, "Could not download %s: %s" % (label, error))
            return
        self.live.set_status("%s is ready. Retrying the sentences that were waiting." % label)
        self.downloads.refresh()
        self.engine.retry_missing(key)

    def run_task(self, task, handler):
        self.tasks.add(task)

        def finished(result, error):
            self.tasks.discard(task)
            handler(result, error)

        task.done.connect(finished)
        task.start()

    def install_cable_clicked(self):
        self.audio.set_busy_cable(True)
        self.run_task(Task(install_cable, self.engine.statusChanged.emit), self.cable_done)

    def cable_done(self, result, error):
        self.audio.set_busy_cable(False)
        self.audio.refresh()
        if error is not None:
            QMessageBox.warning(self, APP_NAME, str(error))
        else:
            self.live.set_status("Virtual audio cable ready.")

    def periodic_check(self):
        if self.cfg.data.get("check_updates", True):
            self.check_updates(False)

    def check_updates(self, manual):
        self.system.set_checking(True)
        if manual:
            self.system.set_update_text("Checking ...")
        self.run_task(Task(updater.check), lambda result, error: self.updates_done(result, error, manual))

    def updates_done(self, result, error, manual):
        self.system.set_checking(False)
        if error is not None:
            if manual:
                self.system.set_update_text("Could not check for updates. Are you online?")
            return
        self.release = result.stable
        self.system.set_upcoming(result.upcoming)
        if result.stable is not None:
            info = result.stable
            installable = updater.can_install() and bool(info.asset_url)
            self.system.set_update_text("Version %s is available." % info.version)
            self.system.set_install_visible(True, "Install update" if installable else "Open download page")
            self.show_banner(info, installable)
            if (
                self.cfg.data.get("auto_install_updates", False)
                and not manual
                and installable
                and not self.engine.active
            ):
                self.install_update()
        else:
            text = "You are on the latest version."
            if result.preview is not None:
                text += " A preview, version %s, is available on GitHub." % result.preview.version
            self.system.set_update_text(text)
            self.system.set_install_visible(False)

    def show_banner(self, info, installable):
        self.banner_label.setText("VocalTranslate %s is ready. You are on %s." % (info.version, __version__))
        self.banner_update.setText("Update now" if installable else "Download")
        self.banner_holder.show()

    def open_notes(self):
        target = self.release.page if self.release is not None and self.release.page else RELEASES_URL
        QDesktopServices.openUrl(QUrl(target))

    def install_update(self):
        info = self.release
        if info is None:
            return
        if not (updater.can_install() and info.asset_url):
            QDesktopServices.openUrl(QUrl(info.page or RELEASES_URL))
            return
        if self.engine.active:
            QMessageBox.information(self, APP_NAME, "Stop translating first, then install the update.")
            return
        if self.installing:
            return
        self.installing = True
        self.system.set_install_enabled(False)
        self.banner_update.setEnabled(False)
        self.run_task(Task(updater.install, info, self.updateProgress.emit), self.install_done)

    def install_done(self, result, error):
        self.installing = False
        self.system.set_install_enabled(True)
        self.banner_update.setEnabled(True)
        if error is not None:
            QMessageBox.warning(self, APP_NAME, "The update could not be installed: %s" % error)
            return
        self.cfg.save()
        self.engine.shutdown()
        QApplication.quit()

    def update_progress(self, text):
        self.live.set_status(text)
        self.system.set_update_text(text)

    def open_deps(self):
        pending = deps.missing()
        if not pending:
            QMessageBox.information(self, APP_NAME, "All requirements are installed.")
            return
        DepsDialog(self, pending).exec()
        self.home.refresh()
        self.downloads.refresh()

    def open_tutorial(self, start=0):
        if self.tour is not None and self.tour.isVisible():
            self.tour.raise_()
            self.tour.activateWindow()
            return
        self.tour = TutorialDialog(self, start)
        self.tour.goto.connect(self.show_page)
        self.tour.finished.connect(lambda code: self.cfg.set("tutorial_done", True))
        self.tour.show()

    def palette_commands(self):
        commands = []
        titles = {
            "home": "Overview, checklist and statistics",
            "live": "Translate your own voice",
            "listen": "Second speaker input, for example Discord",
            "changer": "Speak in a Fish voice",
            "voices": "Fish, ElevenLabs, OpenAI, local voices",
            "engines": "Recognition, translation and pace",
            "downloads": "Models, languages and packages",
            "audio": "Microphone, speakers, virtual cable",
            "system": "Updates, shortcuts, backups",
            "about": "Version and links",
        }
        names = {label: key for label, key in NAV if key}
        for label, key in names.items():
            commands.append(("Go to %s" % label, titles.get(key, ""), lambda value=key: self.show_page(value)))
        running = self.engine.active
        commands.append(("Stop" if running else "Start", "Start or stop translating", self.toggle))
        commands.append(("Start voice changer", "Hold a key, speak, let go", self.start_changer))
        commands.append(("Take the tour", "Step by step guide", lambda: self.open_tutorial(0)))
        commands.append(("Install requirements", "Python packages", self.open_deps))
        commands.append(("Mute or unmute microphone", "While running", self.engine.toggle_mute))
        commands.append(("Stop speaking now", "Cuts the current voice", self.engine.stop_speech))
        commands.append(("Check for updates", "Look for a new version", lambda: self.check_updates(True)))
        return commands

    def open_palette(self):
        PaletteDialog(self, self.palette_commands()).exec()

    def ptt_key_name(self, event):
        name = QKeySequence(event.key()).toString().lower().replace(" ", "_")
        return name or event.text().lower()

    def ptt_event(self, event, down):
        if event.isAutoRepeat() or not self.engine.active:
            return False
        if self.cfg.data.get("trigger", "auto") != "ptt":
            return False
        wanted = str(self.cfg.data["hotkeys"].get("ptt", "")).lower()
        if wanted and self.ptt_key_name(event) == wanted:
            self.engine.set_ptt(down)
            return True
        return False

    def keyPressEvent(self, event):
        if not self.ptt_event(event, True):
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if not self.ptt_event(event, False):
            super().keyReleaseEvent(event)

    def changeEvent(self, event):
        super().changeEvent(event)
        if self.engine.ptt_down and not self.isActiveWindow() and not self.live.talk_button.isDown():
            if not hotkeys.available():
                self.engine.set_ptt(False)

    def closeEvent(self, event):
        self.cfg.save()
        self.engine.shutdown()
        self.overlay.close()
        event.accept()
