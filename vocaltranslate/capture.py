import sys

import numpy as np
import sounddevice as sd

from .audio import find_device
from .dsp import INPUT_RATE, Resampler

LOOP = "loopback:"


def loopback_module():
    if sys.platform != "win32":
        return None
    try:
        import pyaudiowpatch

        return pyaudiowpatch
    except Exception:
        return None


def loopback_names():
    module = loopback_module()
    if module is None:
        return []
    names = []
    pa = None
    try:
        pa = module.PyAudio()
        for info in pa.get_loopback_device_info_generator():
            names.append(info["name"])
    except Exception:
        pass
    finally:
        if pa is not None:
            try:
                pa.terminate()
            except Exception:
                pass
    return names


def sources():
    from .audio import list_devices

    out = []
    for name in loopback_names():
        out.append(("Everything you hear: %s" % name, LOOP + name))
    for name in list_devices("input"):
        out.append((name, name))
    return out


class Capture:
    def __init__(self, on_chunk, gain=1.0):
        self.on_chunk = on_chunk
        self.gain = float(gain)
        self.resampler = None
        self.closed = False

    def feed(self, mono, rate):
        if self.closed or not len(mono):
            return
        if self.resampler is None or self.resampler.source != rate:
            self.resampler = Resampler(rate, INPUT_RATE)
            self.resampler.source = rate
        mono = np.clip(mono * self.gain, -1.0, 1.0).astype(np.float32)
        rms = float(np.sqrt(np.mean(mono * mono)))
        out = self.resampler.process(mono)
        self.on_chunk(out, rms)


class DeviceCapture(Capture):
    def __init__(self, name, on_chunk, gain=1.0):
        super().__init__(on_chunk, gain)
        index = find_device(name, "input")
        info = sd.query_devices(index, "input")
        self.rate = int(info["default_samplerate"])
        self.stream = sd.InputStream(
            samplerate=self.rate,
            channels=1,
            dtype="float32",
            blocksize=max(256, int(self.rate * 0.05)),
            device=index,
            callback=self.callback,
        )
        self.stream.start()

    def callback(self, indata, frames, time_info, status):
        self.feed(np.ascontiguousarray(indata[:, 0], dtype=np.float32), self.rate)

    def close(self):
        self.closed = True
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass


class LoopbackCapture(Capture):
    def __init__(self, name, on_chunk, gain=1.0):
        super().__init__(on_chunk, gain)
        module = loopback_module()
        if module is None:
            raise RuntimeError(
                "Capturing everything you hear needs the pyaudiowpatch package on Windows. "
                "Choose a normal input device instead, or install pyaudiowpatch."
            )
        self.module = module
        self.pa = module.PyAudio()
        found = None
        for info in self.pa.get_loopback_device_info_generator():
            if info["name"] == name:
                found = info
        if found is None:
            self.pa.terminate()
            raise RuntimeError("The audio source '%s' was not found. Pick it again on the Listen page." % name)
        self.channels = max(1, int(found["maxInputChannels"]))
        self.rate = int(found["defaultSampleRate"])
        self.stream = self.pa.open(
            format=module.paInt16,
            channels=self.channels,
            rate=self.rate,
            frames_per_buffer=int(self.rate * 0.05),
            input=True,
            input_device_index=int(found["index"]),
            stream_callback=self.callback,
        )

    def callback(self, data, frames, time_info, status):
        try:
            block = np.frombuffer(data, dtype=np.int16).reshape(-1, self.channels).astype(np.float32) / 32768.0
            self.feed(block.mean(axis=1), self.rate)
        except Exception:
            pass
        return (None, self.module.paContinue)

    def close(self):
        self.closed = True
        try:
            self.stream.stop_stream()
            self.stream.close()
        except Exception:
            pass
        try:
            self.pa.terminate()
        except Exception:
            pass


def open_capture(spec, on_chunk, gain=1.0):
    if spec and spec.startswith(LOOP):
        return LoopbackCapture(spec[len(LOOP) :], on_chunk, gain)
    return DeviceCapture(spec or "default", on_chunk, gain)


def is_loopback(spec):
    return bool(spec) and spec.startswith(LOOP)
