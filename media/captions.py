"""Captions file for a posted GoldCandle Short (media/ROADMAP.md item 24, Dec 21): the spoken words, timed to the video.

The live show's plan (studio3d/show3d.py, timeline.json in the posted episode folder) already holds every spoken line
with its word times on the show's clock. The posted video starts with the title frame (timeline["title"] seconds, no
voice), so every cue moves by that much. Captions say exactly what is spoken, with figures written the way the screen
shows them ("44 percent" -> "44%"), like the burned-in captions. Standard library only: the publish job installs nothing.

  python media/captions.py EPISODE_DIR      writes EPISODE_DIR/captions.srt and .vtt (for a look before posting)
"""
from __future__ import annotations
import json, pathlib, re, sys

MAX_CHARS = 42        # one line on a phone
MIN_SECONDS = 0.7     # a cue stays at least this long, unless the next one starts first


def _display(words):
    """(start, end, word) with figures as on screen: '44 percent' -> '44%', 'one hundred' -> '100', '44 pour cent' -> '44 %'."""
    out = []
    for a, b, w in words:
        bare = w.rstrip(".,;:!?"); tail = w[len(bare):]
        if bare == "percent" and out and re.match(r"^[+\-]?[\d.,]+$", out[-1][2]):
            out[-1] = (out[-1][0], b, out[-1][2] + "%" + tail); continue
        if bare == "cent" and len(out) > 1 and out[-1][2] == "pour" and re.match(r"^[+\-]?[\d.,]+$", out[-2][2]):
            out.pop(); out[-1] = (out[-1][0], b, out[-1][2] + "\u00a0%" + tail); continue   # French: '81 pour cent' -> '81 %'
        if not bare and w in (":", ";", "!", "?") and out:   # French spacing: the sign stays with the word before it
            out[-1] = (out[-1][0], b, out[-1][2] + "\u00a0" + w); continue
        if bare == "hundred" and out and out[-1][2] == "one":
            out[-1] = (out[-1][0], b, "100" + tail); continue
        if bare == "four" and out and out[-1][2] == "twenty":
            out[-1] = (out[-1][0], b, "24" + tail); continue
        out.append((a, b, w))
    return out


def _text(g): return " ".join(w for _, _, w in g)


def _balanced(sent):
    """A sentence too long for one cue, cut into the fewest pieces that fit, about equal in length (no one-word orphans)."""
    n = 2
    while True:
        goal, parts, cur = len(_text(sent)) / n, [], []
        for t in sent:
            if cur and (len(_text(cur + [t])) > MAX_CHARS or (len(parts) < n - 1 and len(_text(cur)) >= goal)):
                parts.append(cur); cur = []
            cur.append(t)
        parts.append(cur)
        if all(len(_text(x)) <= MAX_CHARS for x in parts) or n >= len(sent): return parts
        n += 1


def cues(timeline: dict) -> list[tuple[float, float, str]]:
    """(start, end, text) on the posted video's clock, from a show timeline.json. Empty when it has no word times.
    One cue per sentence where it fits on a line; short sentences of one line share a cue, long ones are cut evenly."""
    offset = float(timeline.get("title") or 0.0)
    out = []
    for beat in timeline.get("timeline") or []:
        words = [(float(a), float(b), str(w)) for a, b, w in beat.get("words") or [] if str(w).strip()]
        sents, cur = [], []
        for t in _display(words):
            cur.append(t)
            if t[2][-1] in ".!?": sents.append(cur); cur = []
        if cur: sents.append(cur)
        group: list = []
        for sent in sents:
            if group and len(_text(group + sent)) <= MAX_CHARS: group += sent; continue
            if group: out.append(group); group = []
            if len(_text(sent)) <= MAX_CHARS: group = list(sent)
            else: out += _balanced(sent)
        if group: out.append(group)
    res = [[g[0][0] + offset, g[-1][1] + offset, _text(g)] for g in out]
    for i, c in enumerate(res):          # long enough to read, never over the next cue
        nxt = res[i + 1][0] if i + 1 < len(res) else None
        c[1] = max(c[1], c[0] + MIN_SECONDS)
        if nxt is not None: c[1] = min(c[1], nxt)
    return [(round(a, 3), round(b, 3), t) for a, b, t in res if b > a]


def _stamp(s, sep):
    ms = int(round(s * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); sec, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{sec:02d}{sep}{ms:03d}"


def srt(cs) -> str:
    return "".join(f"{i}\n{_stamp(a, ',')} --> {_stamp(b, ',')}\n{t}\n\n" for i, (a, b, t) in enumerate(cs, 1))


def vtt(cs) -> str:
    return "WEBVTT\n\n" + "".join(f"{_stamp(a, '.')} --> {_stamp(b, '.')}\n{t}\n\n" for a, b, t in cs)


def for_episode(folder) -> str | None:
    """The SRT text for a posted episode folder, or None when it has no show timeline with word times (a 2D episode)."""
    p = pathlib.Path(folder) / "timeline.json"
    if not p.is_file(): return None
    try:
        cs = cues(json.loads(p.read_text(encoding="utf-8")))
    except Exception:  # a timeline of another shape (the solo 3D episode) or a broken file: post without captions
        return None
    return srt(cs) if cs else None


if __name__ == "__main__":
    d = pathlib.Path(sys.argv[1]); t = json.loads((d / "timeline.json").read_text(encoding="utf-8")); cs = cues(t)
    (d / "captions.srt").write_text(srt(cs), encoding="utf-8"); (d / "captions.vtt").write_text(vtt(cs), encoding="utf-8")
    print(f"{len(cs)} captions, last ends at {cs[-1][1] if cs else 0:.2f}s (video {t.get('video')}s)")
