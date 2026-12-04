import sys

from .config import Config
from .paths import assets_dir, data_dir
from .qt import QApplication, QIcon, QLockFile, QMessageBox
from .ui.main_window import MainWindow
from .ui.theme import stylesheet
from .version import APP_NAME


def run(args):
    app = QApplication([sys.argv[0]])
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(QIcon(str(assets_dir() / "icon.png")))
    lock = QLockFile(str(data_dir() / "app.lock"))
    if not lock.tryLock(300):
        QMessageBox.information(None, APP_NAME, "VocalTranslate is already running.")
        return 0
    app.setStyleSheet(stylesheet(assets_dir()))
    cfg = Config()
    window = MainWindow(cfg)
    if "--minimized" in args:
        window.showMinimized()
    else:
        window.show()
    code = app.exec()
    lock.unlock()
    return code
