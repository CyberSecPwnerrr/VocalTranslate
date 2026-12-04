import json
import queue
import threading
import time
from collections import OrderedDict

import numpy as np
import sounddevice as sd

from . import tts
from .asr import SpeechModels, build_vad, ensure_vad
from .audio import Player, VirtualMic, find_device
from .cable import install_cable
from .dsp import INPUT_RATE, Resampler
from .languages import LANGUAGES, SOURCE_LANGUAGES, argos_code, language_name, whisper_code
from .qt import QObject, Signal
from .translate import LocalTranslator

SILENCE_GATE = 0.004


class Cancelled(Exception):
    pass


class Entry:
    __slots__ = ("id", "samples", "clock", "text", "lang", "locked", "output", "state", "error")

    def __init__(self, entry_id, samples, text, lang, locked):
        self.id = entry_id
        self.samples = samples
        self.clock = time.strftime("%H:%M:%S")
        self.text = text
        self.lang = lang
        self.locked = locked
        self.output = ""
        self.state = "queued"
        self.error = ""


class Engine(QObject):
    statusChanged = Signal(str)
    runningChanged = Signal(bool)
    errorRaised = Signal(str)
    hintReady = Signal(str)
    levelChanged = Signal(float)
    entryChanged = Signal(dict)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.active = False
        self.booting = False
        self.stop_event = threading.Event()
        self.threads = []
        self.players = []
        self.vmic = VirtualMic()
        self.input_stream = None
        self.models = None
        self.vad = None
        self.window = 512
        self.translator = None
        self.provider = None
        self.provider_signature = ""
        self.resampler = None
        self.audio_q = queue.Queue()
        self.jobs = queue.Queue()
        self.fix_q = queue.Queue()
        self.entries = OrderedDict()
        self.next_id = 0
        self.speech_gen = 0

    def say(self, message):
        self.statusChanged.emit(message)

    def target_code(self):
        code = self.cfg.data.get("target_language", "en")
        return code if code in LANGUAGES.values() else "en"

    def source_lock(self):
        code = self.cfg.data.get("source_language", "auto")
        if code == "auto":
            return "auto"
        return code if code in SOURCE_LANGUAGES.values() else "auto"

    def check(self):
        if self.stop_event.is_set():
            raise Cancelled()

    def start(self, install=False):
        if self.active:
            return
        self.active = True
        self.booting = True
        self.stop_event = threading.Event()
        self.audio_q = queue.Queue()
        self.jobs = queue.Queue()
        self.fix_q = queue.Queue()
        self.entries = OrderedDict()
        self.vmic = VirtualMic()
        self.provider = None
        self.provider_signature = ""
        threading.Thread(target=self.boot, args=(install,), daemon=True).start()

    def boot(self, install):
        try:
            if install:
                self.say("Preparing the virtual audio cable ...")
                install_cable(self.say)
                self.check()
            self.say("Setting up the virtual microphone ...")
            self.vmic.setup(self.cfg.data["output_device"])
            self.check()
            vad_path = ensure_vad(self.say)
            self.check()
            self.models = SpeechModels(self.cfg.data["whisper_size"], self.say)
            self.check()
            self.vad, self.window = build_vad(vad_path)
            self.say("Preparing offline translation ...")
            self.translator = LocalTranslator(self.say)
            target = self.target_code()
            if not self.translator.supports_target(target):
                raise RuntimeError("No offline translation model exists for the selected target language.")
            if target != "en":
                self.translator.ensure("en", target)
            self.check()
            self.ensure_provider()
            self.check()
            with self.vmic.route():
                self.players = [Player(self.vmic.device)]
            if self.cfg.data["monitor"]:
                self.players.append(Player(find_device(self.cfg.data["monitor_device"], "output")))
            self.threads = [
                threading.Thread(target=self.asr_loop, daemon=True),
                threading.Thread(target=self.process_loop, daemon=True),
            ]
            for thread in self.threads:
                thread.start()
            self.open_input()
            self.check()
            self.hintReady.emit(self.vmic.hint)
            self.say("Listening ...")
            self.booting = False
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

    def open_input(self):
        index = find_device(self.cfg.data["input_device"], "input")
        info = sd.query_devices(index, "input")
        native = int(info["default_samplerate"])
        self.resampler = Resampler(native, INPUT_RATE)
        self.input_stream = sd.InputStream(
            samplerate=native,
            channels=1,
            dtype="float32",
            blocksize=max(256, int(native * 0.1)),
            device=index,
            callback=self.on_audio,
        )
        self.input_stream.start()

    def on_audio(self, indata, frames, time_info, status):
        mono = np.ascontiguousarray(indata[:, 0], dtype=np.float32)
        if len(mono):
            self.levelChanged.emit(float(np.sqrt(np.mean(mono * mono))))
        out = self.resampler.process(mono)
        if len(out):
            self.audio_q.put(out)

    def new_entry(self, samples, text, lang, locked):
        self.next_id += 1
        entry = Entry(self.next_id, samples, text, lang, locked)
        self.entries[entry.id] = entry
        limit = max(10, int(self.cfg.data.get("history_limit", 60)))
        while len(self.entries) > limit:
            self.entries.popitem(last=False)
        return entry

    def publish(self, entry):
        self.entryChanged.emit(
            {
                "id": entry.id,
                "time": entry.clock,
                "text": entry.text,
                "lang": entry.lang,
                "lang_name": language_name(entry.lang) if entry.lang else "Unknown",
                "locked": entry.locked,
                "output": entry.output,
                "state": entry.state,
                "error": entry.error,
            }
        )

    def drain_fixes(self):
        while True:
            try:
                kind, entry_id, argument = self.fix_q.get_nowait()
            except queue.Empty:
                return
            entry = self.entries.get(entry_id)
            if entry is None:
                continue
            entry.state = "queued"
            entry.error = ""
            self.publish(entry)
            try:
                if kind == "redetect":
                    text, lang = self.models.second_opinion(entry.samples)
                    entry.locked = False
                else:
                    text = self.models.transcribe(entry.samples, whisper_code(argument))
                    lang = argument
                    entry.locked = True
            except Exception as exc:
                entry.state = "error"
                entry.error = "Recognition error: %s" % exc
                self.publish(entry)
                continue
            if len(text.strip()) >= 1:
                entry.text = text.strip()
            entry.lang = lang
            entry.output = ""
            self.publish(entry)
            self.jobs.put(("speak", entry.id, bool(self.cfg.data.get("speak_corrections", True))))

    def asr_loop(self):
        pending = np.zeros(0, dtype=np.float32)
        while not self.stop_event.is_set():
            self.drain_fixes()
            try:
                chunk = self.audio_q.get(timeout=0.1)
            except queue.Empty:
                continue
            pending = np.concatenate([pending, chunk])
            while len(pending) >= self.window:
                self.vad.accept_waveform(pending[: self.window])
                pending = pending[self.window :]
            while not self.vad.empty():
                segment = np.array(self.vad.front.samples, dtype=np.float32)
                self.vad.pop()
                if len(segment) < int(0.3 * INPUT_RATE):
                    continue
                if float(np.sqrt(np.mean(segment * segment))) < SILENCE_GATE:
                    continue
                self.handle_segment(segment)

    def handle_segment(self, segment):
        lock = self.source_lock()
        try:
            if lock == "auto":
                text = self.models.transcribe(segment, "")
                lang = self.models.detect(segment) if len(text) >= 2 else ""
            else:
                text = self.models.transcribe(segment, whisper_code(lock))
                lang = lock
        except Exception as exc:
            self.say("Recognition error: %s" % exc)
            return
        if len(text.strip()) < 2:
            return
        entry = self.new_entry(segment, text.strip(), lang, lock != "auto")
        self.publish(entry)
        self.jobs.put(("speak", entry.id, True))

    def process_loop(self):
        while not self.stop_event.is_set():
            try:
                kind, entry_id, flag = self.jobs.get(timeout=0.1)
            except queue.Empty:
                continue
            entry = self.entries.get(entry_id)
            if entry is None:
                continue
            try:
                self.process_entry(entry, kind == "speak", flag)
            except Exception as exc:
                entry.state = "error"
                entry.error = str(exc)
                self.publish(entry)
            self.say("Listening ...")

    def process_entry(self, entry, translate, speak):
        if translate:
            if not entry.lang:
                entry.state = "error"
                entry.error = "The language was not detected. Use Wrong language to choose it."
                self.publish(entry)
                return
            source = argos_code(entry.lang)
            target = self.target_code()
            entry.state = "translating"
            self.publish(entry)
            try:
                entry.output = entry.text if source == target else self.translator.translate(entry.text, source, target)
            except Exception as exc:
                entry.state = "error"
                entry.error = str(exc)
                self.publish(entry)
                return
        if not speak or not entry.output:
            entry.state = "done"
            self.publish(entry)
            return
        entry.state = "speaking"
        self.publish(entry)
        try:
            self.speak(entry.output)
        except Exception as exc:
            entry.state = "error"
            entry.error = "Voice: %s" % exc
            self.publish(entry)
            return
        entry.state = "done"
        entry.error = ""
        self.publish(entry)

    def ensure_provider(self):
        name = self.cfg.data["voice_provider"]
        target = self.target_code()
        signature = json.dumps([name, target if name == "local" else "", self.cfg.data.get(name, {})], sort_keys=True)
        if self.provider is None or signature != self.provider_signature:
            provider = tts.create(name, self.cfg.data, target, self.say)
            provider.prepare()
            self.provider = provider
            self.provider_signature = signature
        return self.provider

    def speak(self, text):
        provider = self.ensure_provider()
        generation = self.speech_gen
        for data in provider.stream(text):
            if generation != self.speech_gen or self.stop_event.is_set():
                break
            for player in self.players:
                player.push(data)

    def redetect(self, entry_id):
        if self.active and not self.booting:
            self.fix_q.put(("redetect", entry_id, ""))

    def set_language(self, entry_id, code):
        if self.active and not self.booting:
            self.fix_q.put(("language", entry_id, code))

    def replay(self, entry_id):
        if self.active and not self.booting:
            self.jobs.put(("replay", entry_id, True))

    def stop_speech(self):
        self.speech_gen += 1
        for player in self.players:
            player.flush()

    def teardown(self):
        self.stop_event.set()
        stream = self.input_stream
        self.input_stream = None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass
        for thread in self.threads:
            thread.join(timeout=2.5)
        self.threads = []
        for player in self.players:
            player.close()
        self.players = []
        self.vmic.close()
        self.models = None
        self.vad = None
        self.translator = None
        self.provider = None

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
