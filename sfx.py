"""Synthesised sound design for the videos: suspense bed, whooshes, booms, ticks, risers and a chime.

Everything is generated from maths (no samples), so there is nothing to license and no copyright claims.
  build(starts, durs, cues, out_wav)  -> writes a 44.1 kHz stereo WAV the length of the video
cues per scene: set of "boom" (impact on the reveal), "tick" (clock ticking), "riser" (tension build-up
into the next scene), "chime" (bright ending), "quiet" (no whoosh).
"""
import wave

import numpy as np

SR = 44100
rng = np.random.default_rng(7)


def _t(sec):
    return np.arange(int(sec * SR)) / SR


def _lowpass(x, a):  # one-pole low-pass; a can be an array (0..1, higher = brighter)
    if np.isscalar(a):  # same filter as a truncated exponential kernel (fast)
        k = a * (1 - a) ** np.arange(int(8 / a))
        return np.convolve(x, k)[: len(x)]
    y = np.empty_like(x)
    acc = 0.0
    a = np.broadcast_to(a, x.shape)
    for i in range(len(x)):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    return y


def _norm(x, peak):
    m = np.max(np.abs(x)) or 1
    return x / m * peak


def whoosh(sec=0.7):
    t = _t(sec)
    n = rng.standard_normal(len(t))
    sweep = 0.02 + 0.35 * np.sin(np.pi * t / sec) ** 2
    env = np.sin(np.pi * (t / sec) ** 0.7) ** 2
    return _norm(_lowpass(n, sweep) * env, 0.5)


def boom(sec=1.6):
    t = _t(sec)
    f = 38 + 90 * np.exp(-t * 9)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.6)
    click = _lowpass(rng.standard_normal(len(t)), 0.3) * np.exp(-t * 60)
    sub = np.sin(2 * np.pi * 32 * t) * np.exp(-t * 1.6) * 0.6
    return _norm(body + 0.35 * click + sub, 0.9)


def tick(sec=0.09):
    t = _t(sec)
    return _norm(np.sin(2 * np.pi * 2300 * t) * np.exp(-t * 90) + 0.4 * np.sin(2 * np.pi * 4100 * t) * np.exp(-t * 140), 0.35)


def riser(sec=1.6):
    t = _t(sec)
    f = 180 * (2 ** (2.2 * t / sec))
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR)
    noise = _lowpass(rng.standard_normal(len(t)), 0.05 + 0.4 * t / sec)
    env = (t / sec) ** 2.2
    return _norm((0.5 * tone + noise) * env, 0.45)


def chime(sec=2.4):
    t = _t(sec)
    x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in
            [(784, 1, 2.2), (1175, 0.6, 2.8), (1568, 0.4, 3.5), (2349, 0.25, 4.5)])
    t2 = t[: int(1.9 * SR)]
    y = np.zeros_like(t)
    y[int(0.5 * SR):int(0.5 * SR) + len(t2)] = sum(a * np.sin(2 * np.pi * f * t2) * np.exp(-t2 * d) for f, a, d in
                                                     [(1047, 1, 2.2), (1568, 0.6, 2.8), (2093, 0.4, 3.5)])
    return _norm(x + y, 0.45)


def bed(sec):
    """Low suspense drone with a slow heartbeat pulse."""
    t = _t(sec)
    drone = (np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 82.4 * t + 1) + 0.3 * np.sin(2 * np.pi * 110.3 * t))
    drone *= 0.65 + 0.35 * np.sin(2 * np.pi * 0.08 * t)
    air = _lowpass(rng.standard_normal(len(t)), 0.015) * 3
    beat = np.zeros_like(t)
    thump = np.sin(2 * np.pi * 48 * _t(0.25)) * np.exp(-_t(0.25) * 18)
    for s in np.arange(0.4, sec - 0.5, 1.25):  # lub-dub
        for off, g in ((0, 1.0), (0.28, 0.6)):
            i = int((s + off) * SR)
            j = min(len(beat), i + len(thump))
            beat[i:j] += g * thump[: j - i]
    fade = np.minimum(1, np.minimum(t / 1.5, (sec - t) / 1.5))
    return _norm(drone + air, 0.16) * fade + _norm(beat, 0.22) * fade


def build(starts, durs, cues, out_wav):
    total = starts[-1] + durs[-1]
    mix = bed(total)

    def add(clip, at, gain=1.0):
        i = int(at * SR)
        if i >= len(mix):
            return
        j = min(len(mix), i + len(clip))
        mix[i:j] += gain * clip[: j - i]

    w, b, tk, rs, ch = whoosh(), boom(), tick(), riser(), chime()
    for k, (s, d, c) in enumerate(zip(starts, durs, cues)):
        c = c or set()
        if k > 0 and "quiet" not in c:
            add(w, s - 0.35, 0.8)
        if "boom" in c:
            add(b, s + 0.55, 0.9)
        if "tick" in c:
            for x in np.arange(s + 0.3, s + d - 0.4, 0.5):
                add(tk, x, 0.8)
        if "riser" in c and k + 1 < len(starts):
            add(rs, starts[k + 1] - 1.6, 0.8)
        if "chime" in c:
            add(ch, s + 0.2, 0.9)
    mix = np.clip(mix, -0.98, 0.98)
    st = np.repeat((mix * 32767).astype("<i2")[:, None], 2, axis=1)
    with wave.open(str(out_wav), "wb") as o:
        o.setnchannels(2)
        o.setsampwidth(2)
        o.setframerate(SR)
        o.writeframes(st.tobytes())
    return out_wav
