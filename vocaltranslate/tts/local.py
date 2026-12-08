import re
import threading
from pathlib import Path

import numpy as np

from ..downloads import download, extract_tar, require
from ..languages import language_name
from ..dsp import OUTPUT_RATE, Resampler, float_to_pcm
from ..paths import sub_dir
from .base import Provider, TTSError

BASE_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/%s.tar.bz2"

CATALOG = {
    "en": "vits-piper-en_US-lessac-medium",
    "de": "vits-piper-de_DE-thorsten-medium",
    "es": "vits-piper-es_ES-davefx-medium",
    "fr": "vits-piper-fr_FR-siwis-medium",
    "it": "vits-piper-it_IT-paola-medium",
    "pt": "vits-piper-pt_BR-faber-medium",
    "nl": "vits-piper-nl_NL-pim-medium",
    "pl": "vits-piper-pl_PL-gosia-medium",
    "ru": "vits-piper-ru_RU-denis-medium",
    "uk": "vits-piper-uk_UA-ukrainian_tts-medium",
    "tr": "vits-piper-tr_TR-fahrettin-medium",
    "ar": "vits-piper-ar_JO-kareem-medium",
    "zh": "vits-piper-zh_CN-huayan-medium",
    "sv": "vits-piper-sv_SE-nst-medium",
    "nb": "vits-piper-no_NO-talesyntese-medium",
    "da": "vits-piper-da_DK-talesyntese-medium",
    "fi": "vits-piper-fi_FI-harri-medium",
    "cs": "vits-piper-cs_CZ-jirka-medium",
    "el": "vits-piper-el_GR-rapunzelina-low",
    "hu": "vits-piper-hu_HU-anna-medium",
    "ro": "vits-piper-ro_RO-mihai-medium",
    "vi": "vits-piper-vi_VN-vais1000-medium",
}

LOCK = threading.Lock()

SENTENCE_SPLIT = re.compile(r"(?<=[.!?。！？])\s*")


class LocalProvider(Provider):
    key = "local"
    label = "Local offline voice"

    def __init__(self, settings, target, status, override=""):
        super().__init__(settings, target, status, override)
        self.engine = None
        self.sid = 0
        self.speed = 1.0

    def model_name(self):
        setting = self.text("model")
        if setting and setting.lower() != "auto":
            return setting
        name = CATALOG.get(self.target)
        if name is None:
            raise TTSError(
                "There is no built-in local voice for this language. Choose an online voice provider "
                "or type a model name on the Voice page."
            )
        return name

    def locate(self, name):
        direct = Path(name)
        if direct.is_dir():
            return direct
        root = sub_dir("models") / "tts"
        root.mkdir(parents=True, exist_ok=True)
        folder = root / name
        if not list(folder.glob("*.onnx")):
            require("piper:" + self.target, "The local voice for %s" % language_name(self.target))
            archive = root / (name + ".tar.bz2")
            download(BASE_URL % name, archive, self.status)
            self.status("Unpacking the local voice ...")
            extract_tar(archive, root)
            try:
                archive.unlink()
            except Exception:
                pass
        if not list(folder.glob("*.onnx")):
            raise TTSError("The local voice '%s' could not be installed." % name)
        return folder

    def prepare(self):
        import sherpa_onnx

        folder = self.locate(self.model_name())
        models = sorted(item for item in folder.glob("*.onnx") if not item.name.endswith(".json"))
        tokens = folder / "tokens.txt"
        data = folder / "espeak-ng-data"
        if not models or not tokens.is_file():
            raise TTSError("The local voice folder is missing its model or tokens file.")
        vits = sherpa_onnx.OfflineTtsVitsModelConfig(
            model=str(models[0]),
            lexicon="",
            data_dir=str(data) if data.is_dir() else "",
            tokens=str(tokens),
        )
        model = sherpa_onnx.OfflineTtsModelConfig(vits=vits, num_threads=2, debug=False, provider="cpu")
        config = sherpa_onnx.OfflineTtsConfig(model=model, max_num_sentences=1)
        self.engine = sherpa_onnx.OfflineTts(config)
        try:
            self.sid = int(self.settings.get("speaker", 0))
        except Exception:
            self.sid = 0
        try:
            self.speed = float(self.settings.get("speed", 1.0))
        except Exception:
            self.speed = 1.0

    def stream(self, text):
        if self.engine is None:
            self.prepare()
        parts = [item.strip() for item in SENTENCE_SPLIT.split(text) if item.strip()] or [text]
        resampler = None
        for part in parts:
            with LOCK:
                audio = self.engine.generate(part, sid=self.sid, speed=self.speed)
            samples = np.asarray(audio.samples, dtype=np.float32)
            if len(samples) == 0:
                continue
            if resampler is None:
                resampler = Resampler(audio.sample_rate, OUTPUT_RATE)
            out = resampler.process(samples)
            if len(out):
                yield float_to_pcm(out)
