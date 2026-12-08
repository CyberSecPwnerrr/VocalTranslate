import re
import sys
from pathlib import Path


def main():
    if len(sys.argv) != 2:
        print("usage: set_version.py VERSION")
        return 1
    version = sys.argv[1].strip().lstrip("vV")
    target = Path(__file__).resolve().parent.parent / "vocaltranslate" / "version.py"
    text = target.read_text(encoding="utf-8")
    updated, count = re.subn(r'__version__ = "[^"]*"', '__version__ = "%s"' % version, text, count=1)
    if count != 1:
        print("version line not found")
        return 1
    target.write_text(updated, encoding="utf-8")
    print("version set to", version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
