import ctypes
import glob
import json
import os
import queue
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import tkinter as tk
import urllib.request
import zipfile
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText

import numpy as np
import requests
import sounddevice as sd
import sherpa_onnx

import argostranslate.package as argos_package
import argostranslate.translate as argos_translate

APP_TITLE = "Realtime Translator + Voice Changer + Virtual Mic"
SETTINGS_FILE = "translator_settings.json"
MODELS_DIR = "models"
INPUT_RATE = 16000
OUTPUT_RATE = 44100
FISH_URL = "https://api.fish.audio/v1/tts"
FISH_MODEL = "s2.1-pro-free"
VIRTUAL_MIC_NAME = "Translator"
VAD_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx"
WHISPER_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-%s.tar.bz2"
WHISPER_SIZES = ["tiny", "base", "small"]
CABLE_URL = "https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack43.zip"

LANGUAGES = {
    "English": "en",
    "German": "de",
    "Spanish": "es",
    "French": "fr",
    "Italian": "it",
    "Portuguese": "pt",
    "Dutch": "nl",
    "Polish": "pl",
    "Russian": "ru",
    "Ukrainian": "uk",
    "Turkish": "tr",
    "Arabic": "ar",
    "Hindi": "hi",
    "Japanese": "ja",
    "Korean": "ko",
    "Chinese (Simplified)": "zh",
    "Chinese (Traditional)": "zt",
    "Swedish": "sv",
    "Norwegian": "nb",
    "Danish": "da",
    "Finnish": "fi",
    "Czech": "cs",
    "Greek": "el",
    "Hungarian": "hu",
    "Romanian": "ro",
    "Indonesian": "id",
    "Vietnamese": "vi",
    "Thai": "th",
}

CODE_TO_NAME = {code: name for name, code in LANGUAGES.items()}
ARGOS_ALIASES = {"no": "nb", "nn": "nb", "iw": "he", "zh-cn": "zh", "zh-tw": "zt"}

DEFAULT_SETTINGS = {
    "fish_api_key": "",
    "fish_client_id": "",
    "whisper_size": "base",
    "target_name": "English",
    "monitor": False,
    "input": "Default microphone",
    "output": "Auto (virtual mic)",
    "monitor_device": "Default speakers",
}


def argos_code(code):
    code = (code or "").lower().strip()
    if code in ARGOS_ALIASES:
        return ARGOS_ALIASES[code]
    return code.split("-")[0]


def load_settings():
    settings = dict(DEFAULT_SETTINGS)
    if os.path.isfile(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            for key in DEFAULT_SETTINGS:
                if key in data:
                    settings[key] = data[key]
        except Exception:
            pass
    if os.environ.get("FISH_API_KEY") and not settings["fish_api_key"]:
        settings["fish_api_key"] = os.environ["FISH_API_KEY"]
    if os.environ.get("FISH_CLIENT_ID") and not settings["fish_client_id"]:
        settings["fish_client_id"] = os.environ["FISH_CLIENT_ID"]
    if settings["target_name"] not in LANGUAGES:
        settings["target_name"] = "English"
    return settings


def save_settings(settings):
    data = {key: settings[key] for key in DEFAULT_SETTINGS if key in settings}
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def list_devices(kind):
    result = []
    for index, dev in enumerate(sd.query_devices()):
        if dev["max_%s_channels" % kind] > 0:
            result.append("%d: %s" % (index, dev["name"]))
    return result


def device_index(text):
    if not text or ":" not in text:
        return None
    head = text.split(":", 1)[0]
    return int(head) if head.isdigit() else None


def download(url, dest, status):
    def progress(blocks, block_size, total):
        if total > 0:
            pct = min(100, int(blocks * block_size * 100 / total))
            status("Downloading %s ... %d%%" % (os.path.basename(dest), pct))

    urllib.request.urlretrieve(url, dest, progress)


def ensure_vad(status):
    os.makedirs(MODELS_DIR, exist_ok=True)
    path = os.path.join(MODELS_DIR, "silero_vad.onnx")
    if not os.path.isfile(path):
        download(VAD_URL, path, status)
    return path


def ensure_whisper(size, status):
    os.makedirs(MODELS_DIR, exist_ok=True)
    folder = os.path.join(MODELS_DIR, "sherpa-onnx-whisper-" + size)
    if not glob.glob(os.path.join(folder, "*tokens.txt")):
        archive = os.path.join(MODELS_DIR, "whisper-%s.tar.bz2" % size)
        download(WHISPER_URL % size, archive, status)
        status("Extracting speech model ...")
        with tarfile.open(archive, "r:bz2") as tar:
            try:
                tar.extractall(MODELS_DIR, filter="data")
            except TypeError:
                tar.extractall(MODELS_DIR)
        os.remove(archive)
    return folder


def pick_whisper_file(folder, part):
    int8 = sorted(glob.glob(os.path.join(folder, "*%s*int8.onnx" % part)))
    if int8:
        return int8[0]
    plain = [
        p
        for p in sorted(glob.glob(os.path.join(folder, "*%s*.onnx" % part)))
        if not p.endswith("int8.onnx")
    ]
    if plain:
        return plain[0]
    raise FileNotFoundError("Missing whisper %s file" % part)


def build_recognizer(folder):
    tokens = sorted(glob.glob(os.path.join(folder, "*tokens.txt")))[0]
    return sherpa_onnx.OfflineRecognizer.from_whisper(
        encoder=pick_whisper_file(folder, "encoder"),
        decoder=pick_whisper_file(folder, "decoder"),
        tokens=tokens,
        language="",
        task="transcribe",
        num_threads=4,
        decoding_method="greedy_search",
    )


def build_language_id(folder):
    config = sherpa_onnx.SpokenLanguageIdentificationConfig(
        whisper=sherpa_onnx.SpokenLanguageIdentificationWhisperConfig(
            encoder=pick_whisper_file(folder, "encoder"),
            decoder=pick_whisper_file(folder, "decoder"),
        ),
        num_threads=2,
        debug=False,
        provider="cpu",
    )
    return sherpa_onnx.SpokenLanguageIdentification(config)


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


class Resampler:
    def __init__(self, source_rate, target_rate):
        self.same = source_rate == target_rate
        self.step = source_rate / float(target_rate)
        self.pos = 0.0
        self.tail = np.zeros(0, dtype=np.float32)

    def process(self, samples):
        if self.same:
            return samples
        data = np.concatenate([self.tail, samples])
        n = len(data)
        if n < 2 or (n - 1) < self.pos:
            self.tail = data
            return np.zeros(0, dtype=np.float32)
        count = int(np.floor((n - 1 - self.pos) / self.step)) + 1
        idx = self.pos + np.arange(count) * self.step
        out = np.interp(idx, np.arange(n), data).astype(np.float32)
        next_pos = self.pos + count * self.step
        drop = int(np.floor(next_pos))
        self.tail = data[drop:]
        self.pos = next_pos - drop
        return out


class LocalTranslator:
    def __init__(self, status):
        self.status = status
        self.index_ready = False
        self.failed = set()

    def refresh_index(self):
        if not self.index_ready:
            argos_package.update_package_index()
            self.index_ready = True

    def supports_target(self, dst):
        try:
            self.refresh_index()
            packages = argos_package.get_available_packages()
        except Exception:
            return True
        if not packages:
            return True
        return any(p.to_code == dst for p in packages)

    def pair(self, src, dst):
        languages = argos_translate.get_installed_languages()
        source = next((l for l in languages if l.code == src), None)
        target = next((l for l in languages if l.code == dst), None)
        if source is None or target is None:
            return None
        return source.get_translation(target)

    def install(self, src, dst):
        try:
            self.refresh_index()
        except Exception as exc:
            raise RuntimeError("Could not reach the translation model index: %s" % exc)
        for package in argos_package.get_available_packages():
            if package.from_code == src and package.to_code == dst:
                self.status("Downloading offline translation model %s -> %s ..." % (src, dst))
                argos_package.install_from_path(package.download())
                return True
        return False

    def ensure(self, src, dst):
        if self.pair(src, dst) is not None:
            return True
        if (src, dst) in self.failed:
            return False
        if self.install(src, dst) and self.pair(src, dst) is not None:
            return True
        self.failed.add((src, dst))
        return False

    def translate(self, text, src, dst):
        if src == dst:
            return text
        if self.ensure(src, dst):
            result = self.pair(src, dst).translate(text)
        elif src != "en" and dst != "en" and self.ensure(src, "en") and self.ensure("en", dst):
            middle = self.pair(src, "en").translate(text)
            result = self.pair("en", dst).translate(middle)
        else:
            raise RuntimeError("No offline translation model for %s -> %s" % (src, dst))
        result = (result or "").strip()
        if not result:
            raise RuntimeError("Empty translation")
        return result


def refresh_audio():
    try:
        sd._terminate()
        sd._initialize()
    except Exception:
        pass


def find_cable():
    if sys.platform == "win32":
        hints = ["CABLE Input"]
    elif sys.platform == "darwin":
        hints = ["BlackHole"]
    else:
        return None
    for hint in hints:
        for index, dev in enumerate(sd.query_devices()):
            if hint.lower() in dev["name"].lower() and dev["max_output_channels"] > 0:
                return index
    return None


def install_vb_cable(status):
    os.makedirs(MODELS_DIR, exist_ok=True)
    archive = os.path.join(MODELS_DIR, "vbcable.zip")
    folder = os.path.join(MODELS_DIR, "vbcable")
    download(CABLE_URL, archive, status)
    status("Extracting virtual audio cable ...")
    with zipfile.ZipFile(archive) as z:
        z.extractall(folder)
    os.remove(archive)
    arch = (os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE") or "").lower()
    exe = "VBCABLE_Setup_x64.exe" if "64" in arch else "VBCABLE_Setup.exe"
    path = os.path.abspath(os.path.join(folder, exe))
    if not os.path.isfile(path):
        raise FileNotFoundError("Installer not found: " + path)
    status("Installing virtual audio cable (approve the administrator prompt) ...")
    result = ctypes.windll.shell32.ShellExecuteW(None, "runas", path, "-i -h", os.path.dirname(path), 0)
    if result <= 32:
        raise RuntimeError("Administrator approval was denied, the virtual audio cable was not installed.")
    deadline = time.time() + 90
    while time.time() < deadline:
        time.sleep(3)
        refresh_audio()
        if find_cable() is not None:
            return
    raise RuntimeError(
        "VB-Cable was installed but the device has not appeared yet. Restart Windows once, then press Start again."
    )


def install_blackhole(status):
    if shutil.which("brew") is None:
        raise RuntimeError("Homebrew was not found. Install BlackHole manually from https://existential.audio/blackhole/")
    status("Opening Terminal to install BlackHole ...")
    script = 'tell application "Terminal" to do script "brew install --cask blackhole-2ch"'
    subprocess.run(["osascript", "-e", script], check=False)
    raise RuntimeError(
        "Finish the BlackHole installation in the Terminal window, restart your Mac if asked, then start this app again."
    )


def install_cable(status):
    if sys.platform == "win32":
        install_vb_cable(status)
    elif sys.platform == "darwin":
        install_blackhole(status)


class VirtualMic:
    def __init__(self):
        self.modules = []
        self.device = None
        self.hint = ""

    def pactl(self, *args):
        return subprocess.run(
            ["pactl", *args], capture_output=True, text=True, check=True
        ).stdout.strip()

    def setup_linux(self):
        name = VIRTUAL_MIC_NAME
        if name not in self.pactl("list", "short", "sinks"):
            self.modules.append(
                self.pactl(
                    "load-module",
                    "module-null-sink",
                    "sink_name=" + name,
                    "sink_properties=device.description=" + name,
                )
            )
        if name + "Mic" not in self.pactl("list", "short", "sources"):
            self.modules.append(
                self.pactl(
                    "load-module",
                    "module-remap-source",
                    "master=%s.monitor" % name,
                    "source_name=%sMic" % name,
                    "source_properties=device.description=%s" % name,
                )
            )
        os.environ["PULSE_SINK"] = name
        for index, dev in enumerate(sd.query_devices()):
            if dev["name"].lower() == "pulse" and dev["max_output_channels"] > 0:
                self.device = index
                break
        self.hint = "Virtual microphone ready: choose '%s' as microphone in your app." % name

    def setup_other(self):
        index = find_cable()
        if index is None:
            raise RuntimeError(
                "No virtual audio cable found. Install VB-Cable (Windows) or BlackHole (macOS), "
                "or pick an output device manually."
            )
        self.device = index
        if sys.platform == "win32":
            self.hint = "Virtual microphone ready: choose 'CABLE Output (VB-Audio Virtual Cable)' in your app."
        else:
            self.hint = "Virtual microphone ready: choose 'BlackHole' as microphone in your app."

    def setup(self, manual_index):
        if manual_index is not None:
            self.device = manual_index
            self.hint = "Using the selected output device as the virtual microphone source."
            return
        if sys.platform.startswith("linux"):
            self.setup_linux()
        else:
            self.setup_other()

    def close(self):
        for module in reversed(self.modules):
            try:
                self.pactl("unload-module", module)
            except Exception:
                pass
        self.modules = []


class Player:
    def __init__(self, device, rate):
        self.q = queue.Queue()
        self.alive = True
        self.stream = sd.RawOutputStream(
            samplerate=rate, channels=1, dtype="int16", device=device, latency="low"
        )
        self.stream.start()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        while self.alive:
            try:
                data = self.q.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                self.stream.write(data)
            except Exception:
                pass

    def push(self, data):
        self.q.put(data)

    def close(self):
        self.alive = False
        self.thread.join(timeout=1.5)
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass


def fish_tts(api_key, voice_id, text):
    headers = {
        "Authorization": "Bearer " + api_key,
        "Content-Type": "application/json",
        "model": FISH_MODEL,
    }
    body = {
        "text": text,
        "format": "pcm",
        "sample_rate": OUTPUT_RATE,
        "latency": "balanced",
        "normalize": True,
        "chunk_length": 200,
    }
    if voice_id:
        body["reference_id"] = voice_id
    with requests.post(FISH_URL, json=body, headers=headers, stream=True, timeout=60) as response:
        if response.status_code != 200:
            raise RuntimeError("Fish Audio %d: %s" % (response.status_code, response.text[:300]))
        for chunk in response.iter_content(chunk_size=4096):
            if chunk:
                yield chunk


def clean_lang(raw):
    return (raw or "").replace("<|", "").replace("|>", "").strip().lower()


class Engine:
    def __init__(self, settings, ui_q):
        self.settings = settings
        self.ui_q = ui_q
        self.stop_event = threading.Event()
        self.audio_q = queue.Queue()
        self.text_q = queue.Queue()
        self.players = []
        self.vmic = VirtualMic()
        self.input_stream = None
        self.threads = []
        self.recognizer = None
        self.language_id = None
        self.translator = None
        self.vad = None
        self.window = 512
        self.resampler = None

    def post(self, kind, value=""):
        self.ui_q.put((kind, value))

    def status(self, message):
        self.post("status", message)

    def start(self):
        threading.Thread(target=self.boot, daemon=True).start()

    def boot(self):
        try:
            if self.settings.get("install_cable"):
                self.status("Preparing virtual audio cable ...")
                install_cable(self.status)
            self.status("Setting up virtual microphone ...")
            self.vmic.setup(device_index(self.settings["output"]))

            vad_path = ensure_vad(self.status)
            folder = ensure_whisper(self.settings["whisper_size"], self.status)
            self.status("Loading speech models ...")
            self.recognizer = build_recognizer(folder)
            self.language_id = build_language_id(folder)
            self.vad, self.window = build_vad(vad_path)

            target = LANGUAGES[self.settings["target_name"]]
            self.translator = LocalTranslator(self.status)
            self.status("Checking offline translation models ...")
            if not self.translator.supports_target(target):
                raise RuntimeError(
                    "No offline translation model is available for %s." % self.settings["target_name"]
                )
            if target != "en":
                self.translator.ensure("en", target)

            self.players = [Player(self.vmic.device, OUTPUT_RATE)]
            if self.settings["monitor"]:
                self.players.append(Player(device_index(self.settings["monitor_device"]), OUTPUT_RATE))

            self.threads = [
                threading.Thread(target=self.asr_loop, daemon=True),
                threading.Thread(target=self.speak_loop, daemon=True),
            ]
            for t in self.threads:
                t.start()

            input_dev = device_index(self.settings["input"])
            info = sd.query_devices(input_dev, "input")
            native_rate = int(info["default_samplerate"])
            self.resampler = Resampler(native_rate, INPUT_RATE)
            self.input_stream = sd.InputStream(
                samplerate=native_rate,
                channels=1,
                dtype="float32",
                blocksize=int(native_rate * 0.1),
                device=input_dev,
                callback=self.on_audio,
            )
            self.input_stream.start()
            self.post("log", self.vmic.hint)
            self.status("Listening ...")
            self.post("running", True)
        except Exception as exc:
            self.post("error", str(exc))
            self.shutdown()
            self.post("running", False)

    def on_audio(self, indata, frames, time_info, status):
        out = self.resampler.process(np.ascontiguousarray(indata[:, 0], dtype=np.float32))
        if len(out):
            self.audio_q.put(out)

    def detect_language(self, segment):
        stream = self.language_id.create_stream()
        stream.accept_waveform(INPUT_RATE, segment)
        return clean_lang(self.language_id.compute(stream))

    def asr_loop(self):
        pending = np.zeros(0, dtype=np.float32)
        while not self.stop_event.is_set():
            try:
                chunk = self.audio_q.get(timeout=0.2)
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
                try:
                    stream = self.recognizer.create_stream()
                    stream.accept_waveform(INPUT_RATE, segment)
                    self.recognizer.decode_stream(stream)
                    text = stream.result.text.strip()
                    if len(text) < 2:
                        continue
                    lang = self.detect_language(segment)
                except Exception as exc:
                    self.post("log", "Recognition error: %s" % exc)
                    continue
                self.text_q.put((text, lang))

    def speak_loop(self):
        target = LANGUAGES[self.settings["target_name"]]
        api_key = self.settings["fish_api_key"]
        voice_id = self.settings["fish_client_id"]
        while not self.stop_event.is_set():
            try:
                text, lang = self.text_q.get(timeout=0.2)
            except queue.Empty:
                continue
            if not lang:
                self.post("log", "Language not detected, skipped: %s" % text)
                continue
            source = argos_code(lang)
            lang_name = CODE_TO_NAME.get(source, lang)
            self.post("lang", lang_name)
            if source == target:
                output = text
            else:
                try:
                    output = self.translator.translate(text, source, target)
                except Exception as exc:
                    self.post("log", "Translation error (%s): %s" % (lang_name, exc))
                    self.status("Listening ...")
                    continue
                self.status("Listening ...")
            self.post("log", "[%s] %s\n    -> %s" % (lang_name, text, output))
            buffer = b""
            try:
                for chunk in fish_tts(api_key, voice_id, output):
                    buffer += chunk
                    usable = len(buffer) - (len(buffer) % 2)
                    if usable:
                        data = buffer[:usable]
                        buffer = buffer[usable:]
                        for player in self.players:
                            player.push(data)
            except Exception as exc:
                self.post("log", "Fish Audio error: %s" % exc)

    def shutdown(self):
        self.stop_event.set()
        if self.input_stream is not None:
            try:
                self.input_stream.stop()
                self.input_stream.close()
            except Exception:
                pass
            self.input_stream = None
        for t in self.threads:
            t.join(timeout=1.5)
        for player in self.players:
            player.close()
        self.players = []
        self.vmic.close()

    def stop(self):
        threading.Thread(target=self.stop_worker, daemon=True).start()

    def stop_worker(self):
        self.shutdown()
        self.post("status", "Stopped")
        self.post("running", False)


class App:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("780x640")
        self.root.minsize(700, 560)
        self.settings = load_settings()
        self.ui_q = queue.Queue()
        self.engine = None
        self.running = False
        self.build_ui()
        self.refresh_devices()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(100, self.poll)

    def build_ui(self):
        frame = ttk.Frame(self.root, padding=12)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)

        self.var_key = tk.StringVar(value=self.settings["fish_api_key"])
        self.var_voice = tk.StringVar(value=self.settings["fish_client_id"])
        self.var_target = tk.StringVar(value=self.settings["target_name"])
        self.var_size = tk.StringVar(value=self.settings["whisper_size"])
        self.var_input = tk.StringVar(value=self.settings["input"])
        self.var_output = tk.StringVar(value=self.settings["output"])
        self.var_monitor = tk.BooleanVar(value=self.settings["monitor"])
        self.var_monitor_dev = tk.StringVar(value=self.settings["monitor_device"])
        self.var_status = tk.StringVar(value="Idle")
        self.var_lang = tk.StringVar(value="-")

        row = 0
        ttk.Label(frame, text="Fish Audio API key").grid(row=row, column=0, sticky="w", pady=4)
        self.entry_key = ttk.Entry(frame, textvariable=self.var_key, show="*")
        self.entry_key.grid(row=row, column=1, sticky="ew", pady=4)
        row += 1
        ttk.Label(frame, text="Fish Audio voice / client ID").grid(row=row, column=0, sticky="w", pady=4)
        self.entry_voice = ttk.Entry(frame, textvariable=self.var_voice)
        self.entry_voice.grid(row=row, column=1, sticky="ew", pady=4)
        row += 1
        ttk.Label(frame, text="Translate into").grid(row=row, column=0, sticky="w", pady=4)
        self.combo_target = ttk.Combobox(
            frame, textvariable=self.var_target, values=list(LANGUAGES.keys()), state="readonly"
        )
        self.combo_target.grid(row=row, column=1, sticky="ew", pady=4)
        row += 1
        ttk.Label(frame, text="Recognition model").grid(row=row, column=0, sticky="w", pady=4)
        self.combo_size = ttk.Combobox(
            frame, textvariable=self.var_size, values=WHISPER_SIZES, state="readonly"
        )
        self.combo_size.grid(row=row, column=1, sticky="ew", pady=4)
        row += 1
        ttk.Label(frame, text="Microphone").grid(row=row, column=0, sticky="w", pady=4)
        self.combo_input = ttk.Combobox(frame, textvariable=self.var_input, state="readonly")
        self.combo_input.grid(row=row, column=1, sticky="ew", pady=4)
        row += 1
        ttk.Label(frame, text="Virtual mic output").grid(row=row, column=0, sticky="w", pady=4)
        self.combo_output = ttk.Combobox(frame, textvariable=self.var_output, state="readonly")
        self.combo_output.grid(row=row, column=1, sticky="ew", pady=4)
        row += 1
        self.check_monitor = ttk.Checkbutton(
            frame, text="Also play translation on my speakers", variable=self.var_monitor
        )
        self.check_monitor.grid(row=row, column=0, sticky="w", pady=4)
        self.combo_monitor = ttk.Combobox(frame, textvariable=self.var_monitor_dev, state="readonly")
        self.combo_monitor.grid(row=row, column=1, sticky="ew", pady=4)
        row += 1

        bar = ttk.Frame(frame)
        bar.grid(row=row, column=0, columnspan=2, sticky="ew", pady=10)
        bar.columnconfigure(2, weight=1)
        self.button = ttk.Button(bar, text="Start", command=self.toggle, width=14)
        self.button.grid(row=0, column=0, padx=(0, 8))
        self.button_refresh = ttk.Button(bar, text="Refresh devices", command=self.refresh_devices)
        self.button_refresh.grid(row=0, column=1)
        ttk.Label(bar, text="Detected language:").grid(row=0, column=3, padx=(8, 4))
        ttk.Label(bar, textvariable=self.var_lang, font=("TkDefaultFont", 10, "bold")).grid(row=0, column=4)
        row += 1

        ttk.Label(frame, textvariable=self.var_status).grid(row=row, column=0, columnspan=2, sticky="w")
        row += 1

        self.log = ScrolledText(frame, height=16, state="disabled", wrap="word")
        self.log.grid(row=row, column=0, columnspan=2, sticky="nsew", pady=(8, 0))
        frame.rowconfigure(row, weight=1)

    def refresh_devices(self):
        refresh_audio()
        inputs = ["Default microphone"] + list_devices("input")
        outputs = list_devices("output")
        self.combo_input["values"] = inputs
        self.combo_output["values"] = ["Auto (virtual mic)"] + outputs
        self.combo_monitor["values"] = ["Default speakers"] + outputs
        if self.var_input.get() not in inputs:
            self.var_input.set("Default microphone")
        if self.var_output.get() not in self.combo_output["values"]:
            self.var_output.set("Auto (virtual mic)")
        if self.var_monitor_dev.get() not in self.combo_monitor["values"]:
            self.var_monitor_dev.set("Default speakers")

    def collect(self):
        return {
            "fish_api_key": self.var_key.get().strip(),
            "fish_client_id": self.var_voice.get().strip(),
            "whisper_size": self.var_size.get(),
            "target_name": self.var_target.get(),
            "monitor": bool(self.var_monitor.get()),
            "input": self.var_input.get(),
            "output": self.var_output.get(),
            "monitor_device": self.var_monitor_dev.get(),
        }

    def set_controls(self, enabled):
        state = "normal" if enabled else "disabled"
        readonly = "readonly" if enabled else "disabled"
        self.entry_key.configure(state=state)
        self.entry_voice.configure(state=state)
        for combo in (
            self.combo_target,
            self.combo_size,
            self.combo_input,
            self.combo_output,
            self.combo_monitor,
        ):
            combo.configure(state=readonly)
        self.check_monitor.configure(state=state)
        self.button_refresh.configure(state=state)

    def toggle(self):
        if self.running or self.engine is not None:
            self.button.configure(state="disabled")
            self.var_status.set("Stopping ...")
            self.engine.stop()
            return
        settings = self.collect()
        if not settings["fish_api_key"]:
            messagebox.showerror(APP_TITLE, "Please enter your Fish Audio API key.")
            return
        save_settings(settings)
        self.settings = dict(settings)
        if (
            sys.platform in ("win32", "darwin")
            and device_index(settings["output"]) is None
            and find_cable() is None
        ):
            name = "VB-Cable" if sys.platform == "win32" else "BlackHole"
            if not messagebox.askyesno(
                APP_TITLE,
                "A virtual audio cable (%s) is needed to create the virtual microphone, "
                "and it is not installed yet.\n\nDownload and install it now? "
                "You will be asked for administrator permission." % name,
            ):
                return
            settings["install_cable"] = True
        self.set_controls(False)
        self.button.configure(state="disabled")
        self.var_lang.set("-")
        self.engine = Engine(settings, self.ui_q)
        self.engine.start()

    def append_log(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def poll(self):
        try:
            while True:
                kind, value = self.ui_q.get_nowait()
                if kind == "log":
                    self.append_log(value)
                elif kind == "status":
                    self.var_status.set(value)
                elif kind == "lang":
                    self.var_lang.set(value)
                elif kind == "error":
                    self.append_log("Error: " + value)
                    self.var_status.set("Error")
                    messagebox.showerror(APP_TITLE, value)
                elif kind == "running":
                    self.running = bool(value)
                    if self.running:
                        self.button.configure(text="Stop", state="normal")
                    else:
                        self.engine = None
                        self.button.configure(text="Start", state="normal")
                        self.set_controls(True)
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def on_close(self):
        try:
            save_settings(self.collect())
        except Exception:
            pass
        if self.engine is not None:
            self.engine.shutdown()
        self.root.destroy()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()