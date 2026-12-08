import json
import re
import threading
import time
from collections import OrderedDict

import numpy as np

from . import asr as asr_module
from . import hotkeys as hotkeys_module
from . import sbd, tts
from . import translate as translate_module
from .asr import ensure_vad
from .audio import Player, VirtualMic, find_device
from .cable import install_cable
from .channel import Channel
from .dsp import INPUT_RATE
from .downloads import MissingModel
from .languages import language_name
from .presets import latency
from .qt import QObject, Signal


class Cancelled(Exception):
    pass


class Entry:
    __slots__ = (
        "id",
        "channel",
        "samples",
        "clock",
        "text",
        "lang",
        "locked",
        "output",
        "state",
        "error",
        "heard",
        "lag",
        "target",
        "missing",
    )

    def __init__(self, entry_id, channel, samples, text, lang, locked, heard):
        self.id = entry_id
        self.channel = channel
        self.samples = samples
        self.clock = time.strftime("%H:%M:%S")
        self.text = text
        self.lang = lang
        self.locked = locked
        self.output = ""
        self.state = "queued"
        self.error = ""
        self.heard = heard
        self.lag = 0.0
        self.target = ""
        self.missing = ""


class Engine(QObject):
    statusChanged = Signal(str)
    runningChanged = Signal(bool)
    errorRaised = Signal(str)
    hintReady = Signal(str)
    levelChanged = Signal(str, float)
    entryChanged = Signal(dict)
    stageChanged = Signal(str)
    partialChanged = Signal(str, str)
    lagChanged = Signal(float)
    languageChanged = Signal(str, str)
    engineInfo = Signal(str)
    missingModel = Signal(str, str)
    muteChanged = Signal(bool)
    pttChanged = Signal(bool)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.active = False
        self.booting = False
        self.stop_event = threading.Event()
        self.channels = {}
        self.vmic = VirtualMic()
        self.asr = None
        self.translator = None
        self.splitter = None
        self.asr_lock = threading.Lock()
        self.translate_lock = threading.Lock()
        self.split_lock = threading.Lock()
        self.provider_lock = threading.Lock()
        self.providers = {}
        self.entries = OrderedDict()
        self.entry_lock = threading.Lock()
        self.next_id = 0
        self.speech_gen = 0
        self.stages = {}
        self.stage = ""
        self.muted = False
        self.ptt_down = False
        self.hotkeys = None
        self.gloss_raw = None
        self.gloss_rules = []

    def say(self, message):
        self.statusChanged.emit(message)

    def check(self):
        if self.stop_event.is_set():
            raise Cancelled()

    def gate_open(self):
        return self.cfg.data.get("trigger", "auto") != "ptt" or self.ptt_down

    def set_ptt(self, down):
        down = bool(down)
        if down == self.ptt_down:
            return
        self.ptt_down = down
        self.pttChanged.emit(down)

    def toggle_mute(self):
        self.muted = not self.muted
        self.muteChanged.emit(self.muted)
        self.say("Microphone muted." if self.muted else "Microphone is live again.")

    def set_stage(self, role, stage):
        self.stages[role] = stage
        values = list(self.stages.values())
        if "transcribing" in values:
            shown = "transcribing"
        elif "translating" in values:
            shown = "translating"
        elif values:
            shown = "listening"
        else:
            shown = ""
        if shown != self.stage:
            self.stage = shown
            self.stageChanged.emit(shown)

    def glossary(self, text):
        raw = str(self.cfg.data.get("glossary", "") or "")
        if raw != self.gloss_raw:
            self.gloss_raw = raw
            rules = []
            for line in raw.splitlines():
                if "=" not in line:
                    continue
                left, _, right = line.partition("=")
                left = left.strip()
                right = right.strip()
                if left:
                    rules.append((re.compile(r"(?<!\w)%s(?!\w)" % re.escape(left), re.IGNORECASE), right))
            self.gloss_rules = rules
        for pattern, right in self.gloss_rules:
            text = pattern.sub(lambda match, value=right: value, text)
        return text

    def recognize(self, samples, hint, context):
        with self.asr_lock:
            return self.asr.analyze(samples, hint, context)

    def second_opinion(self, samples, avoid):
        with self.asr_lock:
            return self.asr.second_opinion(samples, avoid)

    def translate(self, text, source, target):
        with self.translate_lock:
            return self.translator.translate(text, source, target)

    def planned_targets(self):
        data = self.cfg.data
        found = set()
        if data.get("mode", "interpreter") == "interpreter":
            found.add(data.get("target_language", "en"))
        if data["speaker"].get("enabled"):
            found.add(data["speaker"].get("target_language", "en"))
        return found

    def start(self, install=False):
        if self.active:
            return
        self.active = True
        self.booting = True
        self.stop_event = threading.Event()
        self.channels = {}
        self.entries = OrderedDict()
        self.vmic = VirtualMic()
        self.providers = {}
        self.stages = {}
        self.stage = ""
        self.muted = False
        self.ptt_down = False
        threading.Thread(target=self.boot, args=(install,), daemon=True).start()

    def boot(self, install):
        try:
            data = self.cfg.data
            if install:
                self.say("Preparing the virtual audio cable ...")
                install_cable(self.say)
                self.check()
            self.say("Setting up the virtual microphone ...")
            self.vmic.setup(data["output_device"])
            self.check()
            vad_path = ensure_vad(self.say)
            self.check()
            self.asr = asr_module.build(data, self.say)
            pace = latency(data.get("latency", "balanced"))
            self.asr.beam = pace["beam"]
            self.check()
            targets = self.planned_targets()
            if targets:
                self.say("Preparing the translation engine ...")
                self.translator = translate_module.build(data, self.say)
                for target in targets:
                    if not self.translator.supports_target(target):
                        raise RuntimeError("The selected translation engine has no model for %s." % language_name(target))
                    try:
                        self.translator.prepare_target(target)
                    except MissingModel:
                        pass
            self.check()
            self.splitter = sbd.build(data.get("sentence_model", "sat"), self.say)
            self.splitter = LockedSplitter(self.splitter, self.split_lock)
            self.check()
            self.warm_up(targets)
            self.check()
            names = ["mic"]
            if data["speaker"].get("enabled"):
                names.append("speaker")
            for name in names:
                channel = Channel(self, name)
                self.channels[name] = channel
            if data.get("speak_enabled", True) and data.get("mode") != "changer":
                self.check_voice("mic")
            for name in names:
                self.say("Opening the %s ..." % ("microphone" if name == "mic" else "second speaker input"))
                self.channels[name].start(vad_path, pace)
                self.check()
            self.start_hotkeys()
            self.hintReady.emit(self.vmic.hint)
            parts = [self.asr.label]
            if self.translator is not None:
                parts.append(self.translator.label)
            parts.append(self.splitter.label)
            self.engineInfo.emit("  |  ".join(parts))
            for name in names:
                self.set_stage(name, "listening")
            if data.get("trigger", "auto") == "ptt":
                key = data["hotkeys"].get("ptt", "").upper() or "the Hold to talk button"
                self.say("Push to talk is on. Hold %s and speak, release it when you are done." % key)
            elif data.get("mode") == "changer":
                self.say("Voice changer is live. Talk and your chosen voice speaks it.")
            else:
                self.say("Listening. Start talking, the translation follows while you speak.")
            self.booting = False
            self.check()
            self.runningChanged.emit(True)
        except Cancelled:
            self.teardown()
            self.booting = False
            self.active = False
            self.say("Stopped")
            self.runningChanged.emit(False)
        except Exception as exc:
            self.errorRaised.emit(str(exc))
            self.teardown()
            self.booting = False
            self.active = False
            self.say("Stopped")
            self.runningChanged.emit(False)

    def check_voice(self, role):
        channel = Channel(self, role)
        self.provider_for(channel, channel.target())

    def warm_up(self, targets):
        self.say("Warming up the models ...")
        try:
            silence = np.zeros(INPUT_RATE // 2, dtype=np.float32)
            self.asr.analyze(silence, "en", "")
        except Exception:
            pass
        if self.translator is not None:
            for target in targets:
                try:
                    self.translator.translate("Hello.", "en", target)
                except Exception:
                    pass

    def start_hotkeys(self):
        settings = self.cfg.data["hotkeys"]
        wants_ptt = self.cfg.data.get("trigger", "auto") == "ptt" and bool(settings.get("ptt", ""))
        if not settings.get("enabled") and not wants_ptt:
            return
        if not hotkeys_module.available():
            self.say("Global hotkeys need the pynput package. The on-screen Hold to talk button and the key while this window is focused still work.")
            return
        bindings = {"ptt": settings.get("ptt", "")} if wants_ptt else {}
        if settings.get("enabled"):
            bindings["mute"] = settings.get("mute", "")
            bindings["stop"] = settings.get("stop_speech", "")

        def down(action):
            if action == "ptt":
                self.set_ptt(True)
            elif action == "mute":
                self.toggle_mute()
            elif action == "stop":
                self.stop_speech()

        def up(action):
            if action == "ptt":
                self.set_ptt(False)

        try:
            self.hotkeys = hotkeys_module.Hotkeys(bindings, down, up)
            self.hotkeys.start()
        except Exception as exc:
            self.hotkeys = None
            self.say("Global hotkeys could not start: %s" % exc)

    def make_players(self, role):
        data = self.cfg.data
        players = []
        if role == "mic":
            with self.vmic.route():
                players.append(Player(self.vmic.device))
            if data["monitor"]:
                players.append(Player(find_device(data["monitor_device"], "output")))
        elif data["speaker"].get("speak", True):
            players.append(Player(find_device(data["speaker"].get("output_device", "default"), "output")))
        return players

    def provider_for(self, channel, lang):
        data = self.cfg.data
        name = data["voice_provider"]
        override = ""
        if channel.role == "mic" and channel.mode() == "changer":
            name = "fish"
            override = str(data["changer"].get("voice_id", "") or "").strip()
        target = lang or channel.target()
        key = json.dumps([name, target if name in ("local", "fish") else "", override, data.get(name, {})], sort_keys=True)
        with self.provider_lock:
            provider = self.providers.get(key)
            if provider is None:
                provider = tts.create(name, data, target, self.say, override)
                provider.prepare()
                if len(self.providers) > 12:
                    self.providers.pop(next(iter(self.providers)))
                self.providers[key] = provider
            return provider

    def new_entry(self, channel, samples, text, lang, locked, heard):
        with self.entry_lock:
            self.next_id += 1
            entry = Entry(self.next_id, channel.role, samples, text, lang, locked, heard)
            self.entries[entry.id] = entry
            limit = max(10, int(self.cfg.data.get("history_limit", 60)))
            while len(self.entries) > limit:
                self.entries.popitem(last=False)
        return entry

    def publish(self, entry):
        target = entry.target or ""
        self.entryChanged.emit(
            {
                "id": entry.id,
                "channel": entry.channel,
                "time": entry.clock,
                "text": entry.text,
                "lang": entry.lang,
                "lang_name": language_name(entry.lang) if entry.lang else "Unknown",
                "target": target,
                "target_name": language_name(target) if target else "",
                "locked": entry.locked,
                "output": entry.output,
                "state": entry.state,
                "error": entry.error,
                "lag": entry.lag,
                "can_fix": entry.samples is not None,
                "missing": entry.missing,
            }
        )

    def channel_of(self, entry_id):
        entry = self.entries.get(entry_id)
        if entry is None:
            return None
        return self.channels.get(entry.channel)

    def redetect(self, entry_id):
        channel = self.channel_of(entry_id)
        if self.active and not self.booting and channel is not None:
            channel.fix_q.put(("redetect", entry_id, ""))

    def set_language(self, entry_id, code):
        channel = self.channel_of(entry_id)
        if self.active and not self.booting and channel is not None:
            channel.fix_q.put(("language", entry_id, code))

    def replay(self, entry_id):
        channel = self.channel_of(entry_id)
        entry = self.entries.get(entry_id)
        if self.active and not self.booting and channel is not None and entry is not None and entry.output:
            entry.state = "waiting"
            entry.heard = time.monotonic()
            self.publish(entry)
            channel.speak_q.put(entry_id)

    def retry_missing(self, key):
        for entry in list(self.entries.values()):
            if entry.missing == key and entry.state == "error":
                channel = self.channels.get(entry.channel)
                if channel is not None:
                    entry.state = "queued"
                    entry.error = ""
                    entry.missing = ""
                    self.publish(entry)
                    channel.translate_q.put((entry.id, True))

    def stop_speech(self):
        self.speech_gen += 1
        for channel in list(self.channels.values()):
            channel.drop_pending_speech()

    def teardown(self):
        self.stop_event.set()
        hotkeys = self.hotkeys
        self.hotkeys = None
        if hotkeys is not None:
            hotkeys.stop()
        alive = False
        for channel in list(self.channels.values()):
            if channel.close():
                alive = True
        self.channels = {}
        self.vmic.close()
        if not alive:
            self.asr = None
            self.translator = None
            self.splitter = None
        self.providers = {}
        self.stages = {}
        self.partialChanged.emit("mic", "")
        self.partialChanged.emit("speaker", "")
        if self.stage:
            self.stage = ""
            self.stageChanged.emit("")

    def stop(self):
        if not self.active:
            return
        self.stop_event.set()
        if self.booting:
            return
        threading.Thread(target=self.finish_stop, daemon=True).start()

    def finish_stop(self):
        self.teardown()
        self.active = False
        self.say("Stopped")
        self.runningChanged.emit(False)

    def shutdown(self):
        if self.active:
            self.teardown()
            self.active = False


class LockedSplitter:
    def __init__(self, inner, lock):
        self.inner = inner
        self.lock = lock
        self.label = inner.label
        self.key = inner.key

    def split(self, text):
        with self.lock:
            return self.inner.split(text)
