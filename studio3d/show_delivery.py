"""How each line of the live show is delivered (media/ROADMAP.md item 19, Dec 21: "more lively voices").

Three touches, planned here in pure Python (no audio), performed by media/voices.perform():
  mood   a big verified move (30 percent or more, show_script.BIG) is read with more life: a little quicker, brighter and
         louder on a rise, a little slower and lower on a fall. Pitch and loudness change without changing timing;
         the speed change only changes the line's own length, which the planner measures from the real audio.
  pause  a short beat before the story's figure ("Truesilver Transformer is up ... 99 percent"), on the hook and the
         first story of each desk.
  sound  a small goblin sound from the speaker before one line ("Heh heh." from Grix before his call, "Ooh!" from Zip),
         at most one in a short show and two in a long one.

Lip sync stays exact because nothing is timed by guesswork: Rhubarb reads the real audio (sound and pause included),
and media/voices.perform() reports where the words, the pause and the sound sit in each clip, so word times (captions,
chart lights, gestures) are measured around them (word_times below). No numbers are added: the sound is not a word of
the script and the pause is silence.
"""
from __future__ import annotations
import hashlib, re

import show_script as S

BIG = S.BIG
PAUSES = {"short": 2, "long": 4}
SOUNDS = {"short": 1, "long": 2}
# Small sounds per goblin and mood of the line they open. No words, no figures.
SOUND = {"grix": {"up": ["Heh heh.", "Heh."], "down": ["Hmm.", "Heh."], "gold": ["Heh.", "Hmm."]},
         "zip": {"up": ["Ooh!", "Whoa!"], "down": ["Whoa!", "Ooh."], "gold": ["Ooh!", "Hah!"]},
         "mags": {"up": ["Hrm.", "Hah."], "down": ["Hah.", "Hrm."], "gold": ["Hrm."]},
         "fenwick": {"up": ["Ahem.", "Hmm."], "down": ["Hmm.", "Ahem."], "gold": ["Ahem."]}}
# Lines that already open with a sound get no second one.
OPENS_WITH_SOUND = re.compile(r"^(heh|hah|oof|ouch|whoa|ooh|hmm|hrm|ahem|ah)\b", re.I)
# Roles a sound may open, best first: Grix's call, then a reaction, then a desk's reply to Grix.
SOUND_ROLES = ("verdict", "react", "reply")
def mood(beat):
    """'up' or 'down' for a story or hook about a move (up or down tone) of BIG percent or more, else None."""
    if beat.get("role") not in ("hook", "story"): return None
    scene = beat.get("scene") or {}; p = S.pct(scene.get("metric"))
    if p is None or abs(p) < BIG: return None
    # Only a move has a mood: a card in gold tone (a price gap between rulesets or factions) is a comparison, not a move.
    tone = scene.get("tone", beat.get("tone"))
    return tone if tone in ("up", "down") else None


def figure_at(text):
    """Index of the word that starts the line's figure: the first number read before "percent", else before "gold".
    None when the figure is the first word (there is nothing to pause after)."""
    w = str(text).split()
    # "pour" (pour cent) and "pièces" (pièces d'or): the French weekly's figures (studio3d/show_fr.py)
    for units in (("percent", "pour"), ("gold", "pièces", "pièce")):
        for i in range(1, len(w)):
            if re.fullmatch(r"[\d][\d.,]*", w[i]) and i + 1 < len(w) and w[i + 1].strip(".,;:!?") in units:
                return i
    return None


def _tone(beat):
    t = (beat.get("scene") or {}).get("tone", beat.get("tone", "gold"))
    return t if t in ("up", "down") else "gold"


def assign(beats, key, mode="short"):
    """Sets beat["delivery"] = {"mood", "pause_at", "sound"} on the beats that get one (and removes old ones). Deterministic
    per show key, so a re-render sounds the same; different shows pick different sounds."""
    mode = mode if mode in PAUSES else "short"
    for b in beats: b.pop("delivery", None)
    pauses, firsts = 0, set()
    for b in beats:
        d = {}
        m = mood(b)
        if m: d["mood"] = m
        first = b.get("role") == "hook" or (b.get("role") == "story" and (b.get("kind"), b.get("speaker")) not in firsts)
        if b.get("role") == "story": firsts.add((b.get("kind"), b.get("speaker")))
        if first and pauses < PAUSES[mode]:
            i = figure_at(b.get("voice", ""))
            if i is not None: d["pause_at"] = i; pauses += 1
        if d: b["delivery"] = d
    h = int(hashlib.sha256(f"{key}/sound".encode()).hexdigest()[:8], 16)
    cands = [b for role in SOUND_ROLES for b in beats
             if b.get("role") == role and b.get("speaker") in SOUND and not OPENS_WITH_SOUND.match(b.get("voice", "").strip())]
    for k, b in enumerate(cands[:SOUNDS[mode]]):
        options = SOUND[b["speaker"]][_tone(b)]
        b.setdefault("delivery", {})["sound"] = options[(h + k) % len(options)]
    return beats


def split_words(text, at):
    """(words before the pause, words from the figure on) as two strings."""
    w = str(text).split()
    return " ".join(w[:at]), " ".join(w[at:])


def word_times(text, info, vin, base):
    """Word times relative to the clip's start of speech `vin`, around the sound and the pause that voices.perform()
    measured (info: "words" = (start, end) of the words, "pause" = (start, end) of the pause or None, seconds in the clip).
    base(text, start, end) is broadcast_v2.word_times (time spread by word length and punctuation)."""
    w0, w1 = info["words"]; pause = info.get("pause"); at = info.get("pause_at")
    if pause and at:
        before, after = split_words(text, at)
        return base(before, w0 - vin, pause[0] - vin) + base(after, pause[1] - vin, w1 - vin)
    return base(text, w0 - vin, w1 - vin)
