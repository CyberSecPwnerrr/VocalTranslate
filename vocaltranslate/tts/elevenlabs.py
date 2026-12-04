import requests

from ..dsp import OUTPUT_RATE, PcmResampler
from .base import Provider, TTSError, describe

SOURCE_RATE = 24000


class ElevenLabsProvider(Provider):
    key = "elevenlabs"
    label = "ElevenLabs"

    def prepare(self):
        if not self.text("api_key"):
            raise TTSError("Enter your ElevenLabs API key on the Voice page.")
        if not self.text("voice_id"):
            raise TTSError("Enter an ElevenLabs voice ID on the Voice page.")

    def stream(self, text):
        url = "https://api.elevenlabs.io/v1/text-to-speech/%s/stream" % self.text("voice_id")
        headers = {"xi-api-key": self.text("api_key"), "Content-Type": "application/json"}
        body = {"text": text, "model_id": self.text("model") or "eleven_multilingual_v2"}
        params = {"output_format": "pcm_%d" % SOURCE_RATE}
        pcm = PcmResampler(SOURCE_RATE, OUTPUT_RATE)
        with requests.post(url, json=body, headers=headers, params=params, stream=True, timeout=(10, 60)) as response:
            if response.status_code != 200:
                raise TTSError(describe(self.label, response))
            for chunk in response.iter_content(chunk_size=4096):
                if chunk:
                    data = pcm.process(chunk)
                    if data:
                        yield data
