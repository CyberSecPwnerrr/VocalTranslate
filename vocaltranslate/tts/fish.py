import requests

from ..dsp import OUTPUT_RATE, PcmResampler
from .base import Provider, TTSError, describe

URL = "https://api.fish.audio/v1/tts"


class FishProvider(Provider):
    key = "fish"
    label = "Fish Audio"

    def prepare(self):
        if not self.text("api_key"):
            raise TTSError("Enter your Fish Audio API key on the Voice page.")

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
        voice = self.text("voice_id")
        if voice:
            body["reference_id"] = voice
        pcm = PcmResampler(OUTPUT_RATE, OUTPUT_RATE)
        with requests.post(URL, json=body, headers=headers, stream=True, timeout=(10, 60)) as response:
            if response.status_code != 200:
                raise TTSError(describe(self.label, response))
            for chunk in response.iter_content(chunk_size=4096):
                if chunk:
                    data = pcm.process(chunk)
                    if data:
                        yield data
