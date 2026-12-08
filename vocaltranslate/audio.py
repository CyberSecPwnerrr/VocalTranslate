import os
import queue
import subprocess
import sys
import threading
import time
from contextlib import contextmanager

import sounddevice as sd

from .dsp import OUTPUT_RATE

VIRTUAL_SINK = "VocalTranslate"


def refresh_audio():
    try:
        sd._terminate()
        sd._initialize()
    except Exception:
        pass


def host_devices():
    try:
        api = sd.query_hostapis(sd.default.hostapi)
        return list(api["devices"])
    except Exception:
        return list(range(len(sd.query_devices())))


def list_devices(kind):
    names = []
    try:
        devices = sd.query_devices()
        for index in host_devices():
            device = devices[index]
            if device["max_%s_channels" % kind] > 0 and device["name"] not in names:
                names.append(device["name"])
    except Exception:
        pass
    return names


def find_device(name, kind):
    if not name or name in ("default", "auto"):
        return None
    try:
        devices = sd.query_devices()
        for index in host_devices():
            device = devices[index]
            if device["name"] == name and device["max_%s_channels" % kind] > 0:
                return index
    except Exception:
        pass
    return None


def cable_keyword():
    if sys.platform == "win32":
        return "CABLE Input"
    if sys.platform == "darwin":
        return "BlackHole"
    return None


def find_cable():
    keyword = cable_keyword()
    if keyword is None:
        return None
    try:
        devices = sd.query_devices()
        for index in host_devices():
            device = devices[index]
            if keyword.lower() in device["name"].lower() and device["max_output_channels"] > 0:
                return index
    except Exception:
        pass
    return None


def cable_needed():
    return sys.platform in ("win32", "darwin")


class VirtualMic:
    def __init__(self):
        self.modules = []
        self.device = None
        self.hint = ""
        self.sink = None

    def pactl(self, *args):
        return subprocess.run(["pactl", *args], capture_output=True, text=True, check=True).stdout.strip()

    def setup(self, selected):
        manual = find_device(selected, "output")
        if manual is not None:
            self.device = manual
            self.hint = "Speech goes to '%s'. Pick the matching input as the microphone in your app." % selected
            return
        if sys.platform.startswith("linux"):
            self.setup_linux()
        else:
            self.setup_cable()

    def setup_linux(self):
        name = VIRTUAL_SINK
        try:
            if name not in self.pactl("list", "short", "sinks"):
                self.modules.append(
                    self.pactl(
                        "load-module",
                        "module-null-sink",
                        "sink_name=" + name,
                        "sink_properties=device.description=" + name,
                    )
                )
            if name + "Mic" not in self.pactl("list", "short", "sources"):
                self.modules.append(
                    self.pactl(
                        "load-module",
                        "module-remap-source",
                        "master=%s.monitor" % name,
                        "source_name=%sMic" % name,
                        "source_properties=device.description=%s" % name,
                    )
                )
        except Exception as exc:
            raise RuntimeError("Could not create the virtual microphone with PulseAudio or PipeWire: %s" % exc)
        self.sink = name
        self.device = find_device("pulse", "output")
        self.hint = "Virtual microphone ready. Pick '%s' as the microphone in your app." % name

    def setup_cable(self):
        index = find_cable()
        if index is None:
            raise RuntimeError(
                "No virtual audio cable was found. Install VB-Cable on Windows or BlackHole on macOS, "
                "or choose another output device on the Audio page."
            )
        self.device = index
        if sys.platform == "win32":
            self.hint = "Virtual microphone ready. Pick 'CABLE Output (VB-Audio Virtual Cable)' as the microphone in your app."
        else:
            self.hint = "Virtual microphone ready. Pick 'BlackHole' as the microphone in your app."

    @contextmanager
    def route(self):
        if self.sink is None:
            yield
            return
        previous = os.environ.get("PULSE_SINK")
        os.environ["PULSE_SINK"] = self.sink
        try:
            yield
        finally:
            if previous is None:
                os.environ.pop("PULSE_SINK", None)
            else:
                os.environ["PULSE_SINK"] = previous

    def close(self):
        for module in reversed(self.modules):
            try:
                self.pactl("unload-module", module)
            except Exception:
                pass
        self.modules = []
        self.sink = None


class Player:
    def __init__(self, device):
        self.q = queue.Queue()
        self.alive = True
        self.queued = 0
        self.last = 0.0
        self.stream = sd.RawOutputStream(
            samplerate=OUTPUT_RATE,
            channels=1,
            dtype="int16",
            device=device,
            latency="low",
        )
        self.stream.start()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        while self.alive:
            try:
                data = self.q.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                self.stream.write(data)
            except Exception:
                time.sleep(0.01)
            self.queued = max(0, self.queued - len(data))
            self.last = time.monotonic()

    def push(self, data):
        self.queued += len(data)
        self.q.put(data)

    def busy(self):
        return self.queued > 0 or time.monotonic() - self.last < 0.5

    def backlog(self):
        return self.queued / float(OUTPUT_RATE * 2)

    def pending(self):
        return self.q.qsize()

    def flush(self):
        try:
            while True:
                self.q.get_nowait()
        except queue.Empty:
            pass
        self.queued = 0
        try:
            self.stream.abort()
            time.sleep(0.02)
            self.stream.start()
        except Exception:
            pass

    def close(self):
        self.alive = False
        self.thread.join(timeout=1.5)
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass
