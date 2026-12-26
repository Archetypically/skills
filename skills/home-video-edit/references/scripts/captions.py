#!/usr/bin/env python3
"""Turn one cue file into subtitle files that match an edit list.

  captions.py EDIT.json CUES.txt OUT_PREFIX [--full]

CUES.txt holds every line once, with times in the master, so a new cut needs no new captions:

  start|end|speaker|en|es
  @name|es|Dad|Papá
  12.40|14.10|Ana|Is it supposed to smell like that?|¿Se supone que huela así?
  14.60|15.90|-|I'm sure//it's fine.|Seguro que//está bien.
  16.20|17.00|Dad?|It is not fine.|No está bien.

The first row names the languages. Speaker "-" shows no name, and "?" marks a guess, which is listed
at the end. "//" is a line break. @name rows translate a name for one language.
Writes OUT_PREFIX.<language>.srt. --full writes captions for the whole master instead of the edit.
"""
import argparse

from common import clock, die, load_edit, timeline

WIDE = ("zh", "ja", "ko")


def width(line, lang):
    return sum(1 if ord(ch) > 0x2E7F else 0.5 for ch in line) if lang.split("-")[0] in WIDE else len(line)


def wrap(text, label, lang):
    """Put the name in front, and re-break into two even lines when it no longer fits."""
    limit = 20 if lang.split("-")[0] in WIDE else 42
    head = f"[{label}] " if label else ""
    lines = (head + text.replace("//", "\n")).split("\n")
    if len(lines) <= 2 and max(width(l, lang) for l in lines) <= limit:
        return "\n".join(lines)
    if lang.split("-")[0] in WIDE:
        body = text.replace("//", "")
        stops = [i for i in range(3, len(body) - 2) if body[i - 1] in "，。？！：；、"] or range(3, max(4, len(body) - 2))
        k = min(stops, key=lambda i: abs(width(head + body[:i], lang) - width(body[i:], lang)))
        return head + body[:k] + "\n" + body[k:]
    w = (head + text.replace("//", " ")).split(" ")
    if len(w) < 3:
        return " ".join(w)
    k = min(range(2 if label else 1, len(w)), key=lambda i: max(len(" ".join(w[:i])), len(" ".join(w[i:]))))
    return " ".join(w[:k]) + "\n" + " ".join(w[k:])


def read_cues(path):
    rows = [l.rstrip("\n") for l in open(path, encoding="utf-8") if l.strip() and l[0] != "#"]
    head = rows[0].split("|")
    if head[:3] != ["start", "end", "speaker"] or len(head) < 4:
        die("the first row must be start|end|speaker|<language>...")
    langs, names, cues = head[3:], {}, []
    for r in rows[1:]:
        q = r.split("|")
        if q[0] == "@name":
            names[(q[1], q[2])] = q[3]
            continue
        if len(q) != len(head):
            die(f"wrong number of columns: {r}")
        cues.append((float(q[0]), float(q[1]), q[2].strip(), dict(zip(langs, q[3:]))))
    cues.sort(key=lambda c: c[0])
    return langs, names, cues


def stamp(t):
    ms = int(round(t * 1000))
    return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("edit"), p.add_argument("cues"), p.add_argument("prefix")
    p.add_argument("--full", action="store_true")
    a = p.parse_args()
    edit = load_edit(a.edit)
    langs, names, cues = read_cues(a.cues)
    clips = timeline(edit)
    if a.full:
        last = cues[-1][1] + 5
        clips = [(dict(id="master", **{"in": 0.0, "out": last}), 0.0, last)]
    out, said, guesses, tight = {l: [] for l in langs}, "", [], []
    for c, t0, d in clips:
        if c.get("captions") is False:
            said = ""
            continue
        # a line belongs to a clip when most of it is heard there
        mine = [q for q in cues if min(q[1], c["out"]) - max(q[0], c["in"]) > 0.5 * (q[1] - q[0])]
        slow = c.get("slow", 1)
        for i, (s, e, who, text) in enumerate(mine):
            a0 = max(s - 0.06, c["in"])
            limit = min(mine[i + 1][0] - 0.1, c["out"]) if i + 1 < len(mine) else c["out"] - 0.04
            longest = max((len(x) if l.split("-")[0] not in WIDE else 2.2 * len(x)) for l, x in text.items())
            a1 = min(max(e + 0.25, a0 + 1.0, a0 + longest / 17), max(limit, a0 + 0.2))
            guess, who = who.endswith("?"), who.rstrip("?")
            label = "" if who in ("-", said) else who
            said = "" if who == "-" else who  # after an unnamed line, the next known voice gets its name again
            b0, b1 = t0 + (a0 - c["in"]) * slow, t0 + (a1 - c["in"]) * slow
            for l in langs:
                if text[l]:
                    out[l].append((b0, b1, wrap(text[l], names.get((l, label), label), l)))
            if guess:
                guesses.append(f"{clock(b0)}  {who}: {text[langs[0]].replace('//', ' ')}")
            if longest / (b1 - b0) > 24 or b1 - b0 < 0.5:
                tight.append(f"{clock(b0)}  {b1 - b0:.2f} s: {text[langs[0]].replace('//', ' ')}")
    for l in langs:
        with open(f"{a.prefix}.{l}.srt", "w", encoding="utf-8") as f:
            f.write("\n".join(f"{i}\n{stamp(x)} --> {stamp(y)}\n{z}\n" for i, (x, y, z) in enumerate(out[l], 1)))
        print(f"{a.prefix}.{l}.srt: {len(out[l])} cues")
        for x, y in zip(out[l], out[l][1:]):
            if x[1] > y[0] + 1e-3:
                print(f"  overlap at {clock(y[0])}")
    for title, rows in (("names that are guesses", guesses), ("too fast to read, shorten or merge", tight)):
        if rows:
            print(title + ":\n  " + "\n  ".join(rows))


if __name__ == "__main__":
    main()
