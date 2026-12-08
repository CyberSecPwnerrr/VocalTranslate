import hashlib
import subprocess
import sys
from dataclasses import dataclass, field
from typing import List, Optional

import requests

from .downloads import allowed, download
from .paths import frozen, sub_dir
from .version import REPO_NAME, REPO_OWNER, __version__

API_URL = "https://api.github.com/repos/%s/%s/releases?per_page=10" % (REPO_OWNER, REPO_NAME)
NEWS_URL = "https://raw.githubusercontent.com/%s/%s/main/web/news.json" % (REPO_OWNER, REPO_NAME)
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "VocalTranslate"}


@dataclass
class ReleaseInfo:
    version: str
    name: str
    notes: str
    page: str
    asset_url: str = ""
    asset_name: str = ""
    sha256: str = ""
    prerelease: bool = False


@dataclass
class UpdateResult:
    current: str
    stable: Optional[ReleaseInfo] = None
    preview: Optional[ReleaseInfo] = None
    upcoming: List[dict] = field(default_factory=list)


def version_key(text):
    value = str(text).strip().lstrip("vV")
    main, _, pre = value.partition("-")
    main = main.split("+")[0]
    numbers = []
    for part in main.split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        numbers.append(int(digits) if digits else 0)
    while len(numbers) < 3:
        numbers.append(0)
    return (tuple(numbers[:3]), 0 if pre else 1, pre)


def build_info(release):
    asset_url = ""
    asset_name = ""
    digest = ""
    for asset in release.get("assets", []):
        name = asset.get("name", "")
        if name.lower().endswith(".exe") and "setup" in name.lower():
            asset_url = asset.get("browser_download_url", "")
            asset_name = name
            digest = str(asset.get("digest") or "")
            break
    sha = digest.split(":", 1)[1] if digest.startswith("sha256:") else ""
    return ReleaseInfo(
        version=release.get("tag_name", "").lstrip("vV"),
        name=release.get("name") or release.get("tag_name", ""),
        notes=release.get("body") or "",
        page=release.get("html_url", ""),
        asset_url=asset_url,
        asset_name=asset_name,
        sha256=sha,
        prerelease=bool(release.get("prerelease")),
    )


def fetch_news():
    try:
        response = requests.get(NEWS_URL, headers={"User-Agent": "VocalTranslate"}, timeout=8)
        if response.status_code != 200:
            return []
        items = response.json().get("upcoming", [])
        return [item for item in items if isinstance(item, dict)]
    except Exception:
        return []


def check(current=__version__):
    response = requests.get(API_URL, headers=HEADERS, timeout=10)
    response.raise_for_status()
    result = UpdateResult(current=current)
    now = version_key(current)
    for release in response.json():
        if release.get("draft"):
            continue
        key = version_key(release.get("tag_name", "0"))
        if key <= now:
            continue
        info = build_info(release)
        if release.get("prerelease"):
            if result.preview is None or key > version_key(result.preview.version):
                result.preview = info
        else:
            if result.stable is None or key > version_key(result.stable.version):
                result.stable = info
    result.upcoming = fetch_news()
    return result


def can_install():
    return sys.platform == "win32" and frozen()


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def install(info, status):
    if not info.asset_url:
        raise RuntimeError("This release has no installer file attached.")
    target = sub_dir("updates") / info.asset_name
    with allowed():
        download(info.asset_url, target, status)
    if info.sha256 and sha256_of(target).lower() != info.sha256.lower():
        try:
            target.unlink()
        except Exception:
            pass
        raise RuntimeError("The downloaded update failed its integrity check and was discarded.")
    status("Starting the installer ...")
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(
        [str(target), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS"],
        close_fds=True,
        creationflags=flags,
    )
