"""Shared helpers: media probing, the edit list, and loudness measurement."""
import json
import os
import subprocess
import sys

import numpy as np

RATE = 48000


def die(msg):
    sys.exit(f"error: {msg}")


def run(cmd):
    """Run a command given as a list. Stop with its own error text if it fails."""
    p = subprocess.run([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        die(f"{cmd[0]} failed: {p.stderr.strip()[-800:]}")
    return p


def probe(path):
    """Width and height as displayed (phone rotation applied), fps, duration, transfer curve."""
    if not os.path.exists(path):
        die(f"no such file: {path}")
    info = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]).stdout)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    out = dict(duration=float(info["format"]["duration"]),
               audio_tracks=sum(s["codec_type"] == "audio" for s in info["streams"]))
    if v:
        w, h = v["width"], v["height"]
        turn = next((d["rotation"] for d in v.get("side_data_list", []) if "rotation" in d), 0)
        if abs(int(turn)) % 180 == 90:
            w, h = h, w
        num, den = map(int, v["avg_frame_rate"].split("/"))
        out.update(width=w, height=h, fps=num / max(den, 1), transfer=v.get("color_transfer", "unknown"))
    return out


def read_audio(path, track=0, start=None, length=None, channels=1):
    """Decode one audio track to float32 at 48 kHz, padded so sample 0 is the file's time 0."""
    cmd = ["ffmpeg", "-v", "error"]
    if start is not None:
        cmd += ["-ss", f"{start:.6f}"]
    if length is not None:
        cmd += ["-t", f"{length:.6f}"]
    pad = [] if start else ["-af", "aresample=async=1:first_pts=0"]
    cmd += ["-i", path, "-map", f"0:a:{track}", *pad, "-ac", str(channels), "-ar", str(RATE), "-f", "f32le", "-"]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode or not p.stdout:
        die(f"could not read audio track {track} of {path}: {p.stderr.decode()[-400:]}")
    x = np.frombuffer(p.stdout, "f4")
    return x.reshape(-1, channels) if channels > 1 else x


# --- edit list -------------------------------------------------------------

def load_edit(path):
    """Read and check an edit list. Paths inside it are relative to the edit file."""
    try:
        e = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as x:
        die(f"cannot read edit list {path}: {x}")
    base = os.path.dirname(os.path.abspath(path))
    full = lambda p: p if os.path.isabs(p) else os.path.join(base, p)
    e["source"] = full(e["source"])
    e.setdefault("fps", 30)
    if e["fps"] != int(e["fps"]):
        die("fps must be a whole number. Footage at 29.97 or 59.94 can still go into an edit at 30")
    faces = {}
    if e.get("faces"):
        faces = json.load(open(full(e["faces"]), encoding="utf-8"))
    e["face_tracks"] = faces
    problems, seen = [], set()
    for c in e["clips"]:
        name = c.get("id", "?")
        if name in seen:
            problems.append(f"{name}: id used twice")
        seen.add(name)
        if c["out"] <= c["in"]:
            problems.append(f"{name}: out is not after in")
        shots = c.setdefault("shots", [{"at": c["in"]}])
        if abs(shots[0]["at"] - c["in"]) > 0.02:
            problems.append(f"{name}: first shot must start at the clip's in point")
        for a, b in zip(shots, shots[1:]):
            if b["at"] <= a["at"]:
                problems.append(f"{name}: shots out of order at {b['at']}")
        for s in shots:
            if s["at"] >= c["out"]:
                problems.append(f"{name}: shot at {s['at']} is past the clip's end")
            if s.get("zoom", 1) < 1:
                problems.append(f"{name}: zoom below 1")
            f = s.get("face")
            if f and f not in faces:
                problems.append(f"{name}: no face track called {f}")
        for x in c.get("fx", []):
            x["file"] = full(x["file"])
            if not c["in"] <= x["at"] < c["out"]:
                problems.append(f"{name}: effect at {x['at']} is outside the clip")
            if not os.path.exists(x["file"]):
                problems.append(f"{name}: missing sound {x['file']}")
        if c.get("overlay"):
            c["overlay"]["png"] = full(c["overlay"]["png"])
    for m in e.get("music", []):
        m["file"] = full(m["file"])
        for k in ("start", "end"):
            if m.get(k) and m[k].split("@")[0] not in seen:
                problems.append(f"music: no clip called {m[k].split('@')[0]}")
    if problems:
        die("edit list problems:\n  " + "\n  ".join(problems))
    return e


def frames(clip, fps):
    """Clip length in output frames. Every script uses this, so picture, sound and captions agree."""
    return int(round((clip["out"] - clip["in"]) * clip.get("slow", 1) * fps))


def timeline(edit):
    """[(clip, start seconds, length seconds)] in the finished edit."""
    out, f = [], 0
    for c in edit["clips"]:
        n = frames(c, edit["fps"])
        out.append((c, f / edit["fps"], n / edit["fps"]))
        f += n
    return out


def place(edit, clip_id, src=None):
    """Edit time of a source time inside a clip, or of the clip's start."""
    for c, t, _ in timeline(edit):
        if c["id"] == clip_id:
            return t if src is None else t + (src - c["in"]) * c.get("slow", 1)
    die(f"no clip called {clip_id}")


def clock(t):
    return f"{int(t // 60)}:{t % 60:05.2f}"


# --- loudness --------------------------------------------------------------

def k_weight(x):
    """ITU-R BS.1770 weighting at 48 kHz."""
    from scipy.signal import lfilter
    x = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585], x)
    return lfilter([1, -2, 1], [1, -1.99004745483398, 0.99007225036621], x)


def momentary(x, window=0.4, step=0.05):
    """Loudness of a mono signal in dB, one value per step. Value i covers i*step to i*step+window."""
    n, h = int(window * RATE), int(step * RATE)
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    y = np.cumsum(np.r_[0.0, k_weight(x) ** 2])
    i = np.arange(0, len(x) - n + 1, h)
    return 10 * np.log10((y[i + n] - y[i]) / n + 1e-10)


def speech_level(loud):
    """Typical level of the talking in a loudness track: the median of its louder part."""
    q = loud[loud > -60]
    if len(q) < 4:
        return None
    return float(np.median(q[q >= np.percentile(q, 45)]))
