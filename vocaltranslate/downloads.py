import os
import tarfile
import threading
import time
import zipfile
from contextlib import contextmanager
from pathlib import Path

import requests

HEADERS = {"User-Agent": "VocalTranslate"}

_state = threading.local()


class MissingModel(RuntimeError):
    def __init__(self, key, label):
        super().__init__("%s is not installed yet. Open Downloads to get it." % label)
        self.key = key
        self.label = label


@contextmanager
def allowed():
    previous = getattr(_state, "on", False)
    _state.on = True
    try:
        yield
    finally:
        _state.on = previous


def permitted():
    return bool(getattr(_state, "on", False))


def require(key, label):
    if not permitted():
        raise MissingModel(key, label)


def download(url, dest, status=None):
    require(url, Path(str(url)).name)
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    try:
        with requests.get(url, stream=True, timeout=(15, 60), headers=HEADERS) as response:
            if response.status_code != 200:
                raise RuntimeError("Download failed (HTTP %d): %s" % (response.status_code, url))
            total = int(response.headers.get("content-length") or 0)
            done = 0
            last = 0.0
            with open(part, "wb") as handle:
                for chunk in response.iter_content(chunk_size=1 << 16):
                    if not chunk:
                        continue
                    handle.write(chunk)
                    done += len(chunk)
                    now = time.time()
                    if status and total and now - last > 0.25:
                        last = now
                        status("Downloading %s ... %d%%" % (dest.name, min(100, int(done * 100 / total))))
        os.replace(part, dest)
    except Exception:
        try:
            part.unlink()
        except Exception:
            pass
        raise
    return dest


def extract_tar(archive, target):
    Path(target).mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:*") as tar:
        try:
            tar.extractall(target, filter="data")
        except TypeError:
            tar.extractall(target)


def extract_zip(archive, target):
    Path(target).mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(target)
