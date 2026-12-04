import json
import os
import threading

from .paths import data_dir

DEFAULTS = {
    "target_language": "en",
    "source_language": "auto",
    "whisper_size": "base",
    "input_device": "default",
    "output_device": "auto",
    "monitor": False,
    "monitor_device": "default",
    "voice_provider": "fish",
    "speak_corrections": True,
    "check_updates": True,
    "auto_install_updates": False,
    "history_limit": 60,
    "fish": {
        "api_key": "",
        "voice_id": "",
        "model": "s2.1-pro-free",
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
        if isinstance(value, dict):
            out[key] = merge(value, incoming if isinstance(incoming, dict) else {})
        elif isinstance(extra, dict) and key in extra and type(incoming) is type(value):
            out[key] = incoming
        elif isinstance(extra, dict) and key in extra and isinstance(value, float) and isinstance(incoming, int):
            out[key] = float(incoming)
        else:
            out[key] = value
    return out


class Config:
    def __init__(self):
        self.path = data_dir() / "settings.json"
        self.lock = threading.Lock()
        self.data = merge(DEFAULTS, self.read())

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
