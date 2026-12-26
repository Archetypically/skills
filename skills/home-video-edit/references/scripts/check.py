#!/usr/bin/env python3
"""Check a finished edit against its edit list and its master.

  check.py EDIT.json FINISHED.mp4 --sheet SHEET.jpg [--camera-track 1]

Measures sound against the camera's own microphone and picture against the source frames in every
clip, reads loudness and peaks, and makes a contact sheet with the start, middle and end of each shot.
"""
import argparse
import re
import subprocess

import cv2
import numpy as np
from scipy.signal import butter, correlate, sosfilt

from common import RATE, clock, load_edit, probe, read_audio, run, timeline
from render import framing


def picture_offset(edit, src, finished, c, t):
    """How late rendered frames are against the source, in ms. Skips moments where nothing moves."""
    fps, W, H, out = edit["fps"], src["width"], src["height"], []
    for k, s in enumerate(c["shots"]):
        end = c["shots"][k + 1]["at"] if k + 1 < len(c["shots"]) else c["out"]
        for u in (0.35, 0.65):
            n = round((s["at"] + (end - s["at"]) * u - c["in"]) * fps)
            T = c["in"] + n / fps
            if end - s["at"] < 0.8 or T < 0.2:
                continue
            p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t + (n - 0.5) / fps:.4f}", "-i", finished, "-an", "-vf",
                                "scale=480:270", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                               stdout=subprocess.PIPE)
            got = np.frombuffer(p.stdout, "u1")
            # every source frame within 0.12 s, with its real timestamp
            p = subprocess.run(["ffmpeg", "-v", "info", "-ss", f"{T - 0.12:.4f}", "-t", "0.24", "-i", edit["source"], "-an",
                                "-vf", "showinfo", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            at = [float(x) - 0.12 for x in re.findall(rb"pts_time:\s*(-?[\d.]+)", p.stderr)]
            near = np.frombuffer(p.stdout, "u1")
            if len(got) != 480 * 270 or len(near) != len(at) * W * H or len(at) < 5:
                continue
            cx, cy, z = framing(c["shots"], k, T, end, edit["face_tracks"], H, W)
            w, h = W / z, H / z
            x0, y0 = min(max(cx - w / 2, 0), W - w), min(max(cy - h / 2, 0), H - h)
            M = np.array([[w / 480, 0, x0], [0, h / 270, y0]])
            got, err = cv2.GaussianBlur(got.reshape(270, 480), (0, 0), 1.5).astype("f4"), []
            for f in near.reshape(-1, H, W):
                q = cv2.warpAffine(cv2.GaussianBlur(f, (0, 0), 1.5 * w / 480), M, (480, 270),
                                   flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP).astype("f4")
                q = (q - q.mean()) / (q.std() + 1e-3) * got.std() + got.mean()  # ignore the color change
                err.append(float(((q - got) ** 2).mean()))
            i = int(np.argmin(err))
            if err[i] < 0.6 * np.mean(err):
                out.append(-1000 * at[i])
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("edit"), p.add_argument("finished")
    p.add_argument("--sheet", required=True)
    p.add_argument("--camera-track", type=int, default=1, help="master audio track with the camera sound (default 1)")
    p.add_argument("--quick", action="store_true", help="skip the picture timing check")
    a = p.parse_args()
    edit, v = load_edit(a.edit), probe(a.finished)
    clips, fps, bad = timeline(edit), edit["fps"], 0
    want = clips[-1][1] + clips[-1][2]
    print(f"length {v['duration']:.2f} s, edit list says {want:.2f} s")
    bad += abs(v["duration"] - want) > 0.1

    y = read_audio(a.finished)
    cam_track = min(a.camera_track, probe(edit["source"])["audio_tracks"] - 1)
    sos, off = butter(3, [400, 3500], "band", fs=RATE, output="sos"), []
    for c, t, d in clips:
        if c.get("slow", 1) != 1 or d < 1:
            continue
        x = sosfilt(sos, y[int(t * RATE):int((t + d) * RATE)])
        z = sosfilt(sos, read_audio(edit["source"], cam_track, start=c["in"] or None, length=d))
        n = min(len(x), len(z))
        r, w = np.abs(correlate(x[:n], z[:n], "full", "fft")), int(0.1 * RATE)
        r = r[n - 1 - w:n + w]
        if r.max() > 8 * np.median(r):  # music or quiet clips give no clear match, so skip them
            off.append((c["id"], (int(r.argmax()) - w) / RATE * 1000))
    if off:
        ms = np.array([o for _, o in off])
        print(f"sound against the camera microphone: {np.median(ms):+.1f} ms typical, {len(off)} of {len(clips)} clips measured")
        for name, o in off:
            if abs(o) > 20:
                print(f"  look at {name}: {o:+.0f} ms")
        bad += abs(np.median(ms)) > 12
    else:
        print("sound sync could not be measured in any clip")

    src, late = probe(edit["source"]), []
    if not a.quick:
        for c, t, d in clips:
            if c.get("slow", 1) == 1 and not c.get("overlay") and not c.get("gray"):
                late += picture_offset(edit, src, a.finished, c, t)
    if late:
        print(f"picture against the source: {np.median(late):+.1f} ms typical, {len(late)} moments with enough movement to tell")
        bad += abs(np.median(late)) > 25
    cap = cv2.VideoCapture(a.finished)

    def grab(video, t, rate):
        video.set(cv2.CAP_PROP_POS_FRAMES, max(0, round(t * rate)))
        return video.read()[1]
    cells = []
    for c, t, d in clips:
        s = c["shots"]
        for k in range(len(s)):
            a0 = t + (s[k]["at"] - c["in"]) * c.get("slow", 1)
            a1 = t + (s[k + 1]["at"] - c["in"]) * c.get("slow", 1) if k + 1 < len(s) else t + d
            for q in (a0 + 0.2, (a0 + a1) / 2, a1 - 0.07):
                f = grab(cap, min(q, v["duration"] - 0.05), fps)
                if f is None:
                    print(f"  no frame at {clock(q)}")
                    bad += 1
                    continue
                f = cv2.resize(f, (384, int(384 * f.shape[0] / f.shape[1])), interpolation=cv2.INTER_AREA)
                for col, th in (((0, 0, 0), 4), ((0, 255, 255), 2)):
                    cv2.putText(f, f"{c['id']} {clock(q)}", (8, 24), 0, 0.6, col, th)
                cells.append(f)
    cells += [np.zeros_like(cells[0])] * (-len(cells) % 6)
    cv2.imwrite(a.sheet, np.vstack([np.hstack(cells[i:i + 6]) for i in range(0, len(cells), 6)]))
    print(f"contact sheet: {a.sheet}")

    e = run(["ffmpeg", "-hide_banner", "-nostats", "-i", a.finished, "-vn", "-af", "ebur128=peak=true:framelog=quiet",
             "-f", "null", "-"]).stderr
    lufs, peak = re.findall(r"I:\s+(-?[\d.]+)", e)[-1], float(re.findall(r"Peak:\s+(-?[\d.]+)", e)[-1])
    print(f"loudness {lufs} LUFS, peak {peak} dB")
    bad += peak > -0.5
    print("needs a look" if bad else "measurements pass. Someone still has to listen to it")


if __name__ == "__main__":
    main()
