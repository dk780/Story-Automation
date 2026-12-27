"""Sound effects synthesised in code (no downloads, no copyright): pop, whoosh, ding, coin, tada, boing, sparkle, tick."""
import wave
import numpy as np

SR = 44100


def _t(sec):
    return np.arange(int(sec * SR)) / SR


def pop():
    t = _t(0.14); f = 820 * np.exp(-t * 16) + 180
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 26) * 0.9


def tick():
    t = _t(0.05); return (np.random.RandomState(1).randn(len(t)) * np.exp(-t * 90) * 0.5) * 0.7


def whoosh():
    t = _t(0.42); rs = np.random.RandomState(2); x = rs.randn(len(t)); y = np.zeros_like(x); a = 0.0
    for i in range(len(x)):
        a = 0.985 - 0.12 * min(1, i / (len(x) * 0.5))
        y[i] = (y[i - 1] if i else 0) * a + x[i] * (1 - a)
    env = np.minimum(t / 0.12, 1) * np.minimum((0.42 - t) / 0.2, 1)
    return y / (np.abs(y).max() + 1e-9) * env * 0.7


def ding():
    t = _t(0.9); return (np.sin(2 * np.pi * 1320 * t) + 0.5 * np.sin(2 * np.pi * 1980 * t) + 0.25 * np.sin(2 * np.pi * 2640 * t)) * np.exp(-t * 4.5) * 0.45


def coin():
    t = _t(0.38); a = np.sin(2 * np.pi * 2200 * t) * np.exp(-t * 18); b = np.zeros_like(t); k = int(0.075 * SR)
    b[k:] = np.sin(2 * np.pi * 3300 * t[:-k]) * np.exp(-t[:-k] * 14)
    return (a + b) * 0.55


def tada():
    out = np.zeros(int(1.2 * SR))
    for i, f in enumerate((523.25, 659.25, 783.99, 1046.5)):
        t = _t(0.9); s = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)) * np.exp(-t * 3.2) * 0.35
        k = int(i * 0.1 * SR); out[k:k + len(s)] += s[:len(out) - k]
    return out


def boing():
    t = _t(0.5); f = 220 + 320 * np.exp(-t * 6) * np.sin(2 * np.pi * 7 * t) ** 2 + 120 * t
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6) * 0.6


def sparkle():
    out = np.zeros(int(0.8 * SR)); rs = np.random.RandomState(3)
    for i in range(6):
        t = _t(0.25); f = rs.choice([2093, 2637, 3136, 3951]); s = np.sin(2 * np.pi * f * t) * np.exp(-t * 14) * 0.3
        k = int(rs.uniform(0, 0.5) * SR); out[k:k + len(s)] += s[:len(out) - k]
    return out


BANK = {"pop": pop, "tick": tick, "whoosh": whoosh, "ding": ding, "coin": coin, "tada": tada, "boing": boing, "sparkle": sparkle}
_cache = {}


def track(events, seconds, gain=0.55):
    """events: [(time_s, name, gain)] -> mono float32 array of the whole video"""
    out = np.zeros(int((seconds + 1) * SR), np.float32)
    for tm, name, g in events:
        if name not in BANK:
            continue
        if name not in _cache:
            _cache[name] = BANK[name]().astype(np.float32)
        s = _cache[name]; k = int(max(0, tm) * SR)
        if k < len(out):
            out[k:k + len(s)] += s[:len(out) - k] * g * gain
    return np.clip(out, -1, 1)


def write_wav(path, mono):
    st = np.stack([mono, mono], 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype("<i2").tobytes())
