import re

from .downloads import MissingModel, require

TERMINALS = ".!?…؟।。！？"
CLOSERS = "\"')]}”’»」『"
BOUNDARY = re.compile(
    r"(?<=[.!?…؟।])[\"')\]}”’»]*\s+"
    r"|(?<=[。！？])[」『”)]*\s*"
)
ABBREVIATIONS = {
    "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "vs", "etc", "eg", "ie",
    "no", "nr", "inc", "ltd", "co", "mt", "gen", "col", "lt", "sgt", "fig",
    "z.b", "d.h", "u.a", "bzw", "ca", "usw",
}


def is_cjk(char):
    code = ord(char)
    return (
        0x3040 <= code <= 0x30FF
        or 0x3400 <= code <= 0x9FFF
        or 0xAC00 <= code <= 0xD7AF
        or 0xF900 <= code <= 0xFAFF
    )


def weight(text):
    words = len(text.split())
    cjk = sum(1 for char in text if is_cjk(char))
    return max(words, cjk // 2)


def ends_terminal(text):
    stripped = text.rstrip().rstrip(CLOSERS).rstrip()
    return bool(stripped) and stripped[-1] in TERMINALS


CLAUSE_MARKS = ",;:\uff0c\u3001\uff1b\uff1a\u060c"


def ends_clause(text):
    stripped = text.rstrip().rstrip(CLOSERS).rstrip()
    return bool(stripped) and stripped[-1] in CLAUSE_MARKS


def is_abbreviation(piece):
    tail = piece.rstrip().rstrip(CLOSERS)
    if not tail.endswith("."):
        return False
    word = tail.split()[-1].rstrip(".").lower() if tail.split() else ""
    if word in ABBREVIATIONS:
        return True
    return len(word) == 1 and word.isalpha() and tail.split()[-1][0].isupper()


def join(left, right):
    left = left.rstrip()
    right = right.lstrip()
    if not left:
        return right
    if not right:
        return left
    if is_cjk(left[-1]) and is_cjk(right[0]):
        return left + right
    return left + " " + right


def regex_split(text):
    pieces = [piece.strip() for piece in BOUNDARY.split(text) if piece and piece.strip()]
    merged = []
    for piece in pieces:
        if merged and is_abbreviation(merged[-1]):
            merged[-1] = join(merged[-1], piece)
        else:
            merged.append(piece)
    return merged


class RegexSplitter:
    key = "regex"
    label = "Punctuation rules"

    def split(self, text):
        return regex_split(text)


def sat_installed():
    import glob
    import os

    roots = []
    for name in ("HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE"):
        if os.environ.get(name):
            roots.append(os.environ[name])
    home = os.environ.get("HF_HOME")
    if home:
        roots.append(os.path.join(home, "hub"))
    roots.append(os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "hub"))
    for root in roots:
        for folder in glob.glob(os.path.join(root, "models--*sat-3l-sm*")):
            if glob.glob(os.path.join(folder, "snapshots", "*", "*")):
                return True
    return False


class SatSplitter:
    key = "sat"
    label = "SaT sentence model"

    def __init__(self, status):
        from wtpsplit_lite import SaT

        if not sat_installed():
            require("sat", "The sentence ending model")
        status("Loading the sentence boundary model ...")
        self.model = SaT("sat-3l-sm")
        self.fallback = RegexSplitter()
        self.broken = False

    def split(self, text):
        if self.broken:
            return self.fallback.split(text)
        try:
            pieces = [piece.strip() for piece in list(self.model.split(text)) if piece and piece.strip()]
        except Exception:
            self.broken = True
            return self.fallback.split(text)
        return pieces or self.fallback.split(text)


def package_present(name):
    import importlib.util

    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def build(kind, status):
    if kind == "sat":
        if not package_present("wtpsplit_lite"):
            status("The sentence model package is missing, using punctuation rules instead.")
            return RegexSplitter()
        try:
            return SatSplitter(status)
        except MissingModel:
            status("The sentence ending model is not downloaded, using punctuation rules. You can get it on the Downloads page.")
            return RegexSplitter()
        except Exception as exc:
            status("Sentence model unavailable (%s), using punctuation rules instead." % exc)
            return RegexSplitter()
    return RegexSplitter()
