class TTSError(RuntimeError):
    pass


class Provider:
    key = ""
    label = ""

    def __init__(self, settings, target, status, override=""):
        self.settings = settings
        self.target = target
        self.status = status
        self.override = override

    def text(self, name):
        return str(self.settings.get(name, "") or "").strip()

    def prepare(self):
        return None

    def stream(self, text):
        raise NotImplementedError


def describe(label, response):
    try:
        body = response.text[:220].strip()
    except Exception:
        body = ""
    if response.status_code in (401, 403):
        return "%s rejected the API key (HTTP %d). %s" % (label, response.status_code, body)
    if response.status_code == 429:
        return "%s says you are sending too many requests (HTTP 429). %s" % (label, body)
    return "%s error (HTTP %d). %s" % (label, response.status_code, body)
