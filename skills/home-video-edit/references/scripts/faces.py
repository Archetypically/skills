#!/usr/bin/env python3
"""Find faces and follow one of them, so a zoom can be framed on the eyes.

  faces.py MASTER --model face_landmarker.task --at SECONDS [--picture out.jpg]
  faces.py MASTER --model face_landmarker.task --track NAME START END X Y --out faces.json

--at lists every face in one frame with its eye position, its height and the zoom that makes it a
tight close-up. --track follows the face nearest to X Y and adds it to faces.json under NAME.
Look at the picture before trusting a name: the script does not know who anyone is.
"""
import argparse
import json
import os
import subprocess
import sys

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter

from common import clock, die, probe

TIGHT = 0.38  # a close-up puts the face at about this share of the picture height


def landmarker(model):
    try:
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision
    except ImportError:
        die("pip install mediapipe")
    if not os.path.exists(model):
        die(f"no model at {model}. The reference on picture says where to get it")
    # the library logs to the raw error stream, so point that away and keep Python's own messages
    sys.stderr = os.fdopen(os.dup(2), "w")
    os.dup2(os.open(os.devnull, os.O_WRONLY), 2)
    opts = vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=model), num_faces=4,
                                        min_face_detection_confidence=0.4)
    lm = vision.FaceLandmarker.create_from_options(opts)
    return lm, lambda f: lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(f)))


def in_tile(detect, frame, x0, y0, size):
    """Faces in one square tile as (eye x, eye y, face height). Small faces need small tiles."""
    t = frame[max(0, y0):y0 + size, max(0, x0):x0 + size]
    if min(t.shape[:2]) < 40:
        return []
    h, w = t.shape[:2]
    out = []
    for l in detect(t).face_landmarks:
        px = lambda k: np.array([l[k].x * w + max(0, x0), l[k].y * h + max(0, y0)])
        eye = (px(33) + px(263)) / 2
        out.append((float(eye[0]), float(eye[1]), float(np.hypot(*(px(152) - px(10))))))
    return out


def all_faces(detect, frame):
    H, W = frame.shape[:2]
    found = []
    for size in (int(min(H, W) * k) for k in (0.95, 0.55, 0.32)):
        step = size // 2
        for y in range(0, max(1, H - size // 2), step):
            for x in range(0, max(1, W - size // 2), step):
                for f in in_tile(detect, frame, min(x, W - size), min(y, H - size), size):
                    if all(np.hypot(f[0] - g[0], f[1] - g[1]) > 0.6 * max(f[2], g[2]) for g in found):
                        found.append(f)
    return sorted(found)


def frames_between(path, v, a, b, rate):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{a:.4f}", "-t", f"{max(b - a, 0.05):.4f}", "-i", path, "-an",
                          "-vf", f"fps={rate}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size, i = v["width"] * v["height"] * 3, 0
    while len(buf := p.stdout.read(size)) == size:
        yield a + i / rate, np.frombuffer(buf, "u1").reshape(v["height"], v["width"], 3)
        i += 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("master")
    p.add_argument("--model", required=True)
    p.add_argument("--at", type=float)
    p.add_argument("--picture")
    p.add_argument("--track", nargs=5, metavar=("NAME", "START", "END", "X", "Y"))
    p.add_argument("--out", default="faces.json")
    a = p.parse_args()
    v = probe(a.master)
    lm, detect = landmarker(a.model)
    if a.at is not None:
        _, f = next(frames_between(a.master, v, a.at, a.at + 0.1, 30))
        pic = cv2.cvtColor(f, cv2.COLOR_RGB2BGR)
        for x, y, h in all_faces(detect, f):
            print(f"eyes at {x:.0f} {y:.0f}   face height {h:.0f}   close-up zoom {max(1, TIGHT * v['height'] / h):.1f}")
            cv2.circle(pic, (int(x), int(y)), int(h * 0.8), (0, 255, 255), 3)
            cv2.putText(pic, f"{x:.0f} {y:.0f}", (int(x - h), int(y - h)), 0, 1, (0, 255, 255), 2)
        if a.picture:
            cv2.imwrite(a.picture, pic)
    elif a.track:
        name, s, e, x, y = a.track[0], *map(float, a.track[1:])
        pos, size, got = np.array([x, y]), None, []
        for t, f in frames_between(a.master, v, s, e, 15):
            side = int(size * 4) if size else int(v["height"] * 0.4)
            near = in_tile(detect, f, int(pos[0] - side / 2), int(pos[1] - side / 2), side)
            near = [q for q in near if np.hypot(q[0] - pos[0], q[1] - pos[1]) < (size or 150)]
            if near:
                q = min(near, key=lambda q: np.hypot(q[0] - pos[0], q[1] - pos[1]))
                pos, size = np.array(q[:2]), q[2]
                got.append((t, *q))
        want = int((e - s) * 15)
        if len(got) < 4:
            die(f"lost the face: found in {len(got)} of {want} frames. Check X Y with --at, or frame it by hand")
        g = np.array(got)
        gap = max(np.diff(g[:, 0]).max(), g[0, 0] - s, e - g[-1, 0])
        t = np.arange(s, e + 1 / 30, 1 / 15)
        xy = [gaussian_filter1d(np.interp(t, g[:, 0], median_filter(g[:, k], 3, mode="nearest")), 2, mode="nearest")
              for k in (1, 2)]
        data = json.load(open(a.out)) if os.path.exists(a.out) else {}
        data[name] = [[round(float(q), 3) for q in r] for r in zip(t, *xy)]
        json.dump(data, open(a.out, "w"))
        z = TIGHT * v["height"] / np.median(g[:, 3])
        print(f"{name}: {len(got)} of {want} frames, longest gap {gap:.2f} s, close-up zoom {max(1, z):.1f}, from {clock(s)}")
        if gap > 0.4:
            print("WARNING: the face was lost for a while (turned away or covered). Check the shot by eye.")
    else:
        die("pass --at or --track")
    lm.close()


if __name__ == "__main__":
    main()
