import os
import shutil
import subprocess
import sys
import time

from .audio import find_cable, refresh_audio
from .downloads import allowed, download, extract_zip
from .paths import sub_dir

CABLE_URL = "https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack43.zip"


def install_windows(status):
    work = sub_dir("cable")
    archive = work / "vbcable.zip"
    folder = work / "pack"
    download(CABLE_URL, archive, status)
    status("Unpacking the virtual audio cable ...")
    extract_zip(archive, folder)
    try:
        archive.unlink()
    except Exception:
        pass
    arch = (os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE") or "").lower()
    exe = folder / ("VBCABLE_Setup_x64.exe" if "64" in arch else "VBCABLE_Setup.exe")
    if not exe.is_file():
        raise RuntimeError("The virtual audio cable installer was not found after unpacking.")
    status("Installing the virtual audio cable. Please approve the Windows permission prompt.")
    path = str(exe).replace("'", "''")
    workdir = str(folder).replace("'", "''")
    command = "Start-Process -FilePath '%s' -WorkingDirectory '%s' -ArgumentList '-i','-h' -Verb RunAs -Wait" % (path, workdir)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
        capture_output=True,
        creationflags=flags,
    )
    if result.returncode != 0:
        raise RuntimeError("The permission prompt was declined, so the virtual audio cable was not installed.")
    deadline = time.time() + 60
    while time.time() < deadline:
        refresh_audio()
        if find_cable() is not None:
            return
        time.sleep(2)
    raise RuntimeError(
        "The virtual audio cable was installed but Windows has not listed it yet. "
        "Restart Windows once, then press Start again."
    )


def install_mac(status):
    if shutil.which("brew") is None:
        raise RuntimeError("Homebrew was not found. Install BlackHole from https://existential.audio/blackhole/ and start again.")
    status("Opening Terminal to install BlackHole ...")
    script = 'tell application "Terminal" to do script "brew install --cask blackhole-2ch"'
    subprocess.run(["osascript", "-e", script], check=False)
    raise RuntimeError("Finish the BlackHole installation in the Terminal window, restart your Mac if asked, then press Start again.")


def install_cable(status):
    with allowed():
        if sys.platform == "win32":
            install_windows(status)
        elif sys.platform == "darwin":
            install_mac(status)
