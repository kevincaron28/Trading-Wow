"""Co-articulation for the goblins' mouths (roadmap A10): plain numbers, no Blender, unit-tested in test_coartic.py.

Before (Dec 17 to 22) face_track.build pushed each viseme through a one-way (causal) attack/release filter and then
snapped the rendered frame nearest each M/B/P and F/V to "closed", one frame only. Three things read as robotic:
* the filter only ever follows the sound, so every shape started late and short sounds never got there;
* a rising viseme (30 ms attack) and a falling one (55 ms release) overlapped, so the summed mouth opened wider than
  any one Rhubarb shape between two vowels;
* the closure snap was one frame: the lips popped shut and open again, with the jaw dropping to zero for that frame only.

Now, at 4 samples per frame:
* each viseme cross-fades over BLEND (40 ms) on each side of a cue boundary (a zero-lag smoothstep centred on the
  boundary), so the mouth starts into the next shape 40 ms early and leaves the previous one 40 ms late; lip rounding
  (O, U) gets ROUND_BLEND, as real lips round early. A ramp never takes more than half of a cue, so even a short
  vowel reaches its own shape at its middle;
* M/B/P (viseme_PP) and F/V (viseme_FF) are held at full for their whole cue and only ramp outside it (CLOSE_BLEND),
  so the lips are fully shut (or lip on teeth) for the sound itself; while they close, the other visemes and the jaw
  give way to them (closure dominance) instead of being cut on one frame;
* a closure too short to land on a rendered frame (15 fps anchors) is widened to the rendered frame nearest its middle,
  so every closure is seen;
* the summed opening visemes are capped at CAP, the largest sum of any single Rhubarb shape, so overlaps never open
  wider than a held shape;
* a vowel shorter than FULL_REACH gets only part way to its shape (target undershoot), so a one-frame vowel between
  two closures is a small parting of the lips, not a flick;
* the jaw blends like the lips, gets a small follow-through (a damped spring mixed in at FOLLOW) so it settles
  instead of stopping dead, and a light zero-lag ease (JAW_EASE) so it never flicks open for one frame.

Nothing here shifts time: every blend is centred on the cue boundary, so the mouth stays on the audio from the first
second to the last (test_coartic.py checks a 60 s run). GOLDCANDLE_COARTIC=0 brings back the Dec 22 mouth exactly.
"""
import math, os

BLEND = 0.040          # seconds each side of a cue boundary
ROUND_BLEND = 0.070    # O and U: the lips round earlier and let go later
CLOSE_BLEND = 0.030    # M B P and F V ramp this long outside their cue, then hold full inside it
CLOSURES = ('PP', 'FF')
ROUNDED = ('O', 'U')
CAP = 1.1              # largest viseme sum of one Rhubarb shape (B: DD .55 + SS .35 + kk .2)
GIVE = 0.95            # how much the other visemes give way to a full closure
FOLLOW = 0.3           # share of the jaw taken from the follow-through spring
FULL_REACH = 0.075     # a vowel shorter than this only gets part way to its shape (sqrt of its share), as real ones do
JAW_EASE = 0.033       # zero-lag triangle smoothing of the jaw, seconds each side: no one-frame jaw flicks
SPRING_HZ, SPRING_DAMP = 7.0, 0.55


def enabled():
    return os.environ.get('GOLDCANDLE_COARTIC', '1').strip() != '0'


def runs(labels):
    """[(label, first index, end index)] for each run of equal labels."""
    out, i = [], 0
    for j in range(1, len(labels) + 1):
        if j == len(labels) or labels[j] != labels[i]:
            out.append((labels[i], i, j)); i = j
    return out


def _smoothstep(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def blend(rs, values, n, sdt, each_side):
    """Zero-lag cross-fade between consecutive runs: each step becomes a smoothstep ramp centred on the boundary,
    `each_side` seconds before and after it, but never more than half of either run, so every sound still reaches its
    own shape at its middle and no two ramps overlap. values: target of each run (same order as rs)."""
    out = [0.0] * n
    for (lab, a, b), v in zip(rs, values):
        for i in range(a, b):
            out[i] = v
    h0 = max(1, int(round(each_side / sdt)))
    for k in range(len(rs) - 1):
        v0, v1 = values[k], values[k + 1]
        if v0 == v1:
            continue
        b = rs[k][2]
        h = min(h0, (rs[k][2] - rs[k][1]) // 2, (rs[k + 1][2] - rs[k + 1][1]) // 2)
        for i in range(b - h, b + h):
            s = _smoothstep((i - (b - h) + 0.5) / (2 * h))
            out[i] = v0 + (v1 - v0) * s
    return out


def hold(rs, closing, n, sdt, each_side):
    """1 for the whole of every run whose label is in `closing`, with a smoothstep ramp just outside it (`each_side`
    seconds, at most half of the neighbouring run): the lips are shut when the sound starts and open after it ends."""
    out = [0.0] * n
    h0 = max(1, int(round(each_side / sdt)))
    for k, (lab, a, b) in enumerate(rs):
        if lab not in closing:
            continue
        for i in range(a, b):
            out[i] = 1.0
        if k > 0 and rs[k - 1][0] not in closing:
            pa, pb = rs[k - 1][1], rs[k - 1][2]; h = min(h0, (pb - pa) // 2)
            for i in range(a - h, a):
                out[i] = max(out[i], _smoothstep((i - (a - h) + 0.5) / h))
        if k + 1 < len(rs) and rs[k + 1][0] not in closing:
            na, nb = rs[k + 1][1], rs[k + 1][2]; h = min(h0, (nb - na) // 2)
            for i in range(b, b + h):
                out[i] = max(out[i], 1 - _smoothstep((i - b + 0.5) / h))
    return out


def reach(rs, sdt, full=FULL_REACH):
    """How far each run gets toward its shape: 1 from `full` seconds up, sqrt of the share below (target undershoot)."""
    return [min(1.0, math.sqrt((b - a) * sdt / full)) for _, a, b in rs]


def ease(x, sdt, each_side=JAW_EASE):
    """Zero-lag triangle moving average."""
    n, h = len(x), max(1, int(round(each_side / sdt)))
    k = [h + 1 - abs(i) for i in range(-h, h + 1)]; s = float(sum(k))
    return [sum(w * x[min(n - 1, max(0, i + j - h))] for j, w in enumerate(k)) / s for i in range(n)]


def spring(x, sdt, hz=SPRING_HZ, damp=SPRING_DAMP):
    """A damped spring that chases x: lags a little and overshoots a little, like a heavy jaw."""
    w = 2 * math.pi * hz
    y, v, out = x[0], 0.0, []
    for t in x:
        a = w * w * (t - y) - 2 * damp * w * v
        v += a * sdt; y += v * sdt
        out.append(y)
    return out


def pin_closures(shape_at, cues, sdt, fps, render_step, lead, closures=('A', 'G')):
    """Make each closure cue (A = M B P, G = F V) cover the rendered frame nearest its middle, so it is seen even at
    15 fps. Changes shape_at in place; returns the subsample index of each pinned frame by label."""
    sub = int(round(1.0 / (fps * sdt)))
    m = len(shape_at)
    pinned = []
    for c in cues:
        lab = c['value']
        if lab not in closures:
            continue
        s, e = float(c['start']) - lead, float(c['end']) - lead
        f = 1 + round((s + e) / 2 * fps)
        f = 1 + round((f - 1) / render_step) * render_step
        i = (f - 1) * sub
        if not 0 <= i < m:
            continue
        for j in range(max(0, i - 1), min(m, i + 2)):
            shape_at[j] = lab
        pinned.append((lab, i))
    return pinned


def mouth(shape_at, shapes, visemes, sdt, env_at=None, cap=CAP):
    """Viseme and jaw curves per subsample from the Rhubarb label of each subsample.

    shapes: {label: ({viseme: weight}, jaw)}; env_at(index) -> loudness 0..1 or None.
    Returns ({viseme: [..]}, jaw [..]), all 0..1.
    """
    m = len(shape_at)
    rs = runs(shape_at)
    far = reach(rs, sdt)
    vis = {}
    for v in visemes:
        closing = {lab for lab, (w, _) in shapes.items() if w.get(v, 0.0) >= 0.99}
        if v in CLOSURES and closing:
            vis[v] = hold(rs, closing, m, sdt, CLOSE_BLEND)
        else:
            vis[v] = blend(rs, [shapes[lab][0].get(v, 0.0) * r for (lab, _, _), r in zip(rs, far)], m, sdt,
                           ROUND_BLEND if v in ROUNDED else BLEND)
    jaw = blend(rs, [shapes[lab][1] * r for (lab, _, _), r in zip(rs, far)], m, sdt, BLEND)
    if env_at:
        jaw = [j * (0.72 + 0.42 * env_at(i)) for i, j in enumerate(jaw)]
    sp = spring(jaw, sdt)
    jaw = ease([(1 - FOLLOW) * j + FOLLOW * s for j, s in zip(jaw, sp)], sdt)

    # Closure dominance: as the lips press (or meet the teeth) everything else gives way, the jaw most of all.
    shut = [max(vis[v][i] for v in CLOSURES if v in vis) if any(v in vis for v in CLOSURES) else 0.0 for i in range(m)]
    for v in visemes:
        if v not in CLOSURES:
            vis[v] = [x * (1 - GIVE * c) for x, c in zip(vis[v], shut)]
    jaw = [j * (1 - c) for j, c in zip(jaw, shut)]

    # Never wider than one held shape: cap the summed opening visemes.
    opening = [v for v in visemes if v not in CLOSURES]
    for i in range(m):
        tot = sum(vis[v][i] for v in opening)
        if tot > cap:
            r = cap / tot
            for v in opening:
                vis[v][i] *= r
    for v in visemes:
        vis[v] = [min(1.0, max(0.0, x)) for x in vis[v]]
    return vis, [min(1.0, max(0.0, j)) for j in jaw]
