from ..qt import QDialog, QLineEdit, QListWidget, QListWidgetItem, QTimer, QVBoxLayout, Qt
from .widgets import make_label


class PaletteDialog(QDialog):
    def __init__(self, parent, commands):
        super().__init__(parent)
        self.setWindowTitle("Quick search")
        self.setModal(True)
        self.setMinimumSize(560, 440)
        self.commands = list(commands)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        layout.addWidget(make_label("Go to a page or run an action", "h2"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Type to search, press Enter to open")
        self.search.textChanged.connect(self.fill)
        self.search.returnPressed.connect(self.run_current)
        layout.addWidget(self.search)
        self.results = QListWidget()
        self.results.itemActivated.connect(self.run_item)
        self.results.itemClicked.connect(self.run_item)
        layout.addWidget(self.results, 1)
        self.fill("")
        self.search.setFocus()

    def fill(self, text):
        words = str(text).lower().split()
        self.results.clear()
        for index, (title, hint, callback) in enumerate(self.commands):
            haystack = (title + " " + hint).lower()
            if all(word in haystack for word in words):
                item = QListWidgetItem("%s     %s" % (title, hint))
                item.setData(Qt.ItemDataRole.UserRole, index)
                self.results.addItem(item)
        if self.results.count():
            self.results.setCurrentRow(0)

    def keyPressEvent(self, event):
        count = self.results.count()
        if count and event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            step = 1 if event.key() == Qt.Key.Key_Down else -1
            row = max(0, min(count - 1, self.results.currentRow() + step))
            self.results.setCurrentRow(row)
            return
        super().keyPressEvent(event)

    def run_current(self):
        item = self.results.currentItem()
        if item is not None:
            self.run_item(item)

    def run_item(self, item):
        index = item.data(Qt.ItemDataRole.UserRole)
        callback = self.commands[index][2]
        self.accept()
        QTimer.singleShot(0, callback)
