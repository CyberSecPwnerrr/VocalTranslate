import glob
import os
from collections import OrderedDict

import numpy as np
import sherpa_onnx

from .downloads import download, extract_tar
from .dsp import INPUT_RATE
from .languages import whisper_code
from .paths import sub_dir

VAD_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx"
WHISPER_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-%s.tar.bz2"
SIZES = ["tiny", "base", "small"]


def clean_lang(raw):
    return (raw or "").replace("<|", "").replace("|>", "").strip().lower()


def models_dir():
    return sub_dir("models")


def ensure_vad(status):
    path = models_dir() / "silero_vad.onnx"
    if not path.is_file():
        download(VAD_URL, path, status)
    return str(path)


def ensure_whisper(size, status):
    folder = models_dir() / ("sherpa-onnx-whisper-" + size)
    if not glob.glob(str(folder / "*tokens.txt")):
        archive = models_dir() / ("whisper-%s.tar.bz2" % size)
        download(WHISPER_URL % size, archive, status)
        status("Unpacking the %s speech model ..." % size)
        extract_tar(archive, models_dir())
        try:
            archive.unlink()
        except Exception:
            pass
    if not glob.glob(str(folder / "*tokens.txt")):
        raise RuntimeError("The %s speech model is incomplete. Delete the data/models folder and try again." % size)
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
    raise FileNotFoundError("Missing Whisper %s file in %s" % (part, folder))


def build_vad(path):
    config = sherpa_onnx.VadModelConfig()
    config.silero_vad.model = path
    config.silero_vad.min_silence_duration = 0.45
    config.silero_vad.min_speech_duration = 0.25
    config.silero_vad.max_speech_duration = 15.0
    config.sample_rate = INPUT_RATE
    config.provider = "cpu"
    vad = sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=60)
    return vad, config.silero_vad.window_size


class Bundle:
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
            num_threads=4,
            decoding_method="greedy_search",
        )
        self.recognizers[lang] = recognizer
        while len(self.recognizers) > 3:
            self.recognizers.popitem(last=False)
        return recognizer

    def transcribe(self, samples, lang=""):
        recognizer = self.recognizer(lang)
        stream = recognizer.create_stream()
        stream.accept_waveform(INPUT_RATE, samples)
        recognizer.decode_stream(stream)
        return stream.result.text.strip()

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


class SpeechModels:
    def __init__(self, size, status):
        self.size = size if size in SIZES else "base"
        self.status = status
        self.bundles = {}
        self.main = self.bundle(self.size)

    def bundle(self, size):
        if size not in self.bundles:
            folder = ensure_whisper(size, self.status)
            self.status("Loading the %s speech model ..." % size)
            self.bundles[size] = Bundle(folder)
        return self.bundles[size]

    def transcribe(self, samples, lang=""):
        return self.main.transcribe(samples, lang)

    def detect(self, samples):
        return self.main.detect(samples)

    def second_opinion(self, samples):
        position = SIZES.index(self.size)
        alternative = SIZES[min(position + 1, len(SIZES) - 1)]
        bundle = self.bundle(alternative)
        probe = samples
        if alternative == self.size:
            silence = np.zeros(int(0.3 * INPUT_RATE), dtype=np.float32)
            probe = np.concatenate([silence, samples, silence])
        lang = bundle.detect(probe)
        text = bundle.transcribe(samples, whisper_code(lang) if lang else "")
        return text, lang
