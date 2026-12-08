import glob
import os
from collections import OrderedDict

import numpy as np
import sherpa_onnx

from .ct2util import resolve_device
from .downloads import download, extract_tar, require
from .perf import cpu_threads
from .dsp import INPUT_RATE
from .hf import fetch_repo, ready
from .languages import argos_code, whisper_code
from .paths import sub_dir

VAD_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx"
WHISPER_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-%s.tar.bz2"
SENSE_NAME = "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17"
SENSE_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/%s.tar.bz2" % SENSE_NAME
SENSE_LANGS = {"zh", "en", "ja", "ko"}

SIZES = ["tiny", "base", "small"]
FW_REPOS = {
    "tiny": "Systran/faster-whisper-tiny",
    "base": "Systran/faster-whisper-base",
    "small": "Systran/faster-whisper-small",
    "medium": "Systran/faster-whisper-medium",
    "large-v3-turbo": "deepdml/faster-whisper-large-v3-turbo-ct2",
}
FW_SIZES = list(FW_REPOS.keys())


class Result:
    __slots__ = ("text", "lang", "candidates")

    def __init__(self, text="", lang="", candidates=None):
        self.text = text
        self.lang = lang
        self.candidates = candidates or []


def clean_lang(raw):
    value = (raw or "").replace("<|", "").replace("|>", "").strip().lower()
    return "" if value in ("nospeech", "unknown") else value


def models_dir():
    return sub_dir("models")


def ensure_vad(status):
    path = models_dir() / "silero_vad.onnx"
    if not path.is_file():
        require("vad", "The voice activity detector")
        download(VAD_URL, path, status)
    return str(path)


def build_vad(path, min_silence, max_speech):
    config = sherpa_onnx.VadModelConfig()
    config.silero_vad.model = path
    config.silero_vad.min_silence_duration = float(min_silence)
    config.silero_vad.min_speech_duration = 0.2
    config.silero_vad.max_speech_duration = float(max_speech)
    config.sample_rate = INPUT_RATE
    config.provider = "cpu"
    vad = sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=60)
    return vad, config.silero_vad.window_size


def has_archive(name):
    return bool(glob.glob(str(models_dir() / name / "*tokens.txt")))


def ensure_archive(name, url, status, key="", label=""):
    folder = models_dir() / name
    if not glob.glob(str(folder / "*tokens.txt")):
        require(key or name, label or name)
        archive = models_dir() / (name + ".tar.bz2")
        download(url, archive, status)
        status("Unpacking the speech model ...")
        extract_tar(archive, models_dir())
        try:
            archive.unlink()
        except Exception:
            pass
    if not glob.glob(str(folder / "*tokens.txt")):
        raise RuntimeError("The speech model %s is incomplete. Delete the data/models folder and try again." % name)
    return str(folder)


def pick(folder, part):
    int8 = sorted(glob.glob(os.path.join(folder, "*%s*int8.onnx" % part)))
    if int8:
        return int8[0]
    plain = [
        item
        for item in sorted(glob.glob(os.path.join(folder, "*%s*.onnx" % part)))
        if not item.endswith("int8.onnx")
    ]
    if plain:
        return plain[0]
    raise FileNotFoundError("Missing %s file in %s" % (part, folder))


def run_offline(recognizer, samples):
    stream = recognizer.create_stream()
    stream.accept_waveform(INPUT_RATE, samples)
    recognizer.decode_stream(stream)
    return stream.result


class WhisperBundle:
    def __init__(self, folder):
        self.encoder = pick(folder, "encoder")
        self.decoder = pick(folder, "decoder")
        self.tokens = sorted(glob.glob(os.path.join(folder, "*tokens.txt")))[0]
        self.recognizers = OrderedDict()
        self.langid = None

    def recognizer(self, lang):
        if lang in self.recognizers:
            self.recognizers.move_to_end(lang)
            return self.recognizers[lang]
        recognizer = sherpa_onnx.OfflineRecognizer.from_whisper(
            encoder=self.encoder,
            decoder=self.decoder,
            tokens=self.tokens,
            language=lang,
            task="transcribe",
            num_threads=cpu_threads(),
            decoding_method="greedy_search",
        )
        self.recognizers[lang] = recognizer
        while len(self.recognizers) > 3:
            self.recognizers.popitem(last=False)
        return recognizer

    def transcribe(self, samples, lang=""):
        return run_offline(self.recognizer(lang), samples).text.strip()

    def detect(self, samples):
        if self.langid is None:
            config = sherpa_onnx.SpokenLanguageIdentificationConfig(
                whisper=sherpa_onnx.SpokenLanguageIdentificationWhisperConfig(
                    encoder=self.encoder,
                    decoder=self.decoder,
                ),
                num_threads=2,
                debug=False,
                provider="cpu",
            )
            self.langid = sherpa_onnx.SpokenLanguageIdentification(config)
        stream = self.langid.create_stream()
        stream.accept_waveform(INPUT_RATE, samples)
        return clean_lang(self.langid.compute(stream))


class SherpaWhisper:
    key = "sherpa-whisper"

    def __init__(self, size, status):
        self.size = size if size in SIZES else "base"
        self.status = status
        self.label = "Whisper %s on sherpa-onnx" % self.size
        self.bundles = {}
        self.main = self.bundle(self.size)

    def bundle(self, size):
        if size not in self.bundles:
            folder = ensure_archive(
                "sherpa-onnx-whisper-" + size, WHISPER_URL % size, self.status, "sw:" + size, "The %s Whisper speech model" % size
            )
            self.status("Loading the %s speech model ..." % size)
            self.bundles[size] = WhisperBundle(folder)
        return self.bundles[size]

    def analyze(self, samples, hint="", context=""):
        code = whisper_code(hint) if hint else ""
        if code:
            return Result(self.main.transcribe(samples, code), argos_code(hint))
        lang = self.main.detect(samples)
        text = self.main.transcribe(samples, whisper_code(lang) if lang else "")
        return Result(text, lang)

    def second_opinion(self, samples, avoid=""):
        position = SIZES.index(self.size)
        alternative = SIZES[min(position + 1, len(SIZES) - 1)]
        if alternative != self.size and not has_archive("sherpa-onnx-whisper-" + alternative):
            alternative = self.size
        bundle = self.bundle(alternative)
        probe = samples
        if alternative == self.size:
            silence = np.zeros(int(0.3 * INPUT_RATE), dtype=np.float32)
            probe = np.concatenate([silence, samples, silence])
        lang = bundle.detect(probe)
        text = bundle.transcribe(samples, whisper_code(lang) if lang else "")
        return Result(text, lang)


class SherpaSenseVoice:
    key = "sherpa-sensevoice"

    def __init__(self, status):
        self.status = status
        self.label = "SenseVoice on sherpa-onnx"
        folder = ensure_archive(SENSE_NAME, SENSE_URL, status, "sense", "The SenseVoice speech model")
        int8 = sorted(glob.glob(os.path.join(folder, "model*int8.onnx")))
        plain = sorted(glob.glob(os.path.join(folder, "model.onnx")))
        found = int8 or plain
        if not found:
            raise FileNotFoundError("The SenseVoice model file is missing.")
        self.model = found[0]
        self.tokens = sorted(glob.glob(os.path.join(folder, "*tokens.txt")))[0]
        self.recognizers = {}
        status("Loading the SenseVoice model ...")
        self.recognizer("")

    def recognizer(self, lang):
        if lang not in self.recognizers:
            self.recognizers[lang] = sherpa_onnx.OfflineRecognizer.from_sense_voice(
                model=self.model,
                tokens=self.tokens,
                num_threads=cpu_threads(),
                use_itn=True,
                language=lang,
            )
        return self.recognizers[lang]

    def analyze(self, samples, hint="", context=""):
        code = argos_code(hint) if hint else ""
        code = code if code in SENSE_LANGS else ""
        result = run_offline(self.recognizer(code), samples)
        detected = argos_code(clean_lang(getattr(result, "lang", "")))
        return Result(result.text.strip(), detected or code)

    def second_opinion(self, samples, avoid=""):
        return self.analyze(samples, "")


class FasterWhisper:
    key = "faster-whisper"

    def __init__(self, size, device, status):
        from faster_whisper import WhisperModel

        self.size = size if size in FW_REPOS else "base"
        self.label = "Whisper %s on CTranslate2" % self.size
        folder = models_dir() / ("ct2-whisper-" + self.size)
        if not ready(folder):
            require("fw:" + self.size, "The %s Whisper model (CTranslate2)" % self.size)
            status("Downloading the %s Whisper model. Larger ones take a few minutes ..." % self.size)
            fetch_repo(FW_REPOS[self.size], folder, status)
        target, compute = resolve_device(device, status)
        status("Loading the %s Whisper model on %s ..." % (self.size, target.upper()))
        self.model = WhisperModel(str(folder), device=target, compute_type=compute, cpu_threads=cpu_threads())

    def analyze(self, samples, hint="", context=""):
        language = (whisper_code(hint) or None) if hint else None
        segments, info = self.model.transcribe(
            samples,
            language=language,
            beam_size=int(getattr(self, "beam", 1)),
            best_of=1,
            temperature=0.0,
            initial_prompt=(context[-200:] if context else None),
            condition_on_previous_text=False,
            without_timestamps=True,
            vad_filter=False,
        )
        text = " ".join(segment.text.strip() for segment in segments).strip()
        probabilities = getattr(info, "all_language_probs", None)
        candidates = []
        if probabilities:
            ranked = sorted(((argos_code(code), float(value)) for code, value in probabilities), key=lambda item: -item[1])
            candidates = ranked[:4]
        return Result(text, argos_code(info.language or hint or ""), candidates)

    def second_opinion(self, samples, avoid=""):
        first = self.analyze(samples, "")
        if first.lang and first.lang != argos_code(avoid):
            return first
        for code, value in first.candidates:
            if code and code != argos_code(avoid) and code != first.lang:
                return self.analyze(samples, code)
        return first


def package_present(name):
    import importlib.util

    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def build(data, status):
    engine = data.get("asr_engine", "sherpa-whisper")
    if engine == "sherpa-sensevoice":
        return SherpaSenseVoice(status)
    if engine == "faster-whisper":
        if not package_present("faster_whisper"):
            raise RuntimeError("The faster-whisper package is not installed. Run: pip install faster-whisper")
        return FasterWhisper(data.get("fw_size", "base"), data.get("fw_device", "auto"), status)
    return SherpaWhisper(data.get("whisper_size", "base"), status)
