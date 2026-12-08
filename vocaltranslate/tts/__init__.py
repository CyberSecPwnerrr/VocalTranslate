from .base import Provider, TTSError
from .elevenlabs import ElevenLabsProvider
from .fish import FishProvider
from .local import LocalProvider
from .openai import OpenAIProvider

PROVIDERS = {
    "fish": FishProvider,
    "elevenlabs": ElevenLabsProvider,
    "openai": OpenAIProvider,
    "local": LocalProvider,
}


def labels():
    return {key: cls.label for key, cls in PROVIDERS.items()}


def create(name, data, target, status, override=""):
    cls = PROVIDERS.get(name)
    if cls is None:
        raise TTSError("Unknown voice provider: %s" % name)
    return cls(data.get(name, {}), target, status, override)


def render(provider, text):
    return b"".join(provider.stream(text))


__all__ = ["Provider", "TTSError", "PROVIDERS", "labels", "create", "render"]
