from .. import deps
from ..qt import QCheckBox, QDialog, QHBoxLayout, QVBoxLayout, QWidget, Signal
from .widgets import Task, make_button, make_label


class DepsDialog(QDialog):
    progress = Signal(str)
    stepped = Signal(str, str)

    def __init__(self, parent, packages, cfg=None):
        super().__init__(parent)
        self.setWindowTitle("VocalTranslate")
        self.setModal(True)
        self.setMinimumWidth(600)
        self.cfg = cfg
        self.packages = list(packages)
        self.rows = {}
        self.busy = False
        self.task = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 26, 28, 22)
        layout.setSpacing(12)
        layout.addWidget(make_label("HEY! You have not installed the requirements yet.", "h2"))
        layout.addWidget(
            make_label(
                "These Python packages are missing. Download them one by one, or all at once. "
                "Required ones are needed to run the app, optional ones unlock extra engines and features.",
                "muted",
                True,
            )
        )
        for package in self.packages:
            holder = QWidget()
            row = QHBoxLayout(holder)
            row.setContentsMargins(0, 4, 0, 4)
            row.setSpacing(12)
            texts = QVBoxLayout()
            texts.setSpacing(2)
            tag = "required" if package.required else "optional"
            texts.addWidget(make_label("%s   %s   %s" % (package.title, package.size, tag)))
            texts.addWidget(make_label(package.note, "hint", True))
            row.addLayout(texts, 1)
            button = make_button("Download", "secondary")
            button.clicked.connect(lambda checked=False, key=package.key: self.run([key]))
            row.addWidget(button)
            layout.addWidget(holder)
            self.rows[package.key] = button
        self.status = make_label("", "status", True)
        layout.addWidget(self.status)
        self.remember = None
        if cfg is not None and not any(package.required for package in self.packages):
            self.remember = QCheckBox("Do not ask again about the optional ones")
            layout.addWidget(self.remember)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.quit_button = make_button("Quit", "ghost")
        self.quit_button.clicked.connect(self.reject)
        self.continue_button = make_button("Continue without the rest", "secondary")
        self.continue_button.clicked.connect(self.finish)
        self.all_button = make_button("Download all", "primary")
        self.all_button.clicked.connect(self.run_all)
        buttons.addWidget(self.quit_button)
        buttons.addStretch(1)
        buttons.addWidget(self.continue_button)
        buttons.addWidget(self.all_button)
        layout.addLayout(buttons)
        self.progress.connect(self.status.setText)
        self.stepped.connect(self.step)
        self.sync()

    def left(self):
        return [package for package in self.packages if not deps.present(package)]

    def sync(self):
        left = self.left()
        keys = {package.key for package in left}
        for key, button in self.rows.items():
            if key in keys:
                button.setText("Download")
                button.setEnabled(not self.busy)
            else:
                button.setText("Installed")
                button.setEnabled(False)
        self.all_button.setEnabled(bool(left) and not self.busy)
        self.all_button.setText("Download all (%d)" % len(left) if left else "Download all")
        blocked = any(package.required for package in left)
        self.continue_button.setEnabled(not blocked and not self.busy)
        self.continue_button.setText("Continue" if not left else "Continue without the rest")
        self.quit_button.setEnabled(not self.busy)

    def run_all(self):
        self.run([package.key for package in self.left()])

    def run(self, keys):
        if self.busy or not keys:
            return
        self.busy = True
        self.sync()
        self.task = Task(self.work, list(keys))
        self.task.done.connect(self.finished)
        self.task.start()

    def work(self, keys):
        problems = []
        for key in keys:
            package = deps.get(key)
            try:
                deps.install(package, self.progress.emit)
                self.stepped.emit(key, "")
            except Exception as exc:
                problems.append(str(exc))
                self.stepped.emit(key, str(exc))
        return problems

    def step(self, key, error):
        if error:
            self.status.setText(error)

    def finished(self, result, error):
        self.busy = False
        if error is not None:
            self.status.setText("Download failed: %s" % error)
        elif result:
            self.status.setText(result[-1])
        elif not self.left():
            self.status.setText("Everything is installed.")
        self.sync()

    def finish(self):
        if self.remember is not None and self.remember.isChecked():
            self.cfg.set("skip_optional_deps", True)
        self.accept()

    def reject(self):
        if self.busy:
            return
        super().reject()
