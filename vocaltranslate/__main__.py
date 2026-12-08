import sys


def install_cable_mode():
    from .cable import install_cable

    try:
        install_cable(lambda message: None)
        return 0
    except Exception as exc:
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, str(exc), "VocalTranslate", 0x10)
        return 1


def main():
    from .paths import prepare_environment

    prepare_environment()
    args = sys.argv[1:]
    if "--install-cable" in args:
        sys.exit(install_cable_mode())
    from . import deps

    if not deps.qt_ready():
        from .deps_fallback import bootstrap

        if not bootstrap():
            sys.exit(1)
    from .app import run

    sys.exit(run(args))


if __name__ == "__main__":
    main()
