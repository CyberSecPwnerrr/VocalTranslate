import sys
import traceback

from .config import Config
from .paths import assets_dir, data_dir
from .qt import QApplication, QEasingCurve, QIcon, QLockFile, QMessageBox, QPropertyAnimation, QTimer
from . import deps
from .ui import fx
from .ui.anim import stagger
from .ui.deps_dialog import DepsDialog
from .ui.splash import Splash
from .ui.theme import stylesheet
from .version import APP_NAME

SPLASH_MS = 1700


def log_exception(kind, value, trace):
    try:
        with open(data_dir() / "error.log", "a", encoding="utf-8") as handle:
            handle.write("".join(traceback.format_exception(kind, value, trace)))
            handle.write("\n")
    except Exception:
        pass


def run(args):
    sys.excepthook = log_exception
    app = QApplication([sys.argv[0]])
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(QIcon(str(assets_dir() / "icon.png")))
    lock = QLockFile(str(data_dir() / "app.lock"))
    if not lock.tryLock(300):
        QMessageBox.information(None, APP_NAME, "VocalTranslate is already running.")
        return 0
    app.setStyleSheet(stylesheet(assets_dir()))
    minimized = "--minimized" in args
    cfg = Config()
    fx.set_reduced(cfg.data.get("reduce_motion", False))
    pending = deps.missing()
    if pending and cfg.data.get("skip_optional_deps") and not any(package.required for package in pending):
        pending = []
    if pending:
        dialog = DepsDialog(None, pending, cfg)
        if not dialog.exec():
            lock.unlock()
            return 0
    try:
        from .ui.main_window import MainWindow
    except ImportError as exc:
        QMessageBox.warning(None, APP_NAME, "Setup is nearly done. Please restart VocalTranslate.\n\n%s" % exc)
        lock.unlock()
        return 0
    splash = None
    if not minimized:
        splash = Splash(str(assets_dir() / "logo.png"))
        splash.show()
        app.processEvents()
    window = MainWindow(cfg)
    if minimized:
        window.showMinimized()
    else:
        window.setWindowOpacity(0.0)

        def reveal():
            window.show()
            fade = QPropertyAnimation(window, b"windowOpacity", window)
            fade.setDuration(380)
            fade.setStartValue(0.0)
            fade.setEndValue(1.0)
            fade.setEasingCurve(QEasingCurve.Type.OutCubic)
            window.reveal_animation = fade
            fade.start()
            stagger(window.stack.currentWidget())
            window.play_intro()
            splash.finish()

        QTimer.singleShot(max(0, SPLASH_MS - splash.elapsed_ms()), reveal)
    code = app.exec()
    lock.unlock()
    return code
