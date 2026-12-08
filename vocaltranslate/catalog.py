import shutil

from . import asr as asr_module
from . import deps, hf, sbd
from . import translate as translate_module
from .downloads import allowed
from .languages import language_name
from .paths import sub_dir
from .tts import local as local_voice


class Item:
    def __init__(self, key, group, title, size, note, installed, install, remove=None):
        self.key = key
        self.group = group
        self.title = title
        self.size = size
        self.note = note
        self.installed = installed
        self.install = install
        self.remove = remove


def models():
    return sub_dir("models")


def remove_tree(path):
    shutil.rmtree(path, ignore_errors=True)


def vad_item():
    path = lambda: models() / "silero_vad.onnx"

    def install(status):
        with allowed():
            asr_module.ensure_vad(status)

    return Item(
        "vad",
        "Core",
        "Voice activity detector",
        "2 MB",
        "Finds where you start and stop talking. Needed by everything.",
        lambda: path().is_file(),
        install,
        lambda: path().unlink() if path().is_file() else None,
    )


def sherpa_whisper_item(size):
    name = "sherpa-onnx-whisper-" + size
    sizes = {"tiny": "110 MB", "base": "200 MB", "small": "600 MB"}

    def install(status):
        with allowed():
            asr_module.ensure_archive(name, asr_module.WHISPER_URL % size, status, "sw:" + size, "Whisper " + size)

    return Item(
        "sw:" + size,
        "Speech recognition",
        "Whisper %s (sherpa-onnx)" % size,
        sizes[size],
        "Also detects the spoken language.",
        lambda: asr_module.has_archive(name),
        install,
        lambda: remove_tree(models() / name),
    )


def sense_item():
    def install(status):
        with allowed():
            asr_module.ensure_archive(
                asr_module.SENSE_NAME, asr_module.SENSE_URL, status, "sense", "SenseVoice"
            )

    return Item(
        "sense",
        "Speech recognition",
        "SenseVoice (sherpa-onnx)",
        "230 MB",
        "Best for Chinese, Japanese, Korean and English.",
        lambda: asr_module.has_archive(asr_module.SENSE_NAME),
        install,
        lambda: remove_tree(models() / asr_module.SENSE_NAME),
    )


def faster_item(size):
    folder = lambda: models() / ("ct2-whisper-" + size)
    sizes = {"tiny": "80 MB", "base": "150 MB", "small": "490 MB", "medium": "1.5 GB", "large-v3-turbo": "1.6 GB"}

    def install(status):
        with allowed():
            hf.fetch_repo(asr_module.FW_REPOS[size], folder(), status)

    return Item(
        "fw:" + size,
        "Speech recognition",
        "Whisper %s (CTranslate2)" % size,
        sizes[size],
        "Needs the faster-whisper package. Most accurate, can use a graphics card.",
        lambda: hf.ready(folder()),
        install,
        lambda: remove_tree(folder()),
    )


def nllb_item(key):
    folder = lambda: models() / ("ct2-" + key)
    label = "NLLB 600M" if key == "nllb-600m" else "NLLB 1.3B"
    size = "620 MB" if key == "nllb-600m" else "1.4 GB"

    def install(status):
        with allowed():
            target = folder()
            hf.fetch_repo(translate_module.NLLB_REPOS[key], target, status)
            if not sorted(target.glob("*.model")):
                hf.fetch_file(
                    translate_module.SPM_FALLBACK_REPO,
                    "sentencepiece.bpe.model",
                    target / "sentencepiece.bpe.model",
                    status,
                )

    return Item(
        key,
        "Translation",
        "%s (CTranslate2)" % label,
        size,
        "One model for 40+ languages. Needs ctranslate2 and sentencepiece.",
        lambda: hf.ready(folder()),
        install,
        lambda: remove_tree(folder()),
    )


def sat_item():
    def install(status):
        from wtpsplit_lite import SaT

        status("Downloading the sentence ending model ...")
        with allowed():
            SaT("sat-3l-sm")

    def remove():
        import glob
        import os

        home = os.environ.get("HF_HOME")
        if home:
            for folder in glob.glob(os.path.join(home, "hub", "models--*sat-3l-sm*")):
                remove_tree(folder)

    return Item(
        "sat",
        "Live interpreting",
        "Sentence ending model (SaT)",
        "150 MB",
        "Finds where your sentences end. Without it simple punctuation rules are used.",
        sbd.sat_installed,
        install,
        remove,
    )


def argos_installed():
    try:
        import argostranslate.package as package

        return {(item.from_code, item.to_code) for item in package.get_installed_packages()}
    except Exception:
        return set()


def argos_item(source, target):
    def install(status):
        with allowed():
            translator = translate_module.ArgosTranslator(status)
            translator.refresh_index()
            if not translator.ensure(source, target):
                raise RuntimeError("There is no offline pack for %s to %s." % (source, target))

    def remove():
        import argostranslate.package as package

        for item in package.get_installed_packages():
            if item.from_code == source and item.to_code == target:
                package.uninstall(item)

    return Item(
        "argos:%s:%s" % (source, target),
        "Argos translation packs",
        "%s to %s" % (language_name(source), language_name(target)),
        "60 to 110 MB",
        "Small offline translation pack for the Argos engine.",
        lambda: (source, target) in argos_installed(),
        install,
        remove,
    )


def piper_item(lang):
    name = local_voice.CATALOG[lang]
    folder = lambda: models() / "tts" / name

    def install(status):
        with allowed():
            local_voice.LocalProvider({}, lang, status).locate(name)

    return Item(
        "piper:" + lang,
        "Offline voices",
        "%s voice (Piper)" % language_name(lang),
        "65 MB",
        "Speaks without internet or an account.",
        lambda: bool(list(folder().glob("*.onnx"))) if folder().is_dir() else False,
        install,
        lambda: remove_tree(folder()),
    )


def cable_item():
    from . import audio, cable

    def install(status):
        cable.install_cable(status)

    return Item(
        "cable",
        "Audio",
        "Virtual audio cable",
        "1 MB",
        "The driver that makes the virtual microphone. Windows asks for permission.",
        lambda: audio.find_cable() is not None,
        install,
    )


def package_item(package):
    def install(status):
        deps.install(package, status)

    return Item(
        "pkg:" + package.key,
        "Python packages",
        package.title,
        package.size,
        package.note,
        lambda: deps.present(package),
        install,
    )


def get(key):
    if key.startswith("pkg:"):
        package = deps.get(key[4:])
        return package_item(package) if package is not None else None
    if key == "vad":
        return vad_item()
    if key == "sense":
        return sense_item()
    if key == "sat":
        return sat_item()
    if key == "cable":
        return cable_item()
    if key in translate_module.NLLB_REPOS:
        return nllb_item(key)
    kind, _, rest = key.partition(":")
    if kind == "sw" and rest in asr_module.SIZES:
        return sherpa_whisper_item(rest)
    if kind == "fw" and rest in asr_module.FW_REPOS:
        return faster_item(rest)
    if kind == "piper" and rest in local_voice.CATALOG:
        return piper_item(rest)
    if kind == "argos":
        parts = rest.split(":")
        if len(parts) == 2:
            return argos_item(parts[0], parts[1])
    return None


def static_keys():
    keys = ["vad"]
    keys += ["sw:" + size for size in asr_module.SIZES]
    keys += ["sense"]
    keys += ["fw:" + size for size in asr_module.FW_SIZES]
    keys += list(translate_module.NLLB_REPOS.keys())
    keys += ["sat"]
    keys += ["piper:" + lang for lang in local_voice.CATALOG]
    keys += ["pkg:" + package.key for package in deps.PACKAGES if not package.required and deps.applies(package)]
    return keys


def all_items():
    return [get(key) for key in static_keys()]


def translate_targets(data):
    targets = set()
    sources = set()
    if data.get("mode", "interpreter") == "interpreter":
        targets.add(data.get("target_language", "en"))
        lock = data.get("source_language", "auto")
        if lock != "auto":
            sources.add(lock)
    speaker = data.get("speaker", {})
    if speaker.get("enabled"):
        targets.add(speaker.get("target_language", "en"))
        lock = speaker.get("source_language", "auto")
        if lock != "auto":
            sources.add(lock)
    return targets, sources


def missing(data):
    out = []
    seen = set()

    def want(key, required):
        if key in seen:
            return
        seen.add(key)
        item = get(key)
        if item is not None and not item.installed():
            out.append((item, required))

    want("vad", True)
    engine = data.get("asr_engine", "sherpa-whisper")
    if engine == "sherpa-sensevoice":
        want("sense", True)
    elif engine == "faster-whisper":
        want("fw:" + data.get("fw_size", "base"), True)
    else:
        want("sw:" + data.get("whisper_size", "base"), True)
    targets, sources = translate_targets(data)
    translation = data.get("translation_engine", "argos")
    if targets:
        if translation in translate_module.NLLB_REPOS:
            want(translation, True)
        else:
            for target in sorted(targets):
                if target != "en":
                    want("argos:en:" + target, True)
            for source in sorted(sources):
                if source != "en":
                    want("argos:%s:en" % source, True)
    if data.get("sentence_model", "sat") == "sat":
        want("sat", False)
    if data.get("voice_provider") == "local":
        for target in sorted(targets):
            if target in local_voice.CATALOG:
                want("piper:" + target, True)
    return out


def install(key, status):
    item = get(key)
    if item is None:
        raise RuntimeError("Unknown download: %s" % key)
    item.install(status)
    if not item.installed():
        raise RuntimeError("%s did not finish installing." % item.title)
    return item.title
