import os
import sys
import tempfile
from pathlib import Path

_DATA = None


def frozen():
    return bool(getattr(sys, "frozen", False))


def app_dir():
    if frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_dir():
    if frozen():
        return Path(getattr(sys, "_MEIPASS", str(app_dir())))
    return Path(__file__).resolve().parent.parent


def assets_dir():
    return resource_dir() / "assets"


def writable(path):
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except Exception:
        return False


def data_dir():
    global _DATA
    if _DATA is not None:
        return _DATA
    primary = app_dir() / "data"
    if writable(primary):
        _DATA = primary
    else:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
        fallback = Path(base) / "VocalTranslate" / "data"
        fallback.mkdir(parents=True, exist_ok=True)
        _DATA = fallback
    return _DATA


def sub_dir(name):
    path = data_dir() / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def prepare_environment():
    root = data_dir()
    tmp = sub_dir("tmp")
    cache = sub_dir("cache")
    config = sub_dir("config")
    share = sub_dir("share")
    stanza = sub_dir("stanza")
    for key in ("TMP", "TEMP", "TMPDIR"):
        os.environ[key] = str(tmp)
    tempfile.tempdir = str(tmp)
    os.environ["XDG_DATA_HOME"] = str(share)
    os.environ["XDG_CACHE_HOME"] = str(cache)
    os.environ["XDG_CONFIG_HOME"] = str(config)
    os.environ["STANZA_RESOURCES_DIR"] = str(stanza)
    os.environ["HF_HOME"] = str(cache / "hf")
    os.environ["PYTHONPYCACHEPREFIX"] = str(cache / "pycache")
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")
    return root
