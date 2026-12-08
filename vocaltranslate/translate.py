import argostranslate.package as argos_package
import argostranslate.translate as argos_translate

from .ct2util import resolve_device
from .downloads import MissingModel, require
from .hf import fetch_file, fetch_repo, ready
from .perf import cpu_threads
from .languages import language_name, nllb_code
from .paths import sub_dir

NLLB_REPOS = {
    "nllb-600m": "JustFrederik/nllb-200-distilled-600M-ct2-int8",
    "nllb-1.3b": "JustFrederik/nllb-200-distilled-1.3B-ct2-int8",
}
SPM_FALLBACK_REPO = "facebook/nllb-200-distilled-600M"


class ArgosTranslator:
    key = "argos"
    label = "Argos Translate"

    def __init__(self, status):
        self.status = status
        self.failed = set()
        self.cache = {}

    def refresh_index(self):
        argos_package.update_package_index()

    def packages(self):
        try:
            found = argos_package.get_available_packages()
        except Exception:
            found = []
        if found:
            return found
        self.refresh_index()
        return argos_package.get_available_packages()

    def supports_target(self, target):
        try:
            return any(package.to_code == target for package in self.packages())
        except Exception:
            return True

    def prepare_target(self, target):
        if target != "en":
            self.ensure("en", target)

    def forget(self):
        self.cache.clear()
        clear = getattr(argos_translate.get_installed_languages, "cache_clear", None)
        if clear:
            try:
                clear()
            except Exception:
                pass

    def pair(self, source, target):
        key = (source, target)
        if key in self.cache:
            return self.cache[key]
        languages = argos_translate.get_installed_languages()
        origin = next((item for item in languages if item.code == source), None)
        goal = next((item for item in languages if item.code == target), None)
        if origin is None or goal is None:
            return None
        translation = origin.get_translation(goal)
        if translation is not None:
            self.cache[key] = translation
        return translation

    def available(self, source, target):
        return any(package.from_code == source and package.to_code == target for package in self.packages())

    def install(self, source, target):
        for package in self.packages():
            if package.from_code == source and package.to_code == target:
                require("argos:%s:%s" % (source, target), "The %s to %s translation pack" % (language_name(source), language_name(target)))
                self.status("Downloading the offline translation model %s to %s ..." % (source, target))
                argos_package.install_from_path(package.download())
                self.forget()
                return True
        return False

    def ensure(self, source, target):
        if self.pair(source, target) is not None:
            return True
        if (source, target) in self.failed:
            return False
        try:
            if self.install(source, target) and self.pair(source, target) is not None:
                return True
        except MissingModel:
            raise
        except Exception as exc:
            self.failed.add((source, target))
            raise RuntimeError("Could not download the %s to %s translation model: %s" % (source, target, exc))
        self.failed.add((source, target))
        return False

    def translate(self, text, source, target):
        if source == target:
            return text
        if self.pair(source, target) is not None:
            result = self.pair(source, target).translate(text)
        elif source != "en" and target != "en" and self.pair(source, "en") is not None and self.pair("en", target) is not None:
            middle = self.pair(source, "en").translate(text)
            result = self.pair("en", target).translate(middle)
        elif self.available(source, target):
            self.ensure(source, target)
            result = self.pair(source, target).translate(text)
        elif source != "en" and target != "en" and self.available(source, "en") and self.available("en", target):
            self.ensure(source, "en")
            self.ensure("en", target)
            middle = self.pair(source, "en").translate(text)
            result = self.pair("en", target).translate(middle)
        else:
            raise RuntimeError(
                "No offline translation model for %s to %s. If the language was detected wrongly, "
                "use Wrong language on the card." % (source, target)
            )
        result = (result or "").strip()
        if not result:
            raise RuntimeError("The translation came back empty.")
        return result


class NllbTranslator:
    def __init__(self, key, device, status):
        import ctranslate2
        import sentencepiece

        self.key = key if key in NLLB_REPOS else "nllb-600m"
        self.label = "NLLB 1.3B on CTranslate2" if self.key == "nllb-1.3b" else "NLLB 600M on CTranslate2"
        folder = sub_dir("models") / ("ct2-" + self.key)
        if not ready(folder):
            require(self.key, "The %s translation model" % self.label)
            status("Downloading the %s translation model. This is a one-time download ..." % self.key)
            fetch_repo(NLLB_REPOS[self.key], folder, status)
        found = sorted(folder.glob("*.model"))
        if not found:
            fetch_file(SPM_FALLBACK_REPO, "sentencepiece.bpe.model", folder / "sentencepiece.bpe.model", status)
            found = sorted(folder.glob("*.model"))
        target, _ = resolve_device(device, status)
        status("Loading the %s translation model ..." % self.key)
        self.translator = ctranslate2.Translator(str(folder), device=target, intra_threads=cpu_threads())
        self.sp = sentencepiece.SentencePieceProcessor()
        self.sp.load(str(found[0]))

    def supports_target(self, target):
        return nllb_code(target) is not None

    def prepare_target(self, target):
        return None

    def translate(self, text, source, target):
        if source == target:
            return text
        origin = nllb_code(source)
        goal = nllb_code(target)
        if origin is None or goal is None:
            raise RuntimeError(
                "The NLLB model has no code for %s to %s. If the language was detected wrongly, "
                "use Wrong language on the card." % (source, target)
            )
        pieces = [origin] + self.sp.encode(text, out_type=str) + ["</s>"]
        results = self.translator.translate_batch(
            [pieces],
            target_prefix=[[goal]],
            beam_size=2,
            max_decoding_length=256,
        )
        hypothesis = list(results[0].hypotheses[0])
        if hypothesis and hypothesis[0] == goal:
            hypothesis = hypothesis[1:]
        result = self.sp.decode_pieces(hypothesis).strip()
        if not result:
            raise RuntimeError("The translation came back empty.")
        return result


def package_present(name):
    import importlib.util

    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def build(data, status):
    engine = data.get("translation_engine", "argos")
    if engine in NLLB_REPOS:
        if not (package_present("ctranslate2") and package_present("sentencepiece")):
            raise RuntimeError("CTranslate2 and sentencepiece are needed for NLLB. Run: pip install ctranslate2 sentencepiece")
        return NllbTranslator(engine, data.get("fw_device", "auto"), status)
    return ArgosTranslator(status)
