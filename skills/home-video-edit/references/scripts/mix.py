#!/usr/bin/env python3
"""Mix voices, music and sound effects for an edit list.

  mix.py EDIT.json WORK_DIR --voice VOICE.wav [--under 17] [--gap 11] [--loudness -14.5]

VOICE.wav is the full-length file from clean_voice.py, on the same timeline as the master.
Writes voice.wav, music.wav, fx.wav and the finished mix.wav to WORK_DIR, and prints how loud each
effect is against the talking around it.
"""
import argparse
import os
import re

import numpy as np
import soundfile as sf
from scipy.ndimage import uniform_filter1d

from common import RATE, clock, die, frames, load_edit, momentary, place, read_audio, run, speech_level

STEP = 0.05
SPEECH = -26.0  # working level for talking before the final loudness pass


def db(x):
    return 10 ** (np.asarray(x) / 20)


def curve(g, n):
    return np.interp(np.arange(n), (np.arange(len(g)) * STEP + 0.2) * RATE, g)


def cut_voice(edit, path, total):
    """Lay each clip's voices end to end, evened out, with 25 ms crossfades to avoid clicks."""
    src, sr = sf.read(path, dtype="float32")
    if sr != RATE:
        die(f"{path} is {sr} Hz, expected {RATE}")
    if src.ndim > 1:
        src = src.mean(1)
    out, xf, f = np.zeros(total + RATE), int(0.025 * RATE), 0
    ramp = np.sin(np.linspace(0, np.pi / 2, xf))
    for c in edit["clips"]:
        n, s, i = frames(c, edit["fps"]) * RATE // edit["fps"], f * RATE // edit["fps"], int(round(c["in"] * RATE))
        f += frames(c, edit["fps"])
        slow = c.get("slow", 1)
        lead = min(xf // 2, i, s) if slow == 1 else 0
        if slow == 1:
            x = src[i - lead:i + n + xf // 2].astype(float)
        else:
            q = src[i:i + int((c["out"] - c["in"]) * RATE)]
            x = np.interp(np.arange(n) / slow, np.arange(len(q)), q)
        level = speech_level(momentary(x))
        if level is not None:
            x = x * db(np.clip(SPEECH - level, -6, 8))
        x = x * db(c.get("voice_gain_db", 0))
        if len(x) > 2 * xf:
            x[:xf] *= ramp
            x[-xf:] *= ramp[::-1]
        out[s - lead:s - lead + len(x)] += x
    return out[:total]


def when(edit, ref):
    """'clip' or 'clip@source_time' as edit time."""
    name, _, t = ref.partition("@")
    return place(edit, name, float(t) if t else None)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("edit"), p.add_argument("work")
    p.add_argument("--voice", required=True)
    p.add_argument("--under", type=float, default=17, help="dB the music sits below talking (default 17)")
    p.add_argument("--gap", type=float, default=11, help="dB below talking when nobody talks (default 11)")
    p.add_argument("--loudness", type=float, default=-14.5, help="LUFS of the finished mix (default -14.5)")
    a = p.parse_args()
    edit = load_edit(a.edit)
    os.makedirs(a.work, exist_ok=True)
    W = lambda f: os.path.join(a.work, f)
    fps = edit["fps"]
    total = sum(frames(c, fps) for c in edit["clips"]) * RATE // fps
    voice = cut_voice(edit, a.voice, total)
    sf.write(W("voice_raw.wav"), voice, RATE, subtype="FLOAT")
    run(["ffmpeg", "-v", "error", "-y", "-i", W("voice_raw.wav"), "-af",
         "acompressor=threshold=-23dB:ratio=2.5:attack=6:release=160:knee=6:makeup=1.4,deesser=i=0.2",
         "-c:a", "pcm_f32le", W("voice.wav")])
    voice = sf.read(W("voice.wav"), dtype="float32")[0][:total].astype(float)
    loud = momentary(voice)
    speech = speech_level(loud)
    if speech is None:
        die("no speech in this edit")

    # talking pulls the music down fast and lets it back up slowly after half a second of quiet
    short = momentary(voice, 0.1)
    short = np.pad(short, (0, max(0, len(loud) - len(short))), mode="edge")[:len(loud)]
    duck, g, hold = np.zeros(len(loud)), 0.0, 0
    for i, on in enumerate(short > speech - 12):
        hold = 10 if on else max(0, hold - 1)
        g += ((1.0 if hold else 0.0) - g) * (0.7 if hold else 0.08)
        duck[i] = g
    music_db = -a.gap - (a.under - a.gap) * duck
    voice_db = np.zeros(len(loud))

    fx = np.zeros((total, 2))
    for c in edit["clips"]:
        for x in c.get("fx", []):
            t = place(edit, c["id"], x["at"])
            s = read_audio(x["file"], channels=2).astype(float)
            s = s[int(np.argmax(np.abs(s).max(1) > 0.1 * np.abs(s).max())):]  # start on the hit itself
            if x.get("length"):
                s = s[:int(x["length"] * RATE)].copy()
            f = min(len(s) // 4, int(0.05 * RATE)) if not x.get("fade") else int(x["fade"] * RATE)
            s[-f:] *= np.linspace(1, 0, f)[:, None]
            i, k = int(t * RATE), int(t / STEP)
            near = speech_level(loud[max(0, k - 160):k + 160])
            near = speech if near is None else near
            own = momentary(s.mean(1)).max()
            want = near + x.get("above_voice_db", 1.5)
            s = (s * db(want - own))[:total - i]
            fx[i:i + len(s)] += s
            m = int(min(len(s) / RATE, x.get("duck_for", 0.9)) / STEP) + 1
            music_db[max(0, k - 1):k + m] -= x.get("duck_music_db", 14)
            if x.get("duck_voice_db"):
                voice_db[max(0, k - 1):k + m] -= x["duck_voice_db"]
            print(f"effect at {clock(t)}: {want - near:+.1f} dB against the talking around it")

    voice = voice * db(curve(uniform_filter1d(voice_db, 3), total))
    music = np.zeros((total, 2))
    for m in edit.get("music", []):
        t0 = when(edit, m["start"]) if m.get("start") else 0.0
        t1 = when(edit, m["end"]) if m.get("end") else total / RATE
        if t1 <= t0:
            die("a music cue ends before it starts")
        x = read_audio(m["file"], start=m.get("offset", 0) or None, length=t1 - t0, channels=2).astype(float).copy()
        own = momentary(x.mean(1))
        x *= db(speech + m.get("gain_db", 0) - np.median(own[own > -60]))
        for k, end in ((m.get("fade_in", 0.01), 0), (m.get("fade_out", 0.1), 1)):
            r = np.linspace(0, 1, max(2, min(len(x), int(k * RATE))))[:, None]
            if end:
                x[-len(r):] *= r[::-1]
            else:
                x[:len(r)] *= r
        i = int(t0 * RATE)
        x = x[:total - i]
        music[i:i + len(x)] += x
    music *= db(curve(uniform_filter1d(music_db, 3), total))[:, None]

    both = np.column_stack([voice, voice])
    for name, x in (("voice", both), ("music", music), ("fx", fx), ("mix_raw", both + music + fx)):
        sf.write(W(f"{name}.wav"), x, RATE, subtype="FLOAT")

    def loudness(f):
        e = run(["ffmpeg", "-hide_banner", "-nostats", "-i", f, "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"]).stderr
        return float(re.findall(r"I:\s+(-?[\d.]+)", e)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+|-inf)", e)[-1])
    # The limiter looks ahead, which would leave the sound late. latency=1 takes that delay back out.
    gain = a.loudness - loudness(W("mix_raw.wav"))[0]
    for _ in range(3):
        run(["ffmpeg", "-v", "error", "-y", "-i", W("mix_raw.wav"), "-af",
             f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.80:attack=4:release=90:level=0:latency=1,"
             f"aresample=48000,apad=whole_len={total},atrim=end_sample={total}", "-c:a", "pcm_s24le", W("mix.wav")])
        got, peak = loudness(W("mix.wav"))
        if abs(got - a.loudness) < 0.3:
            break
        gain += a.loudness - got
    mm = momentary(music.mean(1))
    n = min(len(mm), len(loud))
    talk = (loud[:n] >= np.percentile(loud[loud > -60], 45)) & (mm[:n] > -75)
    if talk.any():
        print(f"music sits {np.median((loud[:n] - mm[:n])[talk]):.1f} dB below talking")
    print(f"finished mix: {got:.1f} LUFS, peak {peak:.1f} dB, {total / RATE:.2f} s")


if __name__ == "__main__":
    main()
