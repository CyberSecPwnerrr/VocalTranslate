import argostranslate.package as argos_package
import argostranslate.translate as argos_translate


class LocalTranslator:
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

    def install(self, source, target):
        for package in self.packages():
            if package.from_code == source and package.to_code == target:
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
        except Exception as exc:
            self.failed.add((source, target))
            raise RuntimeError("Could not download the %s to %s translation model: %s" % (source, target, exc))
        self.failed.add((source, target))
        return False

    def translate(self, text, source, target):
        if source == target:
            return text
        if self.ensure(source, target):
            result = self.pair(source, target).translate(text)
        elif source != "en" and target != "en" and self.ensure(source, "en") and self.ensure("en", target):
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
