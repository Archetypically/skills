#!/usr/bin/env python3
"""Render the picture of an edit list: hard cuts, reframing, face zooms, color, one text gag.

  render.py EDIT.json WORK_DIR [--draft] [--only id,id] [--jobs N]

Writes WORK_DIR/picture.mp4 (no sound). Finished clips are cached in WORK_DIR/clips, so changing one
clip renders one clip. --draft renders at half size for checking the cut.
"""
import argparse
import hashlib
import json
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

from common import clock, die, frames, load_edit, probe, run, timeline


def grade_table(look):
    x = np.linspace(0, 1, 256)
    y = x ** look.get("gamma", 1.0)
    y = y - look.get("contrast", 0.0) * np.sin(2 * np.pi * y)
    t = [np.clip(y * look.get(k, 1.0) * 255, 0, 255) for k in ("blue", "green", "red")]
    return np.dstack(t).round().astype("u1").reshape(1, 256, 3)


def framing(shots, k, t, end, faces, H, W):
    """Center and zoom of shot k at source time t."""
    s = shots[k]
    u = min(1.0, max(0.0, (t - s["at"]) / (end - s["at"])))
    z = s.get("zoom", 1.0)
    z = z * (s.get("zoom_end", z) / z) ** u
    if s.get("face"):
        q = np.array(faces[s["face"]])
        cx, cy = np.interp(t, q[:, 0], q[:, 1]), np.interp(t, q[:, 0], q[:, 2]) + 0.1 * H / z  # eyes 40% down
    else:
        cx, cy = s.get("x", W / 2), s.get("y", H / 2)
    push = s.get("push", 0)
    if push and k:
        v = min(1.0, (t - s["at"] + 1 / 30) / push)
        if v < 1:
            v = 1 - (1 - v) ** 3
            px, py, pz = framing(shots, k - 1, s["at"] - 1e-3, s["at"], faces, H, W)
            cx, cy, z = px + (cx - px) * v, py + (cy - py) * v, pz * (z / pz) ** v
    return cx, cy, z


def render_clip(job):
    c, edit, v, out_dir, draft = job
    cv2.setNumThreads(1)
    W, H, fps = v["width"], v["height"], edit["fps"]
    OW, OH = ((W // 4) * 2, (H // 4) * 2) if draft else (W, H)
    look, n = edit.get("look", {}), frames(c, fps)
    used = {s["face"]: edit["face_tracks"][s["face"]] for s in c["shots"] if s.get("face")}
    keep = {k: x for k, x in c.items() if k not in ("fx", "voice_gain_db", "note")}
    ov = c.get("overlay")
    key = json.dumps([keep, used, look, fps, OW, OH, edit["source"], os.path.getmtime(edit["source"]),
                      os.path.getmtime(ov["png"]) if ov else 0, open(__file__).read()], sort_keys=True)
    out = os.path.join(out_dir, f"{c['id']}_{hashlib.md5(key.encode()).hexdigest()[:10]}.mp4")
    if os.path.exists(out):
        return out
    slow = c.get("slow", 1)
    rate = min(v["fps"], fps * 2) if slow > 1 else fps
    src = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{c['in']:.4f}", "-t", f"{c['out'] - c['in'] + 0.3:.3f}",
                            "-i", edit["source"], "-an", "-sn", "-dn", "-vf", f"fps={rate}", "-f", "rawvideo",
                            "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OW}x{OH}",
                            "-r", str(fps), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                            "-c:v", "libx264", "-preset", "veryfast" if draft else "medium", "-crf", "24" if draft else "17",
                            "-g", str(int(fps * 2)), "-bf", "2", "-threads", "1", "-colorspace", "bt709",
                            "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", "30000",
                            out + ".part.mp4"], stdin=subprocess.PIPE)
    layer = None
    if ov:
        layer = cv2.imread(ov["png"], cv2.IMREAD_UNCHANGED)
        if layer is None or layer.shape[2] != 4:
            die(f"{ov['png']} is not a PNG with transparency")
        layer = cv2.resize(layer, (OW, OH), interpolation=cv2.INTER_AREA).astype("f4")
    table, sat = grade_table(look), look.get("saturation", 1.0)

    def read():
        b = src.stdout.read(W * H * 3)
        return np.frombuffer(b, "u1").reshape(H, W, 3) if len(b) == W * H * 3 else None

    frame, i = read(), 0
    if frame is None:
        die(f"{c['id']}: no picture at {c['in']} s")
    for k in range(n):
        t = k / fps
        st = t / slow
        while i < int(round(st * rate)):
            q = read()
            i += 1
            if q is not None:
                frame = q
        T, shots = c["in"] + st, c["shots"]
        j = max(a for a, s in enumerate(shots) if s["at"] <= T + 1e-3 or a == 0)
        end = shots[j + 1]["at"] if j + 1 < len(shots) else c["out"]
        cx, cy, z = framing(shots, j, T, end, used, H, W)
        w, h = W / z, H / z
        x0, y0 = min(max(cx - w / 2, 0), W - w), min(max(cy - h / 2, 0), H - h)
        r = OW / W
        if z == 1 and not draft:
            f = frame.copy()
        else:
            s = 1 / (z * r)
            M = np.array([[s, 0, x0 + s / 2 - 0.5], [0, s, y0 + s / 2 - 0.5]])
            f = cv2.warpAffine(frame, M, (OW, OH), borderMode=cv2.BORDER_REPLICATE,
                               flags=(cv2.INTER_LANCZOS4 if z > 2.4 else cv2.INTER_CUBIC) | cv2.WARP_INVERSE_MAP)
        if z > 1.05:  # enlarging softens, so sharpen a little, more for tighter shots
            amount = min(0.75, 0.25 + 0.44 * max(0, z - 1.2))
            f = cv2.addWeighted(f, 1 + amount, cv2.GaussianBlur(f, (0, 0), max(0.5, 0.9 * z * r)), -amount, 0)
        f = cv2.LUT(f, table)
        if sat != 1:
            f = cv2.addWeighted(f, sat, cv2.cvtColor(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR), 1 - sat, 0)
        if c.get("gray"):
            u = min(1.0, t / 0.35)
            f = cv2.addWeighted(f, 1 - u, cv2.cvtColor(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR), 0.88 * u, 0)
        if layer is not None:
            fade = max(ov.get("fade", 0.15), 1e-3)
            o = min(1, max(0, t - ov.get("from", 0)) / fade) * (min(1, max(0, ov["to"] - t) / fade) if "to" in ov else 1)
            a = layer[..., 3:] / 255 * o
            f = (f * (1 - a) + layer[..., :3] * a).round().astype("u1")
        enc.stdin.write(f.tobytes())
    enc.stdin.close()
    if enc.wait():
        die(f"{c['id']}: encoding failed")
    src.kill()
    os.rename(out + ".part.mp4", out)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("edit"), p.add_argument("work")
    p.add_argument("--draft", action="store_true")
    p.add_argument("--only", help="render just these clip ids and stop, for a look at a few shots")
    p.add_argument("--jobs", type=int, default=os.cpu_count())
    a = p.parse_args()
    edit = load_edit(a.edit)
    v = probe(edit["source"])
    if v["transfer"] in ("arib-std-b67", "smpte2084"):
        die("this footage is HDR. Convert it to SDR first, as the reference on picture shows")
    clips = [c for c in edit["clips"] if not a.only or c["id"] in a.only.split(",")]
    over = [c["id"] for c in edit["clips"] if c["out"] > v["duration"]]
    if over or not clips:
        die(f"clips past the end of the source: {over}" if over else "no such clip")
    where = os.path.join(a.work, "clips")
    os.makedirs(where, exist_ok=True)
    with ProcessPoolExecutor(a.jobs) as ex:
        files = list(ex.map(render_clip, [(c, edit, v, where, a.draft) for c in clips]))
    if a.only:
        print("\n".join(files))
        return
    lst = os.path.join(a.work, "clips.txt")
    open(lst, "w").writelines(f"file '{os.path.abspath(f)}'\n" for f in files)
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
         os.path.join(a.work, "picture.mp4")])
    for c, t, d in timeline(edit):
        print(f"{clock(t)}  {d:5.2f} s  {c['id']}")
        for s, nx in zip(c["shots"], c["shots"][1:] + [{"at": c["out"]}]):
            if s.get("face"):
                hold = (nx["at"] - s["at"]) * c.get("slow", 1)
                print(f"          reaction on {s['face']} held {hold:.1f} s" + ("   SHORT, let it play out" if hold < 2.5 else ""))
    print(f"total {clock(t + d)}")


if __name__ == "__main__":
    main()
