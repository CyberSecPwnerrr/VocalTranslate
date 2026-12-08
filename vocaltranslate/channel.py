import queue
import re
import threading
import time

import numpy as np

from collections import deque

from .asr import build_vad
from .capture import is_loopback, open_capture
from .downloads import MissingModel
from .dsp import INPUT_RATE
from .languages import SOURCE_LANGUAGES, argos_code
from .sbd import join
from .stream import Assembler, LanguageTracker

SHORT_CHUNK = int(1.5 * INPUT_RATE)
MIN_CHUNK = int(0.3 * INPUT_RATE)
PTT_MIN_CHUNK = int(0.12 * INPUT_RATE)
PRE_ROLL = int(0.4 * INPUT_RATE)
TAIL_SECONDS = 0.25
CHANGER_TAIL = 0.15
CATCH_UP_SECONDS = 8.0
QUIET = 0.02
HALLUCINATIONS = {
    "you",
    "thank you",
    "thanks",
    "bye",
    "thanks for watching",
    "thank you for watching",
    "subtitles by the amaraorg community",
    "okay",
}


def junk(text, rms):
    plain = re.sub(r"[^\w\s]", "", text.lower()).strip()
    if rms < QUIET and plain in HALLUCINATIONS:
        return True
    words = plain.split()
    return len(words) >= 6 and len(set(words)) <= 2


class Channel:
    def __init__(self, engine, role):
        self.engine = engine
        self.role = role
        self.stop = engine.stop_event
        self.audio_q = queue.Queue()
        self.translate_q = queue.Queue()
        self.speak_q = queue.Queue()
        self.fix_q = queue.Queue()
        self.tracker = LanguageTracker()
        self.counter = 0
        self.last_text = ""
        self.players = []
        self.threads = []
        self.capture = None
        self.vad = None
        self.window = 512
        self.assembler = None
        self.loopback = False
        self.preroll = deque()
        self.preroll_len = 0
        self.talking = False
        self.tail_until = 0.0
        self.held = []

    def cfg(self):
        return self.engine.cfg.data

    def mode(self):
        if self.role == "mic":
            return self.cfg().get("mode", "interpreter")
        return "interpreter"

    def target(self):
        if self.role == "mic":
            return self.cfg().get("target_language", "en")
        return self.cfg()["speaker"].get("target_language", "en")

    def lock(self):
        data = self.cfg()
        if self.role == "mic":
            code = data["changer"].get("language", "auto") if self.mode() == "changer" else data.get("source_language", "auto")
        else:
            code = data["speaker"].get("source_language", "auto")
        if code == "auto":
            return "auto"
        return code if code in SOURCE_LANGUAGES.values() else "auto"

    def speak_on(self):
        if self.role == "mic":
            return self.mode() == "changer" or bool(self.cfg().get("speak_enabled", True))
        return bool(self.cfg()["speaker"].get("speak", True))

    def hold_output(self):
        return self.role == "mic" and self.mode() == "changer" and self.cfg().get("trigger", "auto") == "ptt"

    def start(self, vad_path, pace):
        self.vad, self.window = build_vad(vad_path, pace["min_silence"], pace["max_speech"])
        self.assembler = Assembler(self.engine.splitter, pace["hold"], pace["max_words"], pace["clause"])
        self.players = self.engine.make_players(self.role)
        self.threads = [
            threading.Thread(target=self.asr_loop, daemon=True),
            threading.Thread(target=self.translate_loop, daemon=True),
            threading.Thread(target=self.speak_loop, daemon=True),
        ]
        for thread in self.threads:
            thread.start()
        data = self.cfg()
        if self.role == "mic":
            spec = data["input_device"]
        else:
            spec = data["speaker"].get("device", "")
        self.loopback = is_loopback(spec)
        self.capture = open_capture(spec, self.on_chunk, float(data.get("mic_gain", 1.0)) if self.role == "mic" else 1.0)

    def deaf(self):
        return self.loopback and any(player.busy() for player in self.players)

    def on_chunk(self, samples, rms):
        self.engine.levelChanged.emit(self.role, rms)
        if not len(samples):
            return
        if self.role == "mic":
            if self.engine.muted:
                self.reset_gate()
                return
            if self.cfg().get("trigger", "auto") == "ptt":
                self.gate_chunk(samples)
                return
            if self.talking:
                self.reset_gate()
        elif self.deaf():
            return
        self.audio_q.put(samples)

    def reset_gate(self):
        self.preroll.clear()
        self.preroll_len = 0
        if self.talking:
            self.talking = False
            self.tail_until = 0.0
            self.audio_q.put(None)

    def gate_chunk(self, samples):
        if self.engine.ptt_down:
            if not self.talking:
                self.talking = True
                if self.preroll:
                    self.audio_q.put(np.concatenate(list(self.preroll)))
                self.preroll.clear()
                self.preroll_len = 0
            self.tail_until = 0.0
            self.audio_q.put(samples)
            return
        if self.talking:
            now = time.monotonic()
            if self.tail_until == 0.0:
                self.tail_until = now + (CHANGER_TAIL if self.hold_output() else TAIL_SECONDS)
            self.audio_q.put(samples)
            if now >= self.tail_until:
                self.talking = False
                self.tail_until = 0.0
                self.audio_q.put(None)
            return
        self.preroll.append(samples)
        self.preroll_len += len(samples)
        while self.preroll_len - len(self.preroll[0]) >= PRE_ROLL:
            self.preroll_len -= len(self.preroll.popleft())

    def backlog(self):
        if not self.players:
            return 0.0
        return max(player.backlog() for player in self.players)

    def asr_loop(self):
        stop = self.stop
        pending = np.zeros(0, dtype=np.float32)
        while not stop.is_set():
            try:
                self.drain_fixes()
                try:
                    chunk = self.audio_q.get(timeout=0.1)
                except queue.Empty:
                    self.release_due()
                    continue
                if chunk is None:
                    self.finish_speech(pending)
                    pending = np.zeros(0, dtype=np.float32)
                    continue
                pending = np.concatenate([pending, chunk])
                while len(pending) >= self.window:
                    self.vad.accept_waveform(pending[: self.window])
                    pending = pending[self.window :]
                self.drain_vad()
                self.release_due()
            except Exception as exc:
                if stop.is_set():
                    return
                self.engine.say("Listening hiccup: %s" % exc)

    def finish_speech(self, pending):
        if len(pending):
            padded = np.zeros(self.window, dtype=np.float32)
            padded[: len(pending)] = pending[: self.window]
            self.vad.accept_waveform(padded)
        self.vad.flush()
        self.drain_vad(PTT_MIN_CHUNK)
        try:
            self.vad.reset()
        except Exception:
            pass
        now = time.monotonic()
        sentences = self.held + self.assembler.flush()
        self.held = []
        if sentences:
            if self.hold_output():
                self.emit_combined(sentences, now)
            else:
                self.emit_sentences(sentences, now, self.lock() != "auto")
        self.engine.partialChanged.emit(self.role, "")

    def drain_vad(self, minimum=MIN_CHUNK):
        gate = float(self.cfg().get("noise_gate", 0.004))
        while not self.vad.empty():
            segment = np.array(self.vad.front.samples, dtype=np.float32)
            self.vad.pop()
            if len(segment) < minimum:
                continue
            rms = float(np.sqrt(np.mean(segment * segment)))
            if rms < gate:
                continue
            self.handle_segment(segment, rms)

    def handle_segment(self, segment, rms):
        lock = self.lock()
        hint = ""
        self.counter += 1
        if lock != "auto":
            hint = lock
        elif self.tracker.current and (len(segment) < SHORT_CHUNK or (self.tracker.confirmed >= 2 and self.counter % 4)):
            hint = self.tracker.current
        self.engine.set_stage(self.role, "transcribing")
        try:
            result = self.engine.recognize(segment, hint, self.last_text)
        except Exception as exc:
            self.engine.say("Recognition error: %s" % exc)
            self.engine.set_stage(self.role, "listening")
            return
        text = self.engine.glossary(result.text.strip())
        if len(text) < 2 or not any(char.isalnum() for char in text) or junk(text, rms):
            self.engine.set_stage(self.role, "listening")
            return
        if lock == "auto":
            lang = self.tracker.update(argos_code(result.lang) if result.lang else "", text)
        else:
            lang = lock
            self.tracker.current = lock
        if lang:
            self.engine.languageChanged.emit(self.role, lang)
        self.last_text = text
        now = time.monotonic()
        sentences = self.assembler.feed(text, lang, segment, now)
        if self.hold_output():
            self.held.extend(sentences)
        else:
            self.emit_sentences(sentences, now, lock != "auto")
        self.engine.partialChanged.emit(self.role, self.pending_text())
        self.engine.set_stage(self.role, "listening")

    def release_due(self):
        if self.assembler is None:
            return
        now = time.monotonic()
        sentences = self.assembler.due(now)
        if sentences:
            if self.hold_output():
                self.held.extend(sentences)
            else:
                self.emit_sentences(sentences, now, self.lock() != "auto")
            self.engine.partialChanged.emit(self.role, self.pending_text())

    def pending_text(self):
        text = ""
        for sentence in self.held:
            text = join(text, sentence.text)
        return join(text, self.assembler.pending())

    def emit_combined(self, sentences, heard):
        parts = [item.samples for item in sentences if item.samples is not None and len(item.samples)]
        samples = np.concatenate(parts) if parts else None
        text = ""
        for sentence in sentences:
            text = join(text, sentence.text)
        entry = self.engine.new_entry(self, samples, text, sentences[-1].lang, self.lock() != "auto", heard)
        self.engine.publish(entry)
        self.translate_q.put((entry.id, True))

    def emit_sentences(self, sentences, heard, locked):
        for sentence in sentences:
            entry = self.engine.new_entry(self, sentence.samples, sentence.text, sentence.lang, locked, heard)
            self.engine.publish(entry)
            self.translate_q.put((entry.id, True))

    def drain_fixes(self):
        while True:
            try:
                kind, entry_id, argument = self.fix_q.get_nowait()
            except queue.Empty:
                return
            entry = self.engine.entries.get(entry_id)
            if entry is None or entry.samples is None:
                continue
            entry.state = "queued"
            entry.error = ""
            self.engine.publish(entry)
            try:
                if kind == "redetect":
                    result = self.engine.second_opinion(entry.samples, entry.lang)
                    entry.locked = False
                else:
                    result = self.engine.recognize(entry.samples, argument, "")
                    result.lang = argument
                    entry.locked = True
            except Exception as exc:
                entry.state = "error"
                entry.error = "Recognition error: %s" % exc
                self.engine.publish(entry)
                continue
            if result.text.strip():
                entry.text = self.engine.glossary(result.text.strip())
            entry.lang = result.lang or entry.lang
            entry.output = ""
            entry.heard = time.monotonic()
            self.engine.publish(entry)
            self.translate_q.put((entry.id, bool(self.cfg().get("speak_corrections", True))))

    def translate_loop(self):
        stop = self.stop
        while not stop.is_set():
            try:
                entry_id, speak = self.translate_q.get(timeout=0.1)
            except queue.Empty:
                continue
            entry = self.engine.entries.get(entry_id)
            if entry is None:
                continue
            try:
                self.translate_entry(entry, speak)
            except Exception as exc:
                entry.state = "error"
                entry.error = str(exc)
                self.engine.publish(entry)

    def translate_entry(self, entry, speak):
        changer = self.mode() == "changer"
        if not entry.lang and not changer:
            entry.state = "error"
            entry.error = "The language was not detected. Use Wrong language to choose it."
            self.engine.publish(entry)
            return
        source = argos_code(entry.lang) if entry.lang else ""
        target = source if changer else self.target()
        entry.target = target
        entry.missing = ""
        entry.state = "translating"
        self.engine.publish(entry)
        self.engine.set_stage(self.role, "translating")
        try:
            if changer or source == target:
                entry.output = entry.text
            else:
                entry.output = self.engine.translate(entry.text, source, target)
        except MissingModel as exc:
            entry.state = "error"
            entry.error = str(exc)
            entry.missing = exc.key
            self.engine.publish(entry)
            self.engine.missingModel.emit(exc.key, exc.label)
            return
        except Exception as exc:
            entry.state = "error"
            entry.error = str(exc)
            self.engine.publish(entry)
            return
        finally:
            self.engine.set_stage(self.role, "listening")
        if not speak or not entry.output or not self.speak_on():
            entry.state = "done"
            self.engine.publish(entry)
            return
        entry.state = "waiting"
        self.engine.publish(entry)
        self.speak_q.put(entry.id)

    def speak_loop(self):
        stop = self.stop
        while not stop.is_set():
            try:
                entry_id = self.speak_q.get(timeout=0.1)
            except queue.Empty:
                continue
            entry = self.engine.entries.get(entry_id)
            if entry is None or not entry.output:
                continue
            behind = self.speak_q.qsize() >= 2 and self.backlog() > CATCH_UP_SECONDS
            if behind and self.cfg().get("catch_up", True):
                entry.state = "skipped"
                entry.error = "Skipped to keep up with you."
                self.engine.publish(entry)
                continue
            entry.state = "speaking"
            entry.error = ""
            generation = self.engine.speech_gen
            entry.lag = max(0.0, time.monotonic() - entry.heard) + self.backlog()
            self.engine.publish(entry)
            if self.role == "mic":
                self.engine.lagChanged.emit(entry.lag)
            try:
                self.speak(entry)
            except Exception as exc:
                entry.state = "error"
                entry.error = "Voice: %s" % exc
                self.engine.publish(entry)
                continue
            entry.state = "skipped" if generation != self.engine.speech_gen else "done"
            entry.error = "Stopped by you." if entry.state == "skipped" else ""
            self.engine.publish(entry)

    def speak(self, entry):
        provider = self.engine.provider_for(self, entry.target)
        generation = self.engine.speech_gen
        for data in provider.stream(entry.output):
            if generation != self.engine.speech_gen or self.stop.is_set():
                break
            for player in self.players:
                player.push(data)

    def drop_pending_speech(self):
        while True:
            try:
                entry_id = self.speak_q.get_nowait()
            except queue.Empty:
                break
            entry = self.engine.entries.get(entry_id)
            if entry is not None:
                entry.state = "skipped"
                entry.error = "Stopped by you."
                self.engine.publish(entry)
        for player in self.players:
            player.flush()

    def close(self):
        capture = self.capture
        self.capture = None
        if capture is not None:
            capture.close()
        for thread in self.threads:
            thread.join(timeout=2.5)
        alive = any(thread.is_alive() for thread in self.threads)
        self.threads = []
        for player in self.players:
            player.close()
        self.players = []
        return alive
