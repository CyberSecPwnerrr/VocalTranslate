import numpy as np

from .sbd import ends_clause, ends_terminal, join, weight

MAX_AUDIO = 16000 * 30


class Sentence:
    __slots__ = ("text", "lang", "samples")

    def __init__(self, text, lang, samples):
        self.text = text
        self.lang = lang
        self.samples = samples


class LanguageTracker:
    def __init__(self):
        self.current = ""
        self.candidate = ""
        self.confirmed = 0

    def reset(self):
        self.current = ""
        self.candidate = ""
        self.confirmed = 0

    def update(self, lang, text):
        if not lang:
            return self.current
        if not self.current:
            self.current = lang
            self.confirmed = 1
            return self.current
        if lang == self.current:
            self.candidate = ""
            self.confirmed += 1
            return self.current
        if len(text) >= 40 or lang == self.candidate:
            self.current = lang
            self.candidate = ""
            self.confirmed = 1
            return self.current
        self.candidate = lang
        self.confirmed = 0
        return self.current


class Assembler:
    def __init__(self, splitter, hold, max_words, clause=0):
        self.clause = int(clause)
        self.splitter = splitter
        self.hold = float(hold)
        self.max_words = int(max_words)
        self.text = ""
        self.lang = ""
        self.audio = []
        self.touched = 0.0

    def pending(self):
        return self.text

    def reset(self):
        self.text = ""
        self.lang = ""
        self.audio = []
        self.touched = 0.0

    def take_audio(self):
        if not self.audio:
            return None
        data = np.concatenate(self.audio)
        return data[-MAX_AUDIO:] if len(data) > MAX_AUDIO else data

    def package(self, pieces, lang, samples):
        out = []
        for index, piece in enumerate(pieces):
            out.append(Sentence(piece, lang, samples if index == 0 else None))
        return out

    def feed(self, text, lang, samples, now):
        text = (text or "").strip()
        if not text:
            return []
        out = []
        if self.text and lang != self.lang:
            out.extend(self.flush())
        self.lang = lang
        self.text = join(self.text, text)
        self.audio.append(samples)
        self.touched = now
        out.extend(self.cut())
        return out

    def cut(self):
        pieces = self.splitter.split(self.text)
        if not pieces:
            self.text = ""
            self.audio = []
            return []
        ready = list(pieces[:-1])
        last = pieces[-1]
        if ends_terminal(last) or weight(last) >= self.max_words or (self.clause and ends_clause(last) and weight(last) >= self.clause):
            ready.append(last)
            last = ""
        if not ready:
            return []
        samples = self.take_audio()
        self.text = last
        self.audio = self.audio[-1:] if last else []
        return self.package(ready, self.lang, samples)

    def due(self, now):
        if self.text and now - self.touched >= self.hold:
            return self.flush()
        return []

    def flush(self):
        if not self.text.strip():
            self.reset()
            return []
        pieces = self.splitter.split(self.text) or [self.text.strip()]
        samples = self.take_audio()
        lang = self.lang
        self.text = ""
        self.audio = []
        return self.package(pieces, lang, samples)
