import requests

from ..dsp import OUTPUT_RATE, PcmResampler
from .base import Provider, TTSError, describe

URL = "https://api.fish.audio/v1/tts"
SESSION = requests.Session()


class FishProvider(Provider):
    key = "fish"
    label = "Fish Audio"

    def prepare(self):
        if not self.text("api_key"):
            raise TTSError("Enter your Fish Audio API key on the Voices page.")
        try:
            SESSION.get("https://api.fish.audio/", timeout=4)
        except Exception:
            pass

    def pick_voice(self):
        if self.override:
            return self.override
        voices = self.settings.get("voices") or {}
        for code in (self.target, (self.target or "").split("-")[0]):
            entry = voices.get(code)
            if isinstance(entry, dict) and entry.get("id"):
                return str(entry["id"]).strip()
        return self.text("voice_id")

    def stream(self, text):
        headers = {
            "Authorization": "Bearer " + self.text("api_key"),
            "Content-Type": "application/json",
            "model": self.text("model") or "s2.1-pro-free",
        }
        body = {
            "text": text,
            "format": "pcm",
            "sample_rate": OUTPUT_RATE,
            "latency": "balanced",
            "normalize": True,
            "chunk_length": 200,
        }
        voice = self.pick_voice()
        if voice:
            body["reference_id"] = voice
        try:
            speed = float(self.settings.get("speed", 1.0))
        except Exception:
            speed = 1.0
        if abs(speed - 1.0) > 0.01:
            body["prosody"] = {"speed": max(0.5, min(2.0, speed)), "volume": 0}
        pcm = PcmResampler(OUTPUT_RATE, OUTPUT_RATE)
        with SESSION.post(URL, json=body, headers=headers, stream=True, timeout=(10, 60)) as response:
            if response.status_code != 200:
                raise TTSError(describe(self.label, response))
            for chunk in response.iter_content(chunk_size=4096):
                if chunk:
                    data = pcm.process(chunk)
                    if data:
                        yield data
