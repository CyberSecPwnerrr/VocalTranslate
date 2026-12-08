import numpy as np

INPUT_RATE = 16000
OUTPUT_RATE = 44100


class Resampler:
    def __init__(self, source_rate, target_rate):
        self.same = int(source_rate) == int(target_rate)
        self.step = float(source_rate) / float(target_rate)
        self.pos = 0.0
        self.tail = np.zeros(0, dtype=np.float32)

    def process(self, samples):
        if self.same:
            return samples
        data = np.concatenate([self.tail, samples])
        n = len(data)
        if n < 2 or (n - 1) < self.pos:
            self.tail = data
            return np.zeros(0, dtype=np.float32)
        count = int(np.floor((n - 1 - self.pos) / self.step)) + 1
        index = self.pos + np.arange(count) * self.step
        out = np.interp(index, np.arange(n), data).astype(np.float32)
        next_pos = self.pos + count * self.step
        drop = min(int(np.floor(next_pos)), n)
        self.tail = data[drop:]
        self.pos = next_pos - drop
        return out


def float_to_pcm(samples):
    clipped = np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0)
    return (clipped * 32767.0).astype("<i2").tobytes()


class PcmResampler:
    def __init__(self, source_rate, target_rate):
        self.resampler = Resampler(source_rate, target_rate)
        self.carry = b""

    def process(self, data):
        data = self.carry + data
        usable = len(data) - (len(data) % 2)
        self.carry = data[usable:]
        if not usable:
            return b""
        if self.resampler.same:
            return data[:usable]
        samples = np.frombuffer(data[:usable], dtype="<i2").astype(np.float32) / 32768.0
        out = self.resampler.process(samples)
        if len(out) == 0:
            return b""
        return float_to_pcm(out)
