import ctypes
import os
import platform
import shutil
import subprocess
import sys

from .paths import data_dir

MINIMUM = {"cores": 4, "ram": 8.0, "disk": 3.0}
RECOMMENDED = {"cores": 6, "ram": 16.0, "disk": 6.0}


class MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def total_ram_gb():
    try:
        if sys.platform == "win32":
            status = MemoryStatus()
            status.dwLength = ctypes.sizeof(status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return status.ullTotalPhys / float(1 << 30)
        if sys.platform == "darwin":
            out = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout.strip()
            return int(out) / float(1 << 30)
        with open("/proc/meminfo", "r", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("MemTotal"):
                    return int(line.split()[1]) / float(1 << 20)
    except Exception:
        pass
    return 0.0


def free_disk_gb():
    try:
        return shutil.disk_usage(str(data_dir())).free / float(1 << 30)
    except Exception:
        return 0.0


def os_label():
    if sys.platform == "win32":
        build = 0
        try:
            build = int(platform.version().split(".")[2])
        except Exception:
            pass
        name = "Windows 11" if build >= 22000 else "Windows 10"
        return name, build >= 10240 and "64" in platform.machine()
    if sys.platform == "darwin":
        return "macOS " + platform.mac_ver()[0], True
    return platform.system() + " " + platform.release(), True


def grade(value, minimum, recommended):
    if value >= recommended * 0.9:
        return "good"
    if value >= minimum * 0.9:
        return "ok"
    return "low"


def report():
    rows = []
    name, os_ok = os_label()
    rows.append(
        {
            "name": "System",
            "value": name,
            "minimum": "Windows 10 64-bit",
            "recommended": "Windows 11 64-bit",
            "status": "good" if os_ok else "low",
        }
    )
    cores = os.cpu_count() or 0
    rows.append(
        {
            "name": "CPU threads",
            "value": str(cores),
            "minimum": str(MINIMUM["cores"]),
            "recommended": str(RECOMMENDED["cores"]) + " or more",
            "status": grade(cores, MINIMUM["cores"], RECOMMENDED["cores"]),
        }
    )
    ram = total_ram_gb()
    rows.append(
        {
            "name": "Memory",
            "value": "%.1f GB" % ram,
            "minimum": "%d GB" % MINIMUM["ram"],
            "recommended": "%d GB" % RECOMMENDED["ram"],
            "status": grade(ram, MINIMUM["ram"], RECOMMENDED["ram"]),
        }
    )
    disk = free_disk_gb()
    rows.append(
        {
            "name": "Free disk space",
            "value": "%.1f GB" % disk,
            "minimum": "%d GB" % MINIMUM["disk"],
            "recommended": "%d GB" % RECOMMENDED["disk"],
            "status": grade(disk, MINIMUM["disk"], RECOMMENDED["disk"]),
        }
    )
    return rows
