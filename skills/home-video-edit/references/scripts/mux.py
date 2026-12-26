#!/usr/bin/env python3
"""Put picture, sound and optional subtitles into one MP4 that Apple players understand.

  mux.py PICTURE.mp4 MIX.wav OUT.mp4 [--sub LANG[:NAME]=FILE.srt]... [--max-mb 100] [--comment TEXT]

  --sub en=cut.en.srt --sub "zh-Hant:繁體中文=cut.zh-Hant.srt"

Subtitles are soft tracks, all switched off until the viewer picks one. --max-mb makes a smaller
copy for sending instead of keeping the picture as rendered. --comment keeps music credits inside
the file. Reads the finished file back and prints what is really in it.
"""
import argparse
import os
import shutil
import struct
import tempfile

from common import die, probe, run

NAMES = {"en": "English", "es": "Español", "fr": "Français", "de": "Deutsch", "it": "Italiano", "pt": "Português",
         "ja": "日本語", "ko": "한국어", "zh-Hans": "简体中文", "zh-Hant": "繁體中文", "vi": "Tiếng Việt", "hi": "हिन्दी"}
ISO3 = {"en": "eng", "es": "spa", "fr": "fra", "de": "deu", "it": "ita", "pt": "por", "ja": "jpn", "ko": "kor",
        "zh": "zho", "vi": "vie", "hi": "hin"}
NEST = {b"moov", b"trak", b"mdia", b"minf", b"stbl"}


def parse(b, o, e):
    out = []
    while o < e:
        n, t = struct.unpack(">I4s", b[o:o + 8])
        out.append([t, parse(b, o + 8, o + n) if t in NEST else b[o + 8:o + n]])
        o += n
    return out


def dump(box):
    t, c = box
    c = b"".join(map(dump, c)) if isinstance(c, list) else c
    return struct.pack(">I4s", len(c) + 8, t) + c


def child(boxes, *path):
    for t in path:
        box = next((x for x in boxes if x[0] == t), None)
        if box is None:
            return None
        boxes = box[1]
    return box


def top_level(f):
    f.seek(0, 2)
    end, o, out = f.tell(), 0, []
    while o < end:
        f.seek(o)
        head = f.read(16)
        n, t = struct.unpack(">I4s", head[:8])
        if n == 1:
            n = struct.unpack(">Q", head[8:16])[0]
        n = n or end - o
        out.append((t, o, n))
        o += n
    return out


def is_subtitle(trak):
    return child(trak[1], b"mdia", b"hdlr")[1][8:12] in (b"sbtl", b"text", b"subt")


def tag_subtitles(src, dst, langs):
    """FFmpeg cannot write everything a phone's subtitle menu needs, so set it here: each track
    optional and off, all in one group, a full language tag (zh-Hans, zh-Hant), a caption area at
    the bottom of the picture. The index moves to the front so playback starts at once."""
    with open(src, "rb") as f:
        boxes = {t: (o, n) for t, o, n in top_level(f)}

        def read(t):
            f.seek(boxes[t][0])
            return f.read(boxes[t][1])
        ftyp, moov = read(b"ftyp"), parse(read(b"moov"), 0, boxes[b"moov"][1])[0]
        traks = [x for x in moov[1] if x[0] == b"trak"]
        video = next(x for x in traks if child(x[1], b"mdia", b"hdlr")[1][8:12] == b"vide")
        W, H = (x >> 16 for x in struct.unpack(">II", child(video[1], b"tkhd")[1][-8:]))
        area = int(H * 0.15)
        subs = [x for x in traks if is_subtitle(x)]
        if len(subs) != len(langs):
            die("subtitle tracks went missing while muxing")
        for tr, lang in zip(subs, langs):
            tk = child(tr[1], b"tkhd")
            v = bytearray(tk[1])
            v[3] = (v[3] & ~1) | 2  # present in the movie, not enabled
            g = (36 if v[0] else 24) + 10
            v[g:g + 2] = struct.pack(">H", 2)  # one alternate group for all subtitles
            v[-8:] = struct.pack(">II", W << 16, area << 16)
            v[-16:-12] = struct.pack(">I", (H - area) << 16)
            tk[1] = bytes(v)
            sd = child(tr[1], b"mdia", b"minf", b"stbl", b"stsd")
            q = bytearray(sd[1])
            if q[12:16] != b"tx3g":
                die("unexpected subtitle format")
            q[28], q[29] = 1, 255  # centered, at the bottom
            q[34:42] = struct.pack(">4H", 0, 0, area, W)
            q[49] = max(18, int(H * 0.05))
            sd[1] = bytes(q)
            md = child(tr[1], b"mdia")
            i = [t for t, _ in md[1]].index(b"mdhd")
            md[1].insert(i + 1, [b"elng", b"\0\0\0\0" + lang.encode() + b"\0"])
        mo, mn = boxes[b"mdat"]
        delta = len(ftyp) + len(dump(moov)) - mo

        def shift(items):
            for x in items:
                if x[0] in NEST:
                    shift(x[1])
                elif x[0] in (b"stco", b"co64"):
                    n = struct.unpack(">I", x[1][4:8])[0]
                    k = f">{n}{'I' if x[0] == b'stco' else 'Q'}"
                    x[1] = x[1][:8] + struct.pack(k, *(a + delta for a in struct.unpack(k, x[1][8:])))
        shift(moov[1])
        with open(dst, "wb") as g:
            g.write(ftyp + dump(moov))
            f.seek(mo)
            left = mn
            while left:
                b = f.read(min(left, 1 << 24))
                g.write(b)
                left -= len(b)


def read_back(path):
    """What the finished file says about its subtitle tracks."""
    out = []
    with open(path, "rb") as f:
        for t, o, n in top_level(f):
            if t == b"moov":
                f.seek(o)
                for tr in parse(f.read(n), 0, n)[0][1]:
                    if tr[0] == b"trak" and is_subtitle(tr):
                        v, h = child(tr[1], b"tkhd")[1], child(tr[1], b"mdia", b"hdlr")[1]
                        g = (36 if v[0] else 24) + 10
                        e = child(tr[1], b"mdia", b"elng")
                        out.append(dict(language=e[1][4:].rstrip(b"\0").decode() if e else None,
                                        name=h[24:].strip(b"\0").decode("utf-8", "replace"),
                                        off=not v[3] & 1, group=struct.unpack(">H", v[g:g + 2])[0]))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("picture"), p.add_argument("mix"), p.add_argument("out")
    p.add_argument("--sub", action="append", default=[])
    p.add_argument("--max-mb", type=float)
    p.add_argument("--comment")
    a = p.parse_args()
    subs = []
    for s in a.sub:
        head, _, path = s.partition("=")
        lang, _, name = head.partition(":")
        if not os.path.exists(path):
            die(f"no such subtitle file: {path}")
        subs.append((lang, name or NAMES.get(lang, lang), path))
    v = probe(a.picture)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(a.out))) as t:
        rate = ["-c:v", "copy"]
        audio = "256k"
        if a.max_mb:
            audio = "160k"
            kbit = int(a.max_mb * 0.97 * 8000 / v["duration"] - 165)
            if kbit < 600:
                die(f"{a.max_mb} MB leaves only {kbit} kbit/s for the picture. Allow more or shorten the edit")
            kbit = min(kbit, 8000)
            rate = ["-c:v", "libx264", "-preset", "medium", "-b:v", f"{kbit}k", "-maxrate", f"{2 * kbit}k",
                    "-bufsize", f"{3 * kbit}k", "-pix_fmt", "yuv420p", "-passlogfile", f"{t}/pass"]
            run(["ffmpeg", "-v", "error", "-y", "-i", a.picture, *rate, "-pass", "1", "-an", "-f", "null", "-"])
            rate += ["-pass", "2"]
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", a.picture, "-i", a.mix]
        for _, _, path in subs:
            cmd += ["-i", path]
        cmd += ["-map", "0:v", "-map", "1:a"]
        for i in range(len(subs)):
            cmd += ["-map", str(i + 2)]
        cmd += ["-map_metadata", "-1", *rate, "-c:a", "aac", "-b:a", audio, "-tag:v", "avc1"]
        if subs:
            cmd += ["-c:s", "mov_text", "-disposition:s", "0"]
        for i, (lang, name, _) in enumerate(subs):
            cmd += [f"-metadata:s:s:{i}", f"language={ISO3.get(lang.split('-')[0], 'und')}",
                    f"-metadata:s:s:{i}", f"handler_name={name}"]
        if a.comment:
            cmd += ["-metadata", f"comment={a.comment}"]
        run(cmd + ([] if subs else ["-movflags", "+faststart"]) + [f"{t}/m.mp4"])
        if subs:
            tag_subtitles(f"{t}/m.mp4", f"{t}/n.mp4", [s[0] for s in subs])
        shutil.move(f"{t}/{'n' if subs else 'm'}.mp4", a.out)
    print(f"{a.out}: {os.path.getsize(a.out) / 1e6:.1f} MB, {probe(a.out)['duration']:.2f} s")
    for i, r in enumerate(read_back(a.out)):
        got = run(["ffmpeg", "-v", "error", "-i", a.out, "-map", f"0:s:{i}", "-f", "srt", "-"]).stdout
        print(f"  subtitles {r['language']} ({r['name']}): {got.count(' --> ')} cues, "
              f"{'off' if r['off'] else 'ON'} by default, group {r['group']}")


if __name__ == "__main__":
    main()
