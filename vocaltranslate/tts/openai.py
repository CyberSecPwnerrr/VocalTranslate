import requests

from ..dsp import OUTPUT_RATE, PcmResampler
from .base import Provider, TTSError, describe

SOURCE_RATE = 24000
OFFICIAL = "https://api.openai.com/v1"


class OpenAIProvider(Provider):
    key = "openai"
    label = "OpenAI or compatible"

    def base_url(self):
        return (self.text("base_url") or OFFICIAL).rstrip("/")

    def prepare(self):
        if self.base_url() == OFFICIAL and not self.text("api_key"):
            raise TTSError("Enter your OpenAI API key on the Voice page.")

    def stream(self, text):
        headers = {"Content-Type": "application/json"}
        if self.text("api_key"):
            headers["Authorization"] = "Bearer " + self.text("api_key")
        body = {
            "model": self.text("model") or "gpt-4o-mini-tts",
            "input": text,
            "voice": self.text("voice") or "alloy",
            "response_format": "pcm",
        }
        pcm = PcmResampler(SOURCE_RATE, OUTPUT_RATE)
        with requests.post(self.base_url() + "/audio/speech", json=body, headers=headers, stream=True, timeout=(10, 90)) as response:
            if response.status_code != 200:
                raise TTSError(describe(self.label, response))
            for chunk in response.iter_content(chunk_size=4096):
                if chunk:
                    data = pcm.process(chunk)
                    if data:
                        yield data
