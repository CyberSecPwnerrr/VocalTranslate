LANGUAGES = {
    "Arabic": "ar",
    "Chinese (Simplified)": "zh",
    "Chinese (Traditional)": "zt",
    "Czech": "cs",
    "Danish": "da",
    "Dutch": "nl",
    "English": "en",
    "Finnish": "fi",
    "French": "fr",
    "German": "de",
    "Greek": "el",
    "Hindi": "hi",
    "Hungarian": "hu",
    "Indonesian": "id",
    "Italian": "it",
    "Japanese": "ja",
    "Korean": "ko",
    "Norwegian": "nb",
    "Polish": "pl",
    "Portuguese": "pt",
    "Romanian": "ro",
    "Russian": "ru",
    "Spanish": "es",
    "Swedish": "sv",
    "Thai": "th",
    "Turkish": "tr",
    "Ukrainian": "uk",
    "Vietnamese": "vi",
}

SOURCE_EXTRA = {
    "Albanian": "sq",
    "Azerbaijani": "az",
    "Bengali": "bn",
    "Bulgarian": "bg",
    "Catalan": "ca",
    "Esperanto": "eo",
    "Estonian": "et",
    "Hebrew": "he",
    "Irish": "ga",
    "Latvian": "lv",
    "Lithuanian": "lt",
    "Malay": "ms",
    "Persian": "fa",
    "Slovak": "sk",
    "Slovenian": "sl",
    "Urdu": "ur",
}

SOURCE_LANGUAGES = {name: code for name, code in LANGUAGES.items() if code != "zt"}
SOURCE_LANGUAGES.update(SOURCE_EXTRA)

NAME_BY_CODE = {code: name for name, code in LANGUAGES.items()}
NAME_BY_CODE.update({code: name for name, code in SOURCE_EXTRA.items()})

ARGOS_ALIASES = {"no": "nb", "nn": "nb", "iw": "he", "zh-cn": "zh", "zh-tw": "zt"}
WHISPER_ALIASES = {"nb": "no"}


def argos_code(code):
    code = (code or "").lower().strip()
    if code in ARGOS_ALIASES:
        return ARGOS_ALIASES[code]
    return code.split("-")[0]


def whisper_code(code):
    code = argos_code(code)
    return WHISPER_ALIASES.get(code, code)


def language_name(code):
    code = argos_code(code)
    if not code:
        return "Unknown"
    return NAME_BY_CODE.get(code, code.upper())


def target_names():
    return list(LANGUAGES.keys())


def source_names():
    return sorted(SOURCE_LANGUAGES.keys())
