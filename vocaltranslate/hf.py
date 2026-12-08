from pathlib import Path

import requests

from .downloads import HEADERS, download

MARKER = ".complete"


def ready(folder):
    return (Path(folder) / MARKER).is_file()


def list_files(repo):
    response = requests.get("https://huggingface.co/api/models/%s" % repo, headers=HEADERS, timeout=20)
    if response.status_code != 200:
        raise RuntimeError("Could not list the files of %s (HTTP %d)." % (repo, response.status_code))
    return [item["rfilename"] for item in response.json().get("siblings", [])]


def fetch_file(repo, name, target, status=None):
    url = "https://huggingface.co/%s/resolve/main/%s" % (repo, name)
    return download(url, target, status)


def fetch_repo(repo, folder, status=None):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    names = [
        name
        for name in list_files(repo)
        if "/" not in name and not name.startswith(".") and name.lower() != "readme.md"
    ]
    if not names:
        raise RuntimeError("The model repository %s is empty." % repo)
    for name in names:
        target = folder / name
        if not target.is_file():
            fetch_file(repo, name, target, status)
    (folder / MARKER).write_text("ok", encoding="utf-8")
    return folder
