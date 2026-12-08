from ..qt import QDialog, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget, Qt, Signal
from .anim import fade_in
from .widgets import make_button, make_label

STEPS = [
    {
        "title": "Welcome to VocalTranslate",
        "body": "It listens to you, finds your language by itself, translates while you are still talking and speaks the result with a natural voice.",
        "points": [
            "This short tour shows the five things you need.",
            "You can leave at any time and reopen it with F1 or the Take the tour button.",
        ],
        "page": "home",
        "button": "Go to Home",
    },
    {
        "title": "1. Get what you need",
        "body": "Nothing is forced on you. The app tells you what is missing and you choose what to download.",
        "points": [
            "Requirements are Python packages. A popup lists them with a button for each and one for all.",
            "Models and languages live on the Downloads page. Start small, add more later.",
        ],
        "page": "downloads",
        "button": "Open Downloads",
    },
    {
        "title": "2. Pick your voice",
        "body": "Paste your Fish Audio API key, then search for voices by name and language.",
        "points": [
            "Give every language its own voice with the per language list.",
            "ElevenLabs, OpenAI compatible and local Piper voices work too.",
        ],
        "page": "voices",
        "button": "Open Voices",
    },
    {
        "title": "3. Set up the virtual microphone",
        "body": "The translated voice is played into a virtual cable. In Discord, a game or a call, choose that cable as your microphone.",
        "points": [
            "The Audio page can install the cable driver for you.",
            "Turn on monitoring to hear the translation in your own headphones too.",
        ],
        "page": "audio",
        "button": "Open Audio",
    },
    {
        "title": "4. Start translating",
        "body": "Choose the language you want to be heard in, then press Start. Sentences are translated while you are still speaking.",
        "points": [
            "Pick Auto detect my voice or Push to talk. Hold the push to talk key and speak.",
            "Detect again and Replay on each sentence fix and repeat single lines.",
        ],
        "page": "live",
        "button": "Open Live",
    },
    {
        "title": "5. Translate other people",
        "body": "Add a second speaker such as Discord. Their voice is captured, translated into your language and read to you.",
        "points": [
            "Pick the audio source on the Listen page.",
            "Capture pauses while the translation plays so it never hears itself.",
        ],
        "page": "listen",
        "button": "Open Listen",
    },
    {
        "title": "6. Voice changer",
        "body": "Talk in your own language and have a Fish voice say the same words through the virtual microphone.",
        "points": [
            "Works with auto detect or push to talk.",
            "Your key and voice are saved in config.json.",
        ],
        "page": "changer",
        "button": "Open Voice changer",
    },
    {
        "title": "You are ready",
        "body": "Use Quick search with Ctrl+K to reach any page or action in two keystrokes, and check Home whenever something is not working.",
        "points": [
            "Global shortcuts and update settings are on the System page.",
            "Export your settings there to move them to another PC.",
        ],
        "page": "home",
        "button": "Go to Home",
    },
]


class TutorialDialog(QDialog):
    goto = Signal(str)

    def __init__(self, parent, start=0):
        super().__init__(parent)
        self.setWindowTitle("Quick tour")
        self.setModal(False)
        self.setMinimumWidth(560)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.position = max(0, min(int(start), len(STEPS) - 1))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 22)
        layout.setSpacing(12)
        self.counter = make_label("", "hint")
        layout.addWidget(self.counter)
        self.bar = QProgressBar()
        self.bar.setObjectName("tour")
        self.bar.setRange(0, len(STEPS))
        self.bar.setTextVisible(False)
        layout.addWidget(self.bar)
        self.content = QWidget()
        inner = QVBoxLayout(self.content)
        inner.setContentsMargins(0, 8, 0, 8)
        inner.setSpacing(10)
        self.title = make_label("", "h1", True)
        self.body = make_label("", "muted", True)
        self.points = make_label("", None, True)
        inner.addWidget(self.title)
        inner.addWidget(self.body)
        inner.addWidget(self.points)
        self.show_me = make_button("", "secondary")
        self.show_me.clicked.connect(self.show_page)
        inner.addWidget(self.show_me, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.content)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.skip = make_button("Skip tour", "ghost")
        self.skip.clicked.connect(self.reject)
        self.back = make_button("Back", "ghost")
        self.back.clicked.connect(self.previous)
        self.next = make_button("Next", "primary")
        self.next.clicked.connect(self.advance)
        buttons.addWidget(self.skip)
        buttons.addStretch(1)
        buttons.addWidget(self.back)
        buttons.addWidget(self.next)
        layout.addLayout(buttons)
        self.render(False)

    def render(self, animate=True):
        step = STEPS[self.position]
        self.counter.setText("Step %d of %d" % (self.position + 1, len(STEPS)))
        self.bar.setValue(self.position + 1)
        self.title.setText(step["title"])
        self.body.setText(step["body"])
        self.points.setText("\n".join("-  " + point for point in step["points"]))
        self.show_me.setText(step["button"])
        self.back.setEnabled(self.position > 0)
        last = self.position == len(STEPS) - 1
        self.next.setText("Finish" if last else "Next")
        self.skip.setVisible(not last)
        if animate:
            fade_in(self.content, 240)

    def show_page(self):
        self.goto.emit(STEPS[self.position]["page"])

    def previous(self):
        if self.position > 0:
            self.position -= 1
            self.render()

    def advance(self):
        if self.position >= len(STEPS) - 1:
            self.accept()
            return
        self.position += 1
        self.render()
        self.goto.emit(STEPS[self.position]["page"])
