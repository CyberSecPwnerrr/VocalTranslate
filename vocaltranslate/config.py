import json
import os
import threading

from .paths import data_dir

DEFAULTS = {
    "target_language": "en",
    "source_language": "auto",
    "asr_engine": "sherpa-whisper",
    "whisper_size": "base",
    "fw_size": "base",
    "fw_device": "auto",
    "translation_engine": "argos",
    "latency": "balanced",
    "mode": "interpreter",
    "trigger": "auto",
    "speak_enabled": True,
    "mic_gain": 1.0,
    "noise_gate": 0.004,
    "glossary": "",
    "overlay": False,
    "overlay_pos": [0, 0],
    "hotkeys": {
        "enabled": False,
        "ptt": "f9",
        "mute": "f10",
        "stop_speech": "f11",
    },
    "changer": {
        "language": "auto",
        "voice_id": "",
        "voice_title": "",
    },
    "speaker": {
        "enabled": False,
        "device": "",
        "source_language": "auto",
        "target_language": "en",
        "speak": True,
        "output_device": "default",
        "overlay": True,
    },
    "catch_up": True,
    "sentence_model": "sat",
    "input_device": "default",
    "output_device": "auto",
    "monitor": False,
    "monitor_device": "default",
    "voice_provider": "fish",
    "speak_corrections": True,
    "skip_optional_deps": False,
    "tutorial_done": False,
    "reduce_motion": False,
    "lifetime": {},
    "check_updates": True,
    "auto_install_updates": False,
    "history_limit": 60,
    "fish": {
        "api_key": "",
        "voice_id": "",
        "model": "s2.1-pro-free",
        "voice_title": "",
        "speed": 1.0,
        "voices": {},
    },
    "elevenlabs": {
        "api_key": "",
        "voice_id": "JBFqnCBsd6RMkjVDRZzb",
        "model": "eleven_multilingual_v2",
    },
    "openai": {
        "api_key": "",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini-tts",
        "voice": "alloy",
    },
    "local": {
        "model": "auto",
        "speaker": 0,
        "speed": 1.0,
    },
}


def merge(base, extra):
    out = {}
    for key, value in base.items():
        incoming = extra.get(key) if isinstance(extra, dict) else None
        if isinstance(value, dict) and not value:
            out[key] = dict(incoming) if isinstance(incoming, dict) else {}
        elif isinstance(value, dict):
            out[key] = merge(value, incoming if isinstance(incoming, dict) else {})
        elif isinstance(extra, dict) and key in extra and type(incoming) is type(value):
            out[key] = incoming
        elif isinstance(extra, dict) and key in extra and isinstance(value, float) and isinstance(incoming, int) and not isinstance(incoming, bool):
            out[key] = float(incoming)
        else:
            out[key] = value
    return out


class Config:
    def __init__(self):
        self.path = data_dir() / "config.json"
        self.lock = threading.Lock()
        self.migrate()
        self.data = merge(DEFAULTS, self.read())

    def migrate(self):
        old = data_dir() / "settings.json"
        if old.is_file() and not self.path.is_file():
            try:
                os.replace(old, self.path)
            except Exception:
                pass

    def read(self):
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            return loaded if isinstance(loaded, dict) else {}
        except Exception:
            return {}

    def save(self):
        with self.lock:
            try:
                tmp = self.path.with_suffix(".tmp")
                tmp.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
                os.replace(tmp, self.path)
            except Exception:
                pass

    def section(self, name):
        return self.data[name]

    def set(self, key, value):
        self.data[key] = value
        self.save()

    def set_in(self, section, key, value, save=True):
        self.data[section][key] = value
        if save:
            self.save()
