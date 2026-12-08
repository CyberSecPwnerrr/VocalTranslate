import requests

from .downloads import HEADERS

URL = "https://api.fish.audio/model"


class Voice:
    __slots__ = ("id", "title", "languages", "description", "author", "likes", "uses")

    def __init__(self, raw):
        self.id = str(raw.get("_id") or raw.get("id") or "")
        self.title = str(raw.get("title") or "Untitled")
        langs = raw.get("languages") or []
        self.languages = [str(item) for item in langs if item]
        self.description = str(raw.get("description") or "").strip()
        author = raw.get("author") or {}
        self.author = str(author.get("nickname") or "") if isinstance(author, dict) else ""
        self.likes = int(raw.get("like_count") or 0)
        self.uses = int(raw.get("task_count") or 0)


def search(api_key, query="", language="", page=1, size=20, mine=False):
    params = {"page_size": size, "page_number": page, "sort_by": "score"}
    if query:
        params["title"] = query
    if language:
        params["language"] = language
    if mine:
        params["self"] = "true"
    headers = dict(HEADERS)
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    response = requests.get(URL, params=params, headers=headers, timeout=20)
    if response.status_code in (401, 403):
        raise RuntimeError("Fish Audio rejected the API key. Check it on the Voices page.")
    if response.status_code != 200:
        raise RuntimeError("Fish Audio search failed (HTTP %d)." % response.status_code)
    payload = response.json()
    items = payload.get("items") or []
    return [Voice(item) for item in items if item.get("_id") or item.get("id")], int(payload.get("total") or 0)
