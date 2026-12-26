#!/usr/bin/env python3
"""Sync a separate recording to a video and build a clean master.

  sync_audio.py VIDEO RECORDING OUT_DIR [--track N] [--report-only]

Writes to OUT_DIR:
  master.mov   untouched picture, audio track 1 = synced recording, audio track 2 = camera sound
  synced.wav   the synced recording on the video's timeline (the camera fills any part it missed)
  sync.json    offset, drift and how well the fit holds
"""
import argparse
import json
import os
from itertools import combinations

import numpy as np
import soundfile as sf
from scipy.ndimage import map_coordinates
from scipy.signal import butter, resample_poly, sosfilt

from common import RATE, die, probe, read_audio, run


def lag(a, b, n, band, near=None):
    """How far b sits inside a, in samples, by phase correlation, and how sharp the peak is."""
    r = np.fft.rfft(a, n) * np.conj(np.fft.rfft(b, n))
    r = np.fft.irfft(r / (np.abs(r) + 1e-9) ** 0.8 * band, n)
    if near:
        r = np.concatenate([r[-near:], r[:near]])
        k = int(r.argmax())
        return k - near, r.max() / r.std()
    k = int(r.argmax())
    return (k if k < n // 2 else k - n), r.max() / r.std()


def find_sync(cam, rec):
    # coarse: whole files at 8 kHz
    sos = butter(4, [200, 3500], "band", fs=8000, output="sos")
    c, r = (sosfilt(sos, resample_poly(x, 1, 6)).astype("f4") for x in (cam, rec))
    n = 1 << int(np.ceil(np.log2(len(c) + len(r))))
    k, sharp = lag(c, r, n, 1.0)
    coarse = k / 8000
    print(f"coarse offset {coarse:.3f} s, peak sharpness {sharp:.0f}")
    if sharp < 20:  # unrelated recordings score about 13, real pairs 50 or more
        die("these recordings do not match. Check that both are the same event, or try another --track")
    # fine: windows along the take, searched within 80 ms of the coarse answer
    lo, hi = max(0, -coarse), min(len(rec) / RATE, len(cam) / RATE - coarse)
    win = min(40.0, (hi - lo) / 2)
    if win < 3:
        die("the two recordings overlap by less than 6 seconds, or they are not the same event")
    w, m = int(win * RATE), int(0.08 * RATE)
    n = 1 << int(np.ceil(np.log2(2 * w)))
    f = np.fft.rfftfreq(n, 1 / RATE)
    band = ((f > 200) & (f < 6000)).astype(float)
    pts, hann = [], np.hanning(w)
    for t in np.linspace(lo, hi - win, max(3, min(30, int((hi - lo) / win * 2)))):
        i, j = int(t * RATE), int((t + coarse) * RATE)
        a, b = cam[j:j + w], rec[i:i + w]
        if len(a) < w or len(b) < w:
            continue
        k, q = lag(a * hann, b * hann, n, band, m)
        pts.append((t + win / 2, (j + k - i) / RATE, q))
    good = np.array([p for p in pts if p[2] > 5])
    if len(good) < 2:
        good = np.array(pts)
    slope = np.median([(q[1] - p[1]) / (q[0] - p[0]) for p, q in combinations(good, 2)])
    if good[-1, 0] - good[0, 0] < 300:
        slope = 0.0  # too short to tell drift from noise
    offset = np.median(good[:, 1] - slope * good[:, 0])
    miss = 1000 * (good[:, 1] - offset - slope * good[:, 0])
    return dict(offset_s=round(float(offset), 6), drift_ppm=round(float(slope * 1e6), 2),
                windows_used=len(good), windows_tried=len(pts), peak_sharpness=round(float(sharp), 1),
                typical_miss_ms=round(float(np.median(np.abs(miss))), 2),
                worst_miss_ms=round(float(np.abs(miss).max()), 2))


def lay_on_timeline(cam, rec, s):
    """Resample the recording onto the video clock. The camera fills the head and tail."""
    o, d, n = s["offset_s"], s["drift_ppm"] * 1e-6, len(cam)
    out = np.zeros_like(cam)
    a0 = max(0, int(np.ceil(o * RATE)))
    a1 = min(n, int((o + len(rec) / RATE * (1 + d)) * RATE) - 8)
    for a in range(a0, a1, 30 * RATE):
        b = min(a1, a + 30 * RATE)
        p = (np.arange(a, b) / RATE - o) / (1 + d) * RATE
        l, h = max(0, int(p[0]) - 32), int(p[-1]) + 32
        for c in range(cam.shape[1]):
            out[a:b, c] = map_coordinates(rec[l:h, c], [p - l], order=3, mode="nearest")
    gain = np.sqrt((out[a0:a1] ** 2).mean() / ((cam[a0:a1] ** 2).mean() + 1e-12))
    fill, f = cam * gain, int(0.25 * RATE)
    ramp = np.linspace(0, 1, f)[:, None]
    if a0 > f:
        out[:a0] = fill[:a0]
        out[a0:a0 + f] = fill[a0:a0 + f] * (1 - ramp) + out[a0:a0 + f] * ramp
    if n - a1 > f:
        out[a1:] = fill[a1:]
        out[a1 - f:a1] = out[a1 - f:a1] * (1 - ramp) + fill[a1 - f:a1] * ramp
    return np.clip(out, -1, 1), a0 / RATE, a1 / RATE


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("video"), p.add_argument("recording"), p.add_argument("out_dir")
    p.add_argument("--track", type=int, default=0, help="audio track of the recording to use (default 0)")
    p.add_argument("--video-track", type=int, default=0, help="audio track of the video that holds the camera sound")
    p.add_argument("--report-only", action="store_true", help="measure the sync and stop")
    a = p.parse_args()
    v = probe(a.video)
    os.makedirs(a.out_dir, exist_ok=True)
    cam, rec = read_audio(a.video, a.video_track, channels=2), read_audio(a.recording, a.track, channels=2)
    s = find_sync(cam.mean(1), rec.mean(1))
    print(json.dumps(s, indent=1))
    if s["typical_miss_ms"] > 10:
        print("WARNING: the windows disagree by more than 10 ms. Check a clap or a lip close-up by eye.")
    if a.report_only:
        return
    n = int(v["duration"] * RATE)
    cam = np.pad(cam, ((0, max(0, n - len(cam))), (0, 0)))[:n]
    out, s["recording_from_s"], s["recording_to_s"] = lay_on_timeline(cam, rec, s)
    wav = os.path.join(a.out_dir, "synced.wav")
    sf.write(wav, out, RATE, subtype="PCM_24")
    json.dump(s, open(os.path.join(a.out_dir, "sync.json"), "w"), indent=1)
    # copy the picture, and drop location and other phone metadata
    run(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-i", wav, "-map", "0:v:0", "-map", "1:a", "-map", f"0:a:{a.video_track}",
         "-c", "copy", "-c:a:0", "aac", "-b:a:0", "256k", "-map_metadata", "-1", "-map_metadata:s:v", "-1",
         "-map_metadata:s:a", "-1", "-metadata:s:a:0", "handler_name=Synced recording",
         "-metadata:s:a:1", "handler_name=Camera sound", "-avoid_negative_ts", "disabled", os.path.join(a.out_dir, "master.mov")])
    print(f"recording covers {s['recording_from_s']:.2f} to {s['recording_to_s']:.2f} s; camera sound fills the rest")


if __name__ == "__main__":
    main()
