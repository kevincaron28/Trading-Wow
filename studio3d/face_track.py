"""Grix's face performance as plain numbers: one value per 30 fps frame for every face channel.

No Blender here, so it is unit-tested on any machine (studio3d/test_face_track.py). grix_face.py
turns these curves into shape-key and bone keyframes.

Inputs: Rhubarb cues (A-H, X), the episode timeline (scenes, tone, word times), optional scene
metrics from episode.json ("+49%") and the voice track's loudness.

Channels:
* viseme_* (Meta 15) blended from Rhubarb shapes with co-articulation (coartic.py, roadmap A10: 40 ms zero-lag
  cross-fades, closures held for the whole M/B/P and F/V, summed opening capped, jaw follow-through), lips closing
  fully on every M/B/P and F/V even at the 15 fps anchor render rate. GOLDCANDLE_COARTIC=0: the Dec 22 mouth.
* jaw 0..1: how far the mouth opens, scaled by the voice's loudness so stressed syllables open wider.
  grix_face maps it to the jaw bone (teeth and tongue follow) plus the jawOpen key.
* blinks (seeded, natural rhythm, some double blinks, a blink as each story starts).
* brows: lift on numbers and key words, small movement with the voice, mood on top.
* mood per scene from the verified data: excited for big gains, pleased for gains, worried for big
  drops, concerned for drops, warm for the sign-off, neutral otherwise. Cross-faded between scenes.
* eye_yaw / eye_pitch in degrees: small saccades around the camera, a glance down as a story starts.
"""
import math, random, re

import coartic

FPS = 30

# Rhubarb mouth shapes -> Meta viseme weights and jaw opening (0..1).
# https://github.com/DanielSWolf/rhubarb-lip-sync#mouth-shapes
SHAPES = {
    'X': ({}, 0.0),                                  # idle / rest
    'A': ({'PP': 1.0}, 0.0),                         # M B P: lips pressed
    'B': ({'DD': 0.55, 'SS': 0.35, 'kk': 0.2}, 0.14),  # K S T EE: teeth nearly together
    'C': ({'E': 0.85, 'I': 0.2}, 0.45),              # EH AE: open
    'D': ({'aa': 1.0}, 0.9),                         # AA: wide open
    'E': ({'O': 0.9}, 0.5),                          # AO ER: rounded, half open
    'F': ({'U': 1.0}, 0.2),                          # UW OW W: puckered
    'G': ({'FF': 1.0}, 0.06),                        # F V: lower lip under the teeth
    'H': ({'nn': 0.45, 'TH': 0.45}, 0.34),           # L: tongue up, mouth open
}
VISEMES = sorted({v for w, _ in SHAPES.values() for v in w})
LEAD = 1.0 / FPS          # the mouth leads the sound by one frame, which reads as in sync
ATTACK, RELEASE = 0.030, 0.055   # seconds: lips move toward a shape fast and leave it a little slower

MOODS = {
    'excited':   {'mouthSmileLeft': .42, 'mouthSmileRight': .46, 'cheekSquintLeft': .3, 'cheekSquintRight': .32,
                  'browOuterUpLeft': .38, 'browOuterUpRight': .32, 'browInnerUp': .22, 'eyeWideLeft': .22, 'eyeWideRight': .22,
                  'Grix_Happy': .80, 'Grix_EarPerk': .75},
    'pleased':   {'mouthSmileLeft': .26, 'mouthSmileRight': .3, 'cheekSquintLeft': .16, 'cheekSquintRight': .18,
                  'browOuterUpLeft': .16, 'browOuterUpRight': .14, 'Grix_Happy': .62, 'Grix_Smug': .22, 'Grix_EarPerk': .35},
    'worried':   {'browInnerUp': .72, 'browDownLeft': .16, 'browDownRight': .16, 'mouthFrownLeft': .58, 'mouthFrownRight': .55,
                  'mouthStretchLeft': .22, 'mouthStretchRight': .22, 'eyeSquintLeft': .1, 'eyeSquintRight': .1,
                  'noseSneerLeft': .10, 'noseSneerRight': .18, 'Grix_Happy': .05, 'Grix_EarDroop': .85},
    'concerned': {'browInnerUp': .42, 'browDownLeft': .2, 'browDownRight': .2, 'mouthFrownLeft': .32, 'mouthFrownRight': .3,
                  'mouthPressLeft': .12, 'mouthPressRight': .12, 'Grix_Happy': .16, 'Grix_EarDroop': .45},
    'warm':      {'mouthSmileLeft': .5, 'mouthSmileRight': .54, 'cheekSquintLeft': .32, 'cheekSquintRight': .34,
                  'eyeSquintLeft': .16, 'eyeSquintRight': .16, 'browOuterUpLeft': .14, 'browOuterUpRight': .12,
                  'Grix_Happy': .72, 'Grix_EarPerk': .25},
    'neutral':   {'mouthSmileLeft': .1, 'mouthSmileRight': .12, 'Grix_Happy': .42, 'Grix_Smug': .28,
                  # Not a mood: listed at 0 so every grix_face.py (main's and studio3d-continue's) keys them (audit P3).
                  'mouthFunnel': 0.0, 'mouthPucker': 0.0},
}
# Dec 19: Grix_Happy used to rest at .85 for the whole show, so a 41% drop was read with a wide grin. His grin is now a
# mood like the rest. Grix_Ear* are made by grix_ears.py; a face without one of these keys simply skips it.
MOUTH_MOOD = ('mouthSmile', 'mouthFrown', 'mouthStretch', 'mouthPress', 'cheekSquint')
SPEAK_GRIN = 0.45   # share of the mood's grin kept while talking (audit P3)
ROUND_LET_GO = 0.8  # how much of the grin lets go on a rounded vowel (O, OO, W)
LIP_KEYS = ('mouthFunnel', 'mouthPucker')   # driven from the rounded visemes (keyed through MOODS['neutral'], below)
BIG_MOVE = 20.0   # percent: at or above this a move is "big" (excited / worried)
EMPHASIS = re.compile(r"\d|percent|gold|silver|record|doubled|tripled|biggest|alert", re.I)


def fr(t):
    return 1 + round(t * FPS)


def _pct(metric):
    m = re.search(r"([+-]?\d+(?:\.\d+)?)\s*%", str(metric or ""))
    return float(m.group(1)) if m else None


def scene_mood(scene, metric=None):
    """Mood for one timeline scene, only from verified data (tone and the on-screen metric)."""
    if scene.get('shot') == 'cta':
        return 'warm'
    tone, p = scene.get('tone', 'gold'), _pct(metric)
    big = p is not None and abs(p) >= BIG_MOVE
    if tone == 'up':
        return 'excited' if big else 'pleased'
    if tone == 'down':
        return 'worried' if big else 'concerned'
    return 'neutral'


def _smooth(target, dt, attack=ATTACK, release=RELEASE):
    out, y = [], target[0]
    a_up, a_dn = 1 - math.exp(-dt / attack), 1 - math.exp(-dt / release)
    for x in target:
        y += (x - y) * (a_up if x > y else a_dn)
        out.append(y)
    return out


def _env_at(env, t):
    if not env:
        return 1.0
    i = min(len(env) - 1, max(0, int(t * FPS)))
    return env[i]


def loudness(samples, rate, fps=FPS):
    """Per-frame loudness 0..1 (RMS over 50 ms, normalised to the 95th percentile of voiced frames)."""
    hop, win = rate / fps, int(rate * 0.05)
    n = int(len(samples) / hop) + 1
    out = []
    for i in range(n):
        c = int(i * hop); seg = samples[max(0, c - win // 2): c + win // 2]
        out.append(math.sqrt(sum(float(x) * x for x in seg) / len(seg)) if len(seg) else 0.0)
    voiced = sorted(v for v in out if v > 1e-4)
    ref = voiced[int(0.95 * (len(voiced) - 1))] if voiced else 1.0
    return [min(1.0, v / ref) if ref > 0 else 0.0 for v in out]


def build(cues, timeline, total, metrics=None, env=None, seed=7, render_step=2):
    """Return {channel: [value per frame 1..N]} for the whole episode.

    cues: Rhubarb mouthCues; timeline: timeline.json scenes; metrics: on-screen metric per scene index;
    env: per-frame loudness 0..1 (or None); render_step: 2 when Grix renders at 15 fps.
    """
    n = fr(total)
    times = [(f - 1) / FPS for f in range(1, n + 1)]
    dt = 1.0 / FPS
    rnd = random.Random(seed)
    metrics = metrics or {}
    ch = {}

    # ---- mouth: step targets sampled 4x per frame, smoothed, then read back per frame
    sub = 4; sdt = dt / sub; m = n * sub
    shape_at = ['X'] * m
    for c in cues:
        s, e, lab = float(c['start']) - LEAD, float(c['end']) - LEAD, c['value']
        if lab not in SHAPES:
            raise ValueError('unknown Rhubarb shape %r' % lab)
        for i in range(max(0, int(s / sdt)), min(m, int(math.ceil(e / sdt)))):
            shape_at[i] = lab
    if coartic.enabled():
        _coartic_mouth(ch, shape_at, cues, sdt, sub, n, env, render_step)
    else:
        _legacy_mouth(ch, shape_at, cues, sdt, sub, n, env, render_step, times)
    _rest_of_face(ch, cues, timeline, total, metrics, env, rnd, n, times, dt)
    return ch


def _coartic_mouth(ch, shape_at, cues, sdt, sub, n, env, render_step):
    """Roadmap A10 (Dec 22): co-articulated mouth, see coartic.py. Read back on each frame's own time."""
    coartic.pin_closures(shape_at, cues, sdt, FPS, render_step, LEAD)
    env_at = (lambda i: _env_at(env, i * sdt)) if env else None
    vis, jaw = coartic.mouth(shape_at, SHAPES, VISEMES, sdt, env_at)
    for v in VISEMES:
        ch['viseme_' + v] = vis[v][::sub][:n]
    ch['jaw'] = [min(1.0, j) for j in jaw[::sub][:n]]


def _legacy_mouth(ch, shape_at, cues, sdt, sub, n, env, render_step, times):
    """The Dec 17-22 mouth (GOLDCANDLE_COARTIC=0): causal attack/release and a one-frame closure snap."""
    for v in VISEMES:
        tgt = [SHAPES[lab][0].get(v, 0.0) for lab in shape_at]
        ch['viseme_' + v] = _smooth(tgt, sdt)[sub - 1::sub][:n]
    jaw_t = [SHAPES[lab][1] for lab in shape_at]
    jaw = _smooth(jaw_t, sdt, 0.035, 0.05)[sub - 1::sub][:n]
    jaw = [j * (0.72 + 0.42 * _env_at(env, t)) if env else j for j, t in zip(jaw, times)]
    ch['jaw'] = [min(1.0, j) for j in jaw]

    # Closures (M B P, F V) must be seen: snap the rendered frame nearest each cue's middle.
    for c in cues:
        lab = c['value']
        if lab not in ('A', 'G'):
            continue
        mid = (float(c['start']) + float(c['end'])) / 2 - LEAD
        f = fr(mid)
        f = 1 + round((f - 1) / render_step) * render_step   # a frame that is actually rendered
        if not 1 <= f <= n:
            continue
        key = 'viseme_PP' if lab == 'A' else 'viseme_FF'
        i = f - 1
        for v in VISEMES:
            ch['viseme_' + v][i] *= 0.3
        ch[key][i] = max(ch[key][i], 0.95)
        ch['jaw'][i] = min(ch['jaw'][i], 0.04)


def _rest_of_face(ch, cues, timeline, total, metrics, env, rnd, n, times, dt):
    speaking = [0.0] * n
    for c in cues:
        if c['value'] != 'X':
            for f in range(fr(float(c['start'])), min(n, fr(float(c['end']))) + 1):
                speaking[f - 1] = 1.0
    speaking = _smooth(speaking, dt, 0.08, 0.25)

    # ---- mood, cross-faded across scene changes
    keys = sorted({k for mo in MOODS.values() for k in mo})
    for k in keys:
        ch[k] = [0.0] * n
    fade = 0.4
    for idx, sc in enumerate(timeline):
        mood = MOODS[scene_mood(sc, metrics.get(idx, metrics.get(str(idx))))]
        t0, t1 = sc['start'], sc['start'] + sc['length']
        for f in range(1, n + 1):
            t = times[f - 1]
            left = 1.0 if idx == 0 else (t - (t0 - fade / 2)) / fade
            right = 1.0 if idx == len(timeline) - 1 else ((t1 + fade / 2) - t) / fade
            w = min(1.0, left, right)
            if w <= 0:
                continue
            for k, v in mood.items():
                ch[k][f - 1] += w * v
    # The mouth can't smile wide and say "aa" at once: ease mouth-mood keys while the jaw is open.
    for k in keys:
        if k.startswith(MOUTH_MOOD):
            ch[k] = [v * (1 - 0.45 * min(1.0, ch['jaw'][i] / 0.6)) for i, v in enumerate(ch[k])]

    # Bared teeth can't say M, B, P, F or V: the grin lets go for the lips to meet, then comes back.
    shut = [max(a, b) for a, b in zip(ch['viseme_PP'], ch['viseme_FF'])]
    for k in ('Grix_Happy', 'Grix_Smug'):
        ch[k] = [v * (1 - .75 * s) * (1 - .30 * min(1.0, j / .6)) for v, s, j in zip(ch[k], shut, ch['jaw'])]

    # Talking through a grin (audit P3, Kevin Dec 22): a held grin pulls the corners wide, so O, OO and W never read and
    # every word looks like the same smile opening and shutting. While he speaks the grin eases to SPEAK_GRIN of the
    # mood's (it comes back in the pauses, and eyes, brows and ears keep the mood), and it lets go for rounded vowels,
    # where the lips push forward (mouthFunnel, mouthPucker: ARKit keys a face without them skips).
    rounded = [max(o, u) for o, u in zip(ch['viseme_O'], ch['viseme_U'])]
    for k in ('Grix_Happy', 'Grix_Smug', 'mouthSmileLeft', 'mouthSmileRight'):
        ch[k] = [v * (1 - (1 - SPEAK_GRIN) * sp) * (1 - ROUND_LET_GO * r) for v, sp, r in zip(ch[k], speaking, rounded)]
    ch['mouthFunnel'] = [min(1.0, .55 * o + .35 * u) for o, u in zip(ch['viseme_O'], ch['viseme_U'])]
    ch['mouthPucker'] = [min(1.0, .6 * u + .2 * o) for o, u in zip(ch['viseme_O'], ch['viseme_U'])]

    # ---- brows: lift on numbers and key words, small movement with the voice
    def add_pulse(name, t0, up, hold, down, value):
        arr = ch.setdefault(name, [0.0] * n)
        for f in range(max(1, fr(t0)), min(n, fr(t0 + up + hold + down)) + 1):
            t = times[f - 1] - t0
            if t < up: w = t / up
            elif t < up + hold: w = 1.0
            else: w = max(0.0, 1 - (t - up - hold) / down)
            w = w * w * (3 - 2 * w)
            arr[f - 1] = max(arr[f - 1], w * value)
    for idx, sc in enumerate(timeline):
        worried = scene_mood(sc, metrics.get(idx, metrics.get(str(idx)))) in ('worried', 'concerned')
        last = -9.0
        for w0, w1, word in sc.get('words', []):
            if EMPHASIS.search(word) and w0 - last > 0.7:
                if worried:
                    add_pulse('browInnerUp', w0 - 0.12, 0.14, max(0.1, w1 - w0), 0.3, 0.3)
                else:
                    lead = rnd.random() < .5      # one brow leads: both at once looks like a puppet
                    for b, hi in (('browOuterUpLeft', lead), ('browOuterUpRight', not lead)):
                        add_pulse(b, w0 - 0.12, 0.14, max(0.1, w1 - w0), 0.3, 0.52 if hi else 0.38)
                    add_pulse('Grix_EarPerk', w0 - 0.06, 0.10, 0.08, 0.25, 0.9)
                    add_pulse('browInnerUp', w0 - 0.12, 0.14, max(0.1, w1 - w0), 0.3, 0.3)
                last = w0
        if sc.get('shot') != 'cta':  # a small lift as each story starts
            for b in ('browOuterUpLeft', 'browOuterUpRight', 'browInnerUp'):
                add_pulse(b, sc['vstart'] - 0.1, 0.18, 0.35, 0.35, 0.3)
    if env:
        ch['browInnerUp'] = [v + 0.08 * _env_at(env, t) * s for v, t, s in zip(ch['browInnerUp'], times, speaking)]

    # ---- an ear flick now and then, in the gaps between the ones the words cause
    t = 2.0 + rnd.uniform(0, 2)
    while t < total - .5:
        add_pulse('Grix_EarPerk', t, 0.07, 0.03, 0.16, 0.5); t += rnd.uniform(3.0, 6.5)

    # ---- blinks
    blink = [0.0] * n
    def add_blink(t0):
        for f in range(max(1, fr(t0)), min(n, fr(t0 + 0.24)) + 1):
            t = times[f - 1] - t0
            w = t / 0.07 if t < 0.07 else 1.0 if t < 0.1 else max(0.0, 1 - (t - 0.1) / 0.14)
            blink[f - 1] = max(blink[f - 1], min(1.0, w))
    starts = [sc['vstart'] - 0.12 for sc in timeline[1:]]
    t = 0.8 + rnd.uniform(0, 0.6); blinks = []
    while t < total - 0.3:
        blinks.append(t)
        if rnd.random() < 0.15: blinks.append(t + 0.28)
        t += rnd.uniform(2.2, 4.6)
    for s in starts:
        if all(abs(s - b) > 0.8 for b in blinks): blinks.append(s)
    for b in blinks: add_blink(b)
    for side in ('Left', 'Right'):
        ch['eyeBlink' + side] = blink[:]
        for k in ('eyeWide' + side, 'eyeSquint' + side):
            if k in ch: ch[k] = [v * (1 - bl) for v, bl in zip(ch[k], blink)]

    # ---- eyes: hold the camera, small saccades, a glance down as each story starts
    yaw, pitch = [0.0] * n, [0.0] * n
    t, gy, gp = 0.0, 0.0, 0.0
    targets = []
    while t < total:
        targets.append((t, gy, gp))
        t += rnd.uniform(0.6, 1.7)
        gy, gp = rnd.uniform(-2.4, 2.4), rnd.uniform(-1.2, 1.4)
    for s in starts:
        targets += [(s - 0.05, rnd.choice((-3.0, 3.0)), -6.0), (s + 0.4, 0.0, 0.0)]
    targets.sort()
    for f in range(1, n + 1):
        tt = times[f - 1]
        cur = [x for x in targets if x[0] <= tt]
        if not cur: continue
        t0, y1, p1 = cur[-1]
        prev = [x for x in targets if x[0] < t0]
        y0, p0 = (prev[-1][1], prev[-1][2]) if prev else (0.0, 0.0)
        w = min(1.0, (tt - t0) / 0.05)   # saccades are quick
        yaw[f - 1], pitch[f - 1] = y0 + (y1 - y0) * w, p0 + (p1 - p0) * w
    ch['eye_yaw'], ch['eye_pitch'] = yaw, pitch
    ch['eyeLookDownLeft'] = ch['eyeLookDownRight'] = [max(0.0, -p) / 12 for p in pitch]

    for k, arr in ch.items():
        if k not in ('eye_yaw', 'eye_pitch'):
            ch[k] = [round(min(1.0, max(0.0, v)), 4) for v in arr]
        else:
            ch[k] = [round(v, 3) for v in arr]
        assert len(ch[k]) == n, k


def static_pose(shape=None, mood=None, jaw=None):
    """One frame's channels for the review sheet: a Rhubarb shape and/or a mood."""
    ch = {'viseme_' + v: 0.0 for v in VISEMES}
    j = 0.0
    if shape:
        w, j = SHAPES[shape]
        for v, x in w.items(): ch['viseme_' + v] = x
    for k, v in MOODS.get(mood or '', {}).items():
        ch[k] = v
    ch['jaw'] = j if jaw is None else jaw
    return ch
