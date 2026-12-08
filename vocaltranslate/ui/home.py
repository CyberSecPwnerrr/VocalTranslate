import random
import time

from .. import catalog, deps
from ..audio import cable_needed, find_cable
from ..languages import language_name
from ..presets import ASR_ENGINES, TRANSLATION_ENGINES, latency
from ..qt import QGridLayout, QHBoxLayout, QTimer, QVBoxLayout, QWidget, Qt, Signal
from .fx import GlowCard, count_to
from .pages import page_shell
from .widgets import make_button, make_card, make_label, repolish

TIPS = [
    "Press Ctrl+K anywhere in the app to search pages and actions.",
    "Hold the push to talk key and speak. Release it and the translation finishes right away.",
    "Use the Listen page to translate a friend on Discord into your language.",
    "The Voice changer speaks what you say in a Fish Audio voice through the virtual microphone.",
    "Pick a different Fish voice for every language on the Voices page.",
    "Turn on the subtitle overlay to see translations on top of your game or call.",
    "Fast pace talks sooner, Steady pace is more accurate. Change it on the Engines page.",
    "Word fixes on the Live page teach the app names and slang it keeps mishearing.",
    "Optional engines are never downloaded unless you press Download.",
    "Export your settings on the System page to move them to another PC.",
    "Press F1 any time to open the tour again.",
]

PROVIDERS = {
    "fish": "Fish Audio",
    "elevenlabs": "ElevenLabs",
    "openai": "OpenAI compatible",
    "local": "Local Piper voice",
}


class Tile(GlowCard):
    clicked = Signal()

    def __init__(self, title, text):
        super().__init__()
        self.setObjectName("tile")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(4)
        head = make_label(title, "h2")
        body = make_label(text, "hint", True)
        for widget in (head, body):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            layout.addWidget(widget)
        layout.addStretch(1)
        self.setMinimumHeight(96)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class CheckRow(QWidget):
    fix = Signal(str)

    def __init__(self, key, title):
        super().__init__()
        self.key = key
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 4, 0, 4)
        row.setSpacing(14)
        self.pill = make_label("", "pill")
        self.pill.setMinimumWidth(92)
        self.pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(self.pill, 0, Qt.AlignmentFlag.AlignVCenter)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(make_label(title))
        self.detail = make_label("", "hint", True)
        texts.addWidget(self.detail)
        row.addLayout(texts, 1)
        self.button = make_button("Fix", "ghost")
        self.button.clicked.connect(lambda: self.fix.emit(self.key))
        row.addWidget(self.button)

    def set_state(self, tone, pill, detail, action):
        self.pill.setText(pill)
        self.pill.setProperty("tone", tone)
        repolish(self.pill)
        self.detail.setText(detail)
        self.button.setVisible(bool(action))
        self.button.setText(action or "")


def clock(seconds):
    seconds = int(seconds)
    return "%d:%02d" % (seconds // 60, seconds % 60) if seconds < 3600 else "%d:%02d:%02d" % (seconds // 3600, seconds % 3600 // 60, seconds % 60)


class HomePage(QWidget):
    toggleRequested = Signal()
    navigate = Signal(str)
    depsRequested = Signal()
    tutorialRequested = Signal()
    searchRequested = Signal()

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.mode = "idle"
        self.targets = {}
        self.counted = set()
        self.segments = 0
        self.words = 0
        self.lags = []
        self.started = 0.0
        self.tip_index = random.randrange(len(TIPS))
        page, body = page_shell(
            "Home",
            "Check your setup, start translating and jump anywhere from here.",
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(page)

        hero, hero_layout = make_card(True)
        top = QHBoxLayout()
        top.setSpacing(18)
        texts = QVBoxLayout()
        texts.setSpacing(4)
        self.headline = make_label("", "h1")
        self.subline = make_label("", "muted", True)
        texts.addWidget(self.headline)
        texts.addWidget(self.subline)
        top.addLayout(texts, 1)
        self.start_button = make_button("Start translating", "primary")
        self.start_button.setMinimumHeight(48)
        self.start_button.setMinimumWidth(190)
        self.start_button.clicked.connect(self.toggleRequested.emit)
        top.addWidget(self.start_button, 0, Qt.AlignmentFlag.AlignVCenter)
        hero_layout.addLayout(top)
        links = QHBoxLayout()
        links.setSpacing(10)
        tour = make_button("Take the tour", "ghost")
        tour.clicked.connect(self.tutorialRequested.emit)
        search = make_button("Quick search  Ctrl+K", "ghost")
        search.clicked.connect(self.searchRequested.emit)
        links.addWidget(tour)
        links.addWidget(search)
        links.addStretch(1)
        hero_layout.addLayout(links)
        body.addWidget(hero)

        checks, checks_layout = make_card()
        head = QHBoxLayout()
        head.addWidget(make_label("Setup checklist", "h2"), 1)
        self.progress = make_label("", "hint")
        head.addWidget(self.progress)
        checks_layout.addLayout(head)
        self.rows = {}
        for key, title in (
            ("deps", "Requirements"),
            ("models", "Models and languages"),
            ("voice", "Voice"),
            ("audio", "Virtual microphone"),
            ("speaker", "Second speaker (optional)"),
        ):
            row = CheckRow(key, title)
            row.fix.connect(self.act)
            checks_layout.addWidget(row)
            self.rows[key] = row
        body.addWidget(checks)

        body.addWidget(make_label("What do you want to do?", "h2"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        tiles = [
            ("Translate my voice", "Speak your language and be heard in another one.", "live"),
            ("Translate someone else", "Capture Discord or a call and read or hear it in your language.", "listen"),
            ("Change my voice", "Say it in your language and have a Fish voice speak it.", "changer"),
            ("Choose voices", "Search Fish voices and pick one per language.", "voices"),
            ("Get models", "Download only the engines and languages you want.", "downloads"),
            ("Fix my audio", "Pick the microphone, speakers and the virtual cable.", "audio"),
        ]
        for position, (title, text, key) in enumerate(tiles):
            tile = Tile(title, text)
            tile.clicked.connect(lambda value=key: self.navigate.emit(value))
            grid.addWidget(tile, position // 3, position % 3)
        for column in range(3):
            grid.setColumnStretch(column, 1)
        body.addLayout(grid)

        stats, stats_layout = make_card()
        stats_layout.addWidget(make_label("This session", "h2"))
        numbers = QHBoxLayout()
        numbers.setSpacing(18)
        self.values = {}
        for key, title in (("segments", "TRANSLATIONS"), ("words", "WORDS"), ("delay", "AVERAGE DELAY"), ("time", "RUNNING FOR")):
            column = QVBoxLayout()
            column.setSpacing(2)
            value = make_label("0", "stat")
            column.addWidget(value)
            column.addWidget(make_label(title, "statname"))
            numbers.addLayout(column, 1)
            self.values[key] = value
        stats_layout.addLayout(numbers)
        self.lifetime = make_label("", "hint", True)
        stats_layout.addWidget(self.lifetime)
        body.addWidget(stats)

        summary, summary_layout = make_card()
        summary_layout.addWidget(make_label("Current setup", "h2"))
        self.summary_rows = {}
        for key, title, page_key in (
            ("mode", "Mode", "live"),
            ("languages", "Languages", "live"),
            ("recognition", "Listening engine", "engines"),
            ("translation", "Translation engine", "engines"),
            ("pace", "Pace", "engines"),
            ("voice", "Voice", "voices"),
            ("speaker", "Second speaker", "listen"),
        ):
            row = QHBoxLayout()
            row.setSpacing(12)
            row.addWidget(make_label(title, "muted"))
            value = make_label("")
            row.addWidget(value, 1)
            change = make_button("Change", "ghost")
            change.clicked.connect(lambda checked=False, value=page_key: self.navigate.emit(value))
            row.addWidget(change)
            summary_layout.addLayout(row)
            self.summary_rows[key] = value
        body.addWidget(summary)

        tip_card, tip_layout = make_card()
        tip_layout.addWidget(make_label("Tip", "h2"))
        self.tip = make_label("", "muted", True)
        tip_layout.addWidget(self.tip)
        again = make_button("Next tip", "ghost")
        again.clicked.connect(self.next_tip)
        tip_layout.addWidget(again, 0, Qt.AlignmentFlag.AlignLeft)
        body.addWidget(tip_card)
        body.addStretch(1)

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.tick)
        self.next_tip(False)
        self.render_stats()
        self.refresh()

    def showEvent(self, event):
        self.refresh()
        super().showEvent(event)

    def next_tip(self, advance=True):
        if advance:
            self.tip_index = (self.tip_index + 1) % len(TIPS)
        self.tip.setText(TIPS[self.tip_index])

    def act(self, key):
        target = self.targets.get(key)
        if target == "deps":
            self.depsRequested.emit()
        elif target:
            self.navigate.emit(target)

    def set_mode(self, mode):
        self.mode = mode
        texts = {"idle": "Start translating", "starting": "Cancel", "running": "Stop", "stopping": "Stopping ..."}
        self.start_button.setText(texts.get(mode, "Start translating"))
        self.start_button.setEnabled(mode != "stopping")
        if mode == "running":
            self.started = time.monotonic()
            self.timer.start()
        elif mode == "idle":
            self.timer.stop()
            self.cfg.save()
        self.refresh()

    def tick(self):
        if self.mode == "running":
            self.values["time"].setText(clock(time.monotonic() - self.started))

    def record(self, data):
        if data.get("state") not in ("waiting", "speaking", "done") or data["id"] in self.counted:
            return
        if len(self.counted) > 4000:
            self.counted.clear()
        self.counted.add(data["id"])
        self.segments += 1
        self.words += len((data.get("output") or data.get("text") or "").split())
        lag = float(data.get("lag") or 0.0)
        if lag > 0:
            self.lags.append(lag)
            self.lags = self.lags[-60:]
        life = self.cfg.data["lifetime"]
        life["segments"] = int(life.get("segments", 0)) + 1
        life["words"] = int(life.get("words", 0)) + len((data.get("output") or data.get("text") or "").split())
        self.render_stats()

    def render_stats(self):
        count_to(self.values["segments"], self.segments, lambda value: str(int(round(value))))
        count_to(self.values["words"], self.words, lambda value: str(int(round(value))))
        if self.lags:
            count_to(self.values["delay"], sum(self.lags) / len(self.lags), lambda value: "%.1f s" % value)
        else:
            self.values["delay"].setText("-")
        life = self.cfg.data["lifetime"]
        self.lifetime.setText(
            "All time: %d translations and %d words."
            % (int(life.get("segments", 0)), int(life.get("words", 0)))
        )

    def check_deps(self):
        pending = deps.missing()
        required = [package for package in pending if package.required]
        if required:
            return "low", "Missing", "%d required package(s) are not installed yet." % len(required), "Download", "deps"
        if pending:
            return "ok", "Optional", "%d optional package(s) can still be downloaded." % len(pending), "Download", "deps"
        return "good", "Ready", "Everything the app needs is installed.", "", ""

    def check_models(self):
        try:
            entries = catalog.missing(self.cfg.data)
        except Exception:
            return "ok", "Unknown", "Open the Downloads page to see what is installed.", "Downloads", "downloads"
        required = [item.title for item, needed in entries if needed]
        optional = [item.title for item, needed in entries if not needed]
        if required:
            names = ", ".join(required[:2]) + (" and more" if len(required) > 2 else "")
            return "low", "Missing", "Needed for the current setup: %s." % names, "Downloads", "downloads"
        if optional:
            return "ok", "Optional", "Not required, but you can add: %s." % ", ".join(optional[:2]), "Downloads", "downloads"
        return "good", "Ready", "Every model the current setup needs is downloaded.", "", ""

    def check_voice(self):
        data = self.cfg.data
        speaking = bool(data.get("speak_enabled", True)) or data.get("mode") == "changer"
        speaking = speaking or (bool(data["speaker"].get("enabled")) and bool(data["speaker"].get("speak", True)))
        if not speaking:
            return "good", "Off", "Speaking is turned off, you only read subtitles.", "", ""
        provider = data.get("voice_provider", "fish")
        name = PROVIDERS.get(provider, provider)
        if provider == "local":
            return "good", "Ready", "Using a local Piper voice. No account needed.", "", ""
        if provider == "openai":
            base = data["openai"]["base_url"].strip().rstrip("/")
            if base in ("", "https://api.openai.com/v1") and not data["openai"]["api_key"].strip():
                return "low", "Needs key", "Enter your OpenAI API key.", "Voices", "voices"
        elif not data[provider]["api_key"].strip():
            return "low", "Needs key", "Enter your %s API key." % name, "Voices", "voices"
        return "good", "Ready", "%s is set up." % name, "", ""

    def check_audio(self):
        data = self.cfg.data
        if cable_needed() and data["output_device"] == "auto" and find_cable() is None:
            return "low", "Missing", "The virtual microphone driver is not installed yet.", "Audio", "audio"
        if data["output_device"] == "auto":
            return "good", "Ready", "Other apps can use the virtual microphone.", "", ""
        return "good", "Custom", "Speaking into the output device you chose.", "", ""

    def check_speaker(self):
        speaker = self.cfg.data["speaker"]
        if not speaker.get("enabled"):
            return "", "Off", "Translate another person's voice from Discord or a call.", "Set up", "listen"
        if not speaker.get("device"):
            return "ok", "Pick source", "Choose which audio to listen to.", "Listen", "listen"
        return "good", "On", "Listening to the source you picked.", "", ""

    def refresh(self, *args):
        results = {
            "deps": self.check_deps(),
            "models": self.check_models(),
            "voice": self.check_voice(),
            "audio": self.check_audio(),
            "speaker": self.check_speaker(),
        }
        lows = 0
        done = 0
        for key, (tone, pill, detail, action, target) in results.items():
            self.rows[key].set_state(tone, pill, detail, action)
            self.targets[key] = target
            if tone == "low":
                lows += 1
            elif key != "speaker":
                done += 1
        self.progress.setText("%d of 4 ready" % done)
        if self.mode == "running":
            self.headline.setText("Translating live")
            self.subline.setText("Speak naturally. Open Live to see every sentence as it arrives.")
        elif lows:
            self.headline.setText("Finish setup first")
            self.subline.setText("%d item(s) below need your attention before you can start." % lows)
        else:
            self.headline.setText("Ready to translate")
            self.subline.setText("Everything the current setup needs is in place.")
        self.fill_summary()

    def fill_summary(self):
        data = self.cfg.data
        changer = data.get("mode") == "changer"
        source = data.get("source_language", "auto")
        source_name = "Auto-detect" if source == "auto" else language_name(source)
        if changer:
            lock = data["changer"].get("language", "auto")
            self.summary_rows["mode"].setText("Voice changer")
            self.summary_rows["languages"].setText("Auto-detect" if lock == "auto" else language_name(lock))
        else:
            self.summary_rows["mode"].setText("Interpreter")
            self.summary_rows["languages"].setText("%s to %s" % (source_name, language_name(data.get("target_language", "en"))))
        engine = ASR_ENGINES.get(data.get("asr_engine"), "")
        self.summary_rows["recognition"].setText(engine)
        self.summary_rows["translation"].setText(TRANSLATION_ENGINES.get(data.get("translation_engine"), "") if not changer else "Not used")
        self.summary_rows["pace"].setText(latency(data.get("latency", "balanced"))["label"])
        voice = PROVIDERS.get(data.get("voice_provider", "fish"), "")
        trigger = "push to talk" if data.get("trigger") == "ptt" else "automatic"
        self.summary_rows["voice"].setText("%s, %s" % (voice, trigger))
        self.summary_rows["speaker"].setText("On" if data["speaker"].get("enabled") else "Off")
