import sys

from .. import updater
from ..audio import cable_needed, find_cable
from ..cable import install_cable
from ..engine import Engine
from ..paths import assets_dir
from ..qt import (
    QApplication,
    QDesktopServices,
    QFrame,
    QHBoxLayout,
    QIcon,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPixmap,
    QStackedWidget,
    QTimer,
    QUrl,
    QVBoxLayout,
    QWidget,
    Qt,
    Signal,
)
from ..version import APP_NAME, RELEASES_URL, __version__
from .pages import AboutPage, AudioPage, LivePage, SystemPage, VoicePage
from .widgets import Task, make_button, make_label

PAGES = ["Live", "Voice", "Audio", "System", "About"]


class MainWindow(QMainWindow):
    updateProgress = Signal(str)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.engine = Engine(cfg)
        self.tasks = set()
        self.release = None
        self.installing = False
        self.nav_buttons = []
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(assets_dir() / "icon.png")))
        self.resize(1100, 760)
        self.setMinimumSize(940, 660)

        root = QWidget()
        root.setObjectName("root")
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
        self.stack = QStackedWidget()
        column.addWidget(self.stack, 1)
        layout.addLayout(column, 1)

        self.live = LivePage(cfg)
        self.voice = VoicePage(cfg)
        self.audio = AudioPage(cfg)
        self.system = SystemPage(cfg)
        self.about = AboutPage()
        for page in (self.live, self.voice, self.audio, self.system, self.about):
            self.stack.addWidget(page)
        self.show_page(0)

        self.live.toggleRequested.connect(self.toggle)
        self.live.stopSpeechRequested.connect(self.engine.stop_speech)
        self.live.redetectRequested.connect(self.engine.redetect)
        self.live.languageChosen.connect(self.engine.set_language)
        self.live.replayRequested.connect(self.engine.replay)
        self.engine.statusChanged.connect(self.live.set_status)
        self.engine.hintReady.connect(self.live.set_hint)
        self.engine.levelChanged.connect(self.live.set_level)
        self.engine.entryChanged.connect(self.live.upsert)
        self.engine.runningChanged.connect(self.running_changed)
        self.engine.errorRaised.connect(self.error_raised)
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

    def build_sidebar(self):
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(228)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(16, 22, 16, 18)
        layout.setSpacing(6)
        brand = QHBoxLayout()
        brand.setSpacing(10)
        icon = QLabel()
        pixmap = QPixmap(str(assets_dir() / "icon.png"))
        icon.setPixmap(pixmap.scaled(34, 34, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        brand.addWidget(icon)
        brand.addWidget(make_label(APP_NAME, "brand"), 1)
        layout.addLayout(brand)
        layout.addSpacing(18)
        for index, name in enumerate(PAGES):
            button = make_button(name, "nav")
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, value=index: self.show_page(value))
            layout.addWidget(button)
            self.nav_buttons.append(button)
        layout.addStretch(1)
        layout.addWidget(make_label("Version %s" % __version__, "version"))
        return side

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

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        for position, button in enumerate(self.nav_buttons):
            button.setChecked(position == index)

    def validate(self):
        data = self.cfg.data
        provider = data["voice_provider"]
        if provider == "fish" and not data["fish"]["api_key"].strip():
            return "Enter your Fish Audio API key on the Voice page first.", 1
        if provider == "elevenlabs":
            if not data["elevenlabs"]["api_key"].strip():
                return "Enter your ElevenLabs API key on the Voice page first.", 1
            if not data["elevenlabs"]["voice_id"].strip():
                return "Enter an ElevenLabs voice ID on the Voice page first.", 1
        if provider == "openai":
            base = data["openai"]["base_url"].strip().rstrip("/")
            if base in ("", "https://api.openai.com/v1") and not data["openai"]["api_key"].strip():
                return "Enter your OpenAI API key on the Voice page first.", 1
        return None

    def toggle(self):
        if self.engine.active:
            self.live.set_mode("stopping")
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
        self.cfg.save()
        self.live.set_mode("starting")
        self.live.set_actions_enabled(False)
        self.audio.set_locked(True)
        self.engine.start(install)

    def running_changed(self, running):
        if running:
            self.live.set_mode("running")
            self.live.set_actions_enabled(True)
            self.audio.set_locked(True)
        else:
            self.live.set_mode("idle")
            self.live.set_actions_enabled(False)
            self.audio.set_locked(False)
            self.audio.refresh_cable()

    def error_raised(self, message):
        QMessageBox.critical(self, APP_NAME, message)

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

    def closeEvent(self, event):
        self.cfg.save()
        self.engine.shutdown()
        event.accept()
