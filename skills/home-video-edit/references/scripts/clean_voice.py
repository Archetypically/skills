#!/usr/bin/env python3
"""Bring voices forward and push room noise down, keeping the laughter.

  clean_voice.py MASTER OUT.wav --model DENOISER.onnx [--track 0] [--from S --to S]
  clean_voice.py MASTER OUT.wav --denoised OTHER.wav

Run it on the master, never on an already processed file, so noise reduction does not stack.
The result is one mono voice file on the master's timeline. --from and --to clean only that part and
leave silence around it, which is quicker for a snippet. --model takes a DPDFNet 48 kHz model for
sherpa-onnx. --denoised takes the full-length output of any other denoiser instead.
"""
import argparse
import os
import tempfile

import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, sosfilt

from common import RATE, die, momentary, probe, read_audio, run, speech_level

HOP = 480  # levels are tracked 100 times a second
BAND = butter(2, [250, 5000], "band", fs=RATE, output="sos")


def level(x, seconds):
    n = len(x) // HOP
    e = (sosfilt(BAND, x)[:n * HOP].reshape(n, HOP) ** 2).mean(1)
    return 10 * np.log10(uniform_filter1d(e, max(1, int(seconds * 100))) + 1e-12)


def curve(g, n):
    return np.interp(np.arange(n), np.arange(len(g)) * HOP + HOP / 2, g)


def denoise(x, model, threads):
    try:
        import sherpa_onnx as so
    except ImportError:
        die("pip install sherpa-onnx, or pass --denoised")
    m = so.OfflineSpeechDenoiserModelConfig(dpdfnet=so.OfflineSpeechDenoiserDpdfNetModelConfig(model=model),
                                            num_threads=threads)
    d = so.OfflineSpeechDenoiser(so.OfflineSpeechDenoiserConfig(model=m))
    if d.sample_rate != RATE:
        die(f"this model works at {d.sample_rate} Hz. Use a 48 kHz one")
    y, block, pad = np.zeros_like(x), 60 * RATE, RATE
    for s in range(0, len(x), block):  # 60 s blocks with 1 s either side keep memory flat
        l, r, e = max(0, s - pad), min(len(x), s + block + pad), min(len(x), s + block)
        q = np.asarray(d.run(x[l:r], RATE).samples, "f4")
        q = np.pad(q, (0, max(0, r - l - len(q))))
        y[s:e] = q[s - l:e - l]
        print(f"denoised {e / RATE:.0f} of {len(x) / RATE:.0f} s", flush=True)
    return y


def blend(raw, den, keep):
    """Cleaned speech plus a little of the original. Laughter the model removed gets the original back."""
    er, ed = level(raw, 0.08), level(den, 0.08)
    lost = np.clip((er - ed - 5) / 7, 0, 1) * np.clip((er + 36) / 6, 0, 1)
    lost = uniform_filter1d(maximum_filter1d(lost, 9), 13)
    talk = uniform_filter1d(maximum_filter1d((ed > -42).astype(float), 25), 21)
    w = 0.4 * keep + 0.6 * keep * talk
    w = w + (0.85 - w) * lost
    return den * curve(1 - w, len(raw)) + raw * curve(w, len(raw)), float((lost > 0.5).mean())


def even_out(x):
    """Slowly bring far voices up to near ones, only while someone is talking."""
    e = level(x, 0.25)
    on = e > -46
    if not on.any():
        die("no speech found in this part")
    active = maximum_filter1d(on.astype(float), 41) > 0
    i = np.where(on)[0]
    g = np.interp(np.arange(len(e)), i, np.clip(-24 - e[i], -8, 11))
    g = uniform_filter1d(g, 45)
    g = uniform_filter1d(np.where(active, g, np.minimum(g, 0)), 15)
    return x * 10 ** (curve(g, len(x)) / 20)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("master"), p.add_argument("out")
    p.add_argument("--model"), p.add_argument("--denoised")
    p.add_argument("--track", type=int, default=0)
    p.add_argument("--from", dest="a", type=float, default=0.0)
    p.add_argument("--to", dest="b", type=float)
    p.add_argument("--keep", type=float, default=0.18, help="share of original sound left under speech (default 0.18)")
    p.add_argument("--threads", type=int, default=os.cpu_count())
    o = p.parse_args()
    if bool(o.model) == bool(o.denoised):
        die("pass one of --model or --denoised")
    total = probe(o.master)["duration"]
    b = min(o.b or total, total)
    raw = read_audio(o.master, o.track, start=o.a or None, length=b - o.a).copy()
    ref = speech_level(momentary(raw))
    if ref is None:
        die("this part is silent")
    gain = 10 ** ((-26 - ref) / 20)  # the thresholds above assume speech near -26 dB
    raw *= gain
    if o.denoised:
        den = read_audio(o.denoised, start=o.a or None, length=b - o.a) * gain
        den = np.pad(den, (0, max(0, len(raw) - len(den))))[:len(raw)]
    else:
        den = denoise(raw, o.model, o.threads)
    v, share = blend(raw, den, o.keep)
    with tempfile.TemporaryDirectory() as t:
        sf.write(f"{t}/a.wav", v, RATE, subtype="FLOAT")
        run(["ffmpeg", "-v", "error", "-y", "-i", f"{t}/a.wav", "-af",
             "highpass=f=85,equalizer=f=280:t=q:w=1:g=-2.5,equalizer=f=3000:t=q:w=0.9:g=3,"
             "equalizer=f=8500:t=q:w=0.8:g=1", "-c:a", "pcm_f32le", f"{t}/b.wav"])
        v = sf.read(f"{t}/b.wav", dtype="float32")[0][:len(raw)]
    v = even_out(v)
    full = np.zeros(int(total * RATE), "f4")
    i = int(o.a * RATE)
    v = v[:len(full) - i]
    full[i:i + len(v)] = v
    sf.write(o.out, np.clip(full, -1, 1), RATE, subtype="PCM_24")

    def room(x):  # distance from talking down to the quiet moments
        m = momentary(x)
        return speech_level(m) - np.percentile(m, 10)
    print(f"speech above the room: {room(raw):.1f} dB before, {room(v):.1f} dB after")
    print(f"original sound restored for laughter in {100 * share:.0f}% of this part")
    print("These are measurements. Someone has to listen for thin or watery voices.")


if __name__ == "__main__":
    main()
