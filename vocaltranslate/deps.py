import importlib
import importlib.util
import os
import site
import subprocess
import sys

from .paths import frozen


class Package:
    def __init__(self, key, module, spec, title, size, note, required, platform=None):
        self.key = key
        self.module = module
        self.spec = spec
        self.title = title
        self.size = size
        self.note = note
        self.required = required
        self.platform = platform


PACKAGES = [
    Package("pyqt", "PyQt6", "PyQt6>=6.6", "PyQt6", "70 MB", "The window toolkit. The app cannot open without it.", True),
    Package("numpy", "numpy", "numpy>=1.24", "NumPy", "20 MB", "Audio math used everywhere.", True),
    Package("sounddevice", "sounddevice", "sounddevice>=0.4.6", "SoundDevice", "1 MB", "Reads your microphone and plays the voice.", True),
    Package("requests", "requests", "requests>=2.31", "Requests", "1 MB", "Talks to the voice services and downloads models.", True),
    Package("sherpa", "sherpa_onnx", "sherpa-onnx>=1.10.30", "sherpa-onnx", "40 MB", "Speech recognition runtime for Whisper and SenseVoice.", True),
    Package("argos", "argostranslate", "argostranslate>=1.9", "Argos Translate", "30 MB", "The small offline translator.", True),
    Package("faster-whisper", "faster_whisper", "faster-whisper>=1.0", "faster-whisper", "5 MB", "Optional. Whisper on CTranslate2, the most accurate recognizer.", False),
    Package("ctranslate2", "ctranslate2", "ctranslate2>=4.0", "CTranslate2", "40 MB", "Optional. Runs faster-whisper and the NLLB translators.", False),
    Package("sentencepiece", "sentencepiece", "sentencepiece>=0.2", "SentencePiece", "3 MB", "Optional. Needed by the NLLB translators.", False),
    Package("wtpsplit-lite", "wtpsplit_lite", "wtpsplit-lite>=0.1", "wtpsplit-lite", "5 MB", "Optional. The small model that finds sentence endings.", False),
    Package("pynput", "pynput", "pynput>=1.7", "pynput", "1 MB", "Optional. Global hotkeys for push to talk and mute.", False),
    Package("pyaudiowpatch", "pyaudiowpatch", "pyaudiowpatch>=0.2.12", "PyAudioWPatch", "2 MB", "Optional. Captures what an app plays, for the second speaker.", False, "win32"),
]


SOFT = {"wtpsplit-lite", "pynput"}


def applies(package):
    return package.platform is None or sys.platform.startswith(package.platform)


def get(key):
    for package in PACKAGES:
        if package.key == key:
            return package
    return None


def present(package):
    try:
        return importlib.util.find_spec(package.module) is not None
    except Exception:
        return False


def missing(keys=None):
    if frozen():
        return []
    out = []
    for package in PACKAGES:
        if not applies(package):
            continue
        if keys is not None and package.key not in keys:
            continue
        if not present(package):
            out.append(package)
    return out


def qt_ready():
    return frozen() or present(get("pyqt"))


def for_config(data):
    keys = set()
    if data.get("asr_engine") == "faster-whisper":
        keys.update(["faster-whisper", "ctranslate2"])
    if data.get("mode") != "changer" and str(data.get("translation_engine", "")).startswith("nllb"):
        keys.update(["ctranslate2", "sentencepiece"])
    if data.get("sentence_model", "sat") == "sat":
        keys.add("wtpsplit-lite")
    if data.get("hotkeys", {}).get("enabled"):
        keys.add("pynput")
    speaker = data.get("speaker", {})
    if speaker.get("enabled") and str(speaker.get("device", "")).startswith("loopback:"):
        keys.add("pyaudiowpatch")
    return keys


def refresh_paths():
    importlib.invalidate_caches()
    try:
        user = site.getusersitepackages()
    except Exception:
        user = ""
    if user and os.path.isdir(user) and user not in sys.path:
        sys.path.append(user)


def install(package, status):
    command = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--no-input",
        package.spec,
    ]
    flags = 0x08000000 if sys.platform == "win32" else 0
    status("Downloading %s ..." % package.title)
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        creationflags=flags,
    )
    tail = []
    for line in process.stdout:
        line = line.strip()
        if not line:
            continue
        tail.append(line)
        tail = tail[-6:]
        status("%s: %s" % (package.title, line[:100]))
    code = process.wait()
    if code != 0:
        text = " ".join(tail)
        if "No module named pip" in text:
            raise RuntimeError("pip is not available in this Python install, so %s cannot be downloaded." % package.title)
        raise RuntimeError("%s could not be installed. %s" % (package.title, tail[-1] if tail else "pip failed."))
    refresh_paths()
    if not present(package):
        raise RuntimeError("%s was installed but cannot be found yet. Restart VocalTranslate." % package.title)
    return package.title
