"""Synthesise a small UI sound pack (48 kHz stereo WAV, peak-normalised).

    .venvs/clearvoice/bin/python scripts/make_sfx.py OUT_DIR [--peak -12] [--fps 30]

Sounds (names are what the sfx plan refers to):
  swish-in   0.60 s  air swish, filter sweeps up; matches the 0.6 s split move-in
  swish-out  0.45 s  softer swish sweeping down; split move-out
  card-in    0.28 s  short whoosh; a card swapping in inside a block
  tick       0.09 s  soft glassy click; a checklist chip landing

Deterministic (fixed seed), so a re-run gives identical files.
"""
import argparse
import os
import wave

import numpy as np

SR = 48000


def svf_bandpass(x, f0, q=1.2):
    """Chamberlin state-variable band-pass with a per-sample cutoff array."""
    low = band = 0.0
    out = np.empty_like(x)
    damp = 1.0 / q
    for i in range(len(x)):
        f = 2.0 * np.sin(np.pi * min(f0[i], SR / 6) / SR)
        high = x[i] - low - damp * band
        band += f * high
        low += f * band
        out[i] = band
    return out


def env(n, attack, release_pow=2.0):
    """Rise over `attack` fraction of n, then fall with a power curve."""
    t = np.linspace(0, 1, n)
    a = np.clip(t / attack, 0, 1) ** 1.5
    r = np.clip((1 - t) / (1 - attack), 0, 1) ** release_pow
    return a * r


def swish(dur, f_start, f_end, attack, q, rng):
    n = int(dur * SR)
    noise = rng.standard_normal(n)
    t = np.linspace(0, 1, n)
    f0 = f_start * (f_end / f_start) ** (t ** 0.8)   # exponential sweep
    y = svf_bandpass(noise, f0, q)
    # a second, airier layer an octave up for the "glass" top
    y2 = svf_bandpass(rng.standard_normal(n), f0 * 2.2, q * 0.8)
    y = (y + 0.35 * y2) * env(n, attack)
    # one-pole low-pass at ~9 kHz: keeps the air, drops harsh hiss
    a = np.exp(-2 * np.pi * 9000 / SR)
    out = np.empty_like(y)
    acc = 0.0
    for i in range(n):
        acc = (1 - a) * y[i] + a * acc
        out[i] = acc
    return out


def tick(rng):
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * 1650 * t) * np.exp(-t / 0.018)
    ring = 0.35 * np.sin(2 * np.pi * 3300 * t + 0.4) * np.exp(-t / 0.010)
    low = 0.30 * np.sin(2 * np.pi * 620 * t) * np.exp(-t / 0.012)
    click = np.zeros(n)
    k = int(0.002 * SR)
    click[:k] = rng.standard_normal(k) * np.linspace(1, 0, k) * 0.25
    y = body + ring + low + click
    y[: int(0.0015 * SR)] *= np.linspace(0, 1, int(0.0015 * SR))  # no hard edge
    return y


def write(path, y, peak_db, fps):
    y = y / np.max(np.abs(y)) * 10 ** (peak_db / 20)
    fade = int(0.004 * SR)
    y[-fade:] *= np.linspace(1, 0, fade)
    # Edits snaps a sound's length DOWN to whole frames: pad with silence to the next frame
    frame = SR / fps
    n = int(np.ceil(len(y) / frame - 1e-9) * frame + 0.5)
    y = np.concatenate([y, np.zeros(n - len(y))])
    pcm = (np.clip(y, -1, 1) * 32767).astype("<i2")
    stereo = np.repeat(pcm[:, None], 2, axis=1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(stereo.tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--peak", type=float, default=-12.0)
    ap.add_argument("--fps", type=float, default=30.0, help="project frame rate (pads to whole frames)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rng = np.random.default_rng(7)
    sounds = {
        "swish-in": swish(0.60, 350, 4800, 0.62, 3.0, rng),
        "swish-out": swish(0.45, 3800, 450, 0.30, 3.0, rng),
        "card-in": swish(0.28, 800, 4400, 0.55, 3.0, rng),
        "tick": tick(rng),
    }
    for name, y in sounds.items():
        p = os.path.join(a.out, f"{name}.wav")
        write(p, y, a.peak, a.fps)
        print(p, f"sound {len(y) / SR:.3f}s, file padded to whole frames at {a.fps:g} fps")


if __name__ == "__main__":
    main()
