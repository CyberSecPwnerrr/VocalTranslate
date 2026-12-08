LATENCY = {
    "fast": {
        "label": "Fast",
        "min_silence": 0.22,
        "max_speech": 4.0,
        "hold": 0.8,
        "max_words": 14,
        "clause": 6,
        "beam": 1,
    },
    "balanced": {
        "label": "Balanced",
        "min_silence": 0.32,
        "max_speech": 6.0,
        "hold": 1.1,
        "max_words": 20,
        "clause": 9,
        "beam": 1,
    },
    "steady": {
        "label": "Steady",
        "min_silence": 0.5,
        "max_speech": 9.0,
        "hold": 1.6,
        "max_words": 28,
        "clause": 0,
        "beam": 2,
    },
}

PRESETS = {
    "light": {
        "label": "Light",
        "note": "Tiny models. Runs on almost anything.",
        "values": {
            "asr_engine": "sherpa-whisper",
            "whisper_size": "tiny",
            "translation_engine": "argos",
            "latency": "fast",
        },
    },
    "balanced": {
        "label": "Balanced",
        "note": "Good accuracy at real time speed on a normal CPU.",
        "values": {
            "asr_engine": "sherpa-whisper",
            "whisper_size": "base",
            "translation_engine": "argos",
            "latency": "balanced",
        },
    },
    "quality": {
        "label": "Quality",
        "note": "Best wording. Wants a fast CPU or a graphics card.",
        "values": {
            "asr_engine": "faster-whisper",
            "fw_size": "small",
            "translation_engine": "nllb-600m",
            "latency": "steady",
        },
    },
}

ASR_ENGINES = {
    "sherpa-whisper": "Whisper on sherpa-onnx",
    "sherpa-sensevoice": "SenseVoice on sherpa-onnx",
    "faster-whisper": "Whisper on CTranslate2",
}

TRANSLATION_ENGINES = {
    "argos": "Argos Translate (small, fast)",
    "nllb-600m": "NLLB 600M on CTranslate2",
    "nllb-1.3b": "NLLB 1.3B on CTranslate2 (best)",
}

SENTENCE_MODELS = {
    "sat": "Small language model (SaT)",
    "regex": "Punctuation rules only",
}


def latency(name):
    return LATENCY.get(name, LATENCY["balanced"])


def apply(cfg, name):
    preset = PRESETS.get(name)
    if preset is None:
        return
    for key, value in preset["values"].items():
        cfg.data[key] = value
    cfg.save()
