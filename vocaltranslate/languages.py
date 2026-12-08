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

ARGOS_ALIASES = {"no": "nb", "nn": "nb", "iw": "he", "yue": "zh", "zh-cn": "zh", "zh-tw": "zt"}
WHISPER_ALIASES = {"nb": "no"}
WHISPER_MISSING = {"eo", "ga"}

NLLB_CODES = {
    "ar": "arb_Arab",
    "zh": "zho_Hans",
    "zt": "zho_Hant",
    "cs": "ces_Latn",
    "da": "dan_Latn",
    "nl": "nld_Latn",
    "en": "eng_Latn",
    "fi": "fin_Latn",
    "fr": "fra_Latn",
    "de": "deu_Latn",
    "el": "ell_Grek",
    "hi": "hin_Deva",
    "hu": "hun_Latn",
    "id": "ind_Latn",
    "it": "ita_Latn",
    "ja": "jpn_Jpan",
    "ko": "kor_Hang",
    "nb": "nob_Latn",
    "pl": "pol_Latn",
    "pt": "por_Latn",
    "ro": "ron_Latn",
    "ru": "rus_Cyrl",
    "es": "spa_Latn",
    "sv": "swe_Latn",
    "th": "tha_Thai",
    "tr": "tur_Latn",
    "uk": "ukr_Cyrl",
    "vi": "vie_Latn",
    "sq": "als_Latn",
    "az": "azj_Latn",
    "bn": "ben_Beng",
    "bg": "bul_Cyrl",
    "ca": "cat_Latn",
    "eo": "epo_Latn",
    "et": "est_Latn",
    "he": "heb_Hebr",
    "ga": "gle_Latn",
    "lv": "lvs_Latn",
    "lt": "lit_Latn",
    "ms": "zsm_Latn",
    "fa": "pes_Arab",
    "sk": "slk_Latn",
    "sl": "slv_Latn",
    "ur": "urd_Arab",
}


def argos_code(code):
    code = (code or "").lower().strip()
    if code in ARGOS_ALIASES:
        return ARGOS_ALIASES[code]
    return code.split("-")[0]


def whisper_code(code):
    code = argos_code(code)
    if code in WHISPER_MISSING:
        return ""
    return WHISPER_ALIASES.get(code, code)


def nllb_code(code):
    return NLLB_CODES.get(argos_code(code))


def language_name(code):
    code = argos_code(code)
    if not code:
        return "Unknown"
    return NAME_BY_CODE.get(code, code.upper())


def target_names():
    return list(LANGUAGES.keys())


def source_names():
    return sorted(SOURCE_LANGUAGES.keys())
