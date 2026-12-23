"""Goblin trading-floor sound for the GoldCandle shows (Kevin, Dec 19: "sounds or audio ... like an actual trading news
broadcast in the WoW universe", "make sure we stay thematic").

Everything here is synthesized from arithmetic: no samples, no stock, no downloads, so there is nothing to license and
nothing taken from Blizzard's (or anyone's) music or sounds. The tunes are drawn from a seed, so episodes vary.

Instruments: plucked lute, squeezebox, tuba, hand drum, tambourine. Effects: brass market bell, horn call, steam
valve, gear ratchet, coins, coin purse, alarm bell, ticker clacks. Ambience: a murmuring hall, far-off coins, steam.

mix(voice, events, total, seed) is the whole mix; every clip is float32 mono at SR.
"""
import os

import numpy as np

SR = 48000
VOICE_PEAK = 0.9
# Gains against a voice that peaks at VOICE_PEAK. The bed and the hall also duck under speech.
BED, HALL, FX = 0.30, 0.16, 0.55
DUCK_BED, DUCK_HALL, DUCK_FX = 0.26, 0.42, 0.50
DING = 0.4   # the figure's coin (ROADMAP V5): about half the card-reveal coins, and ducked under the word it lands on


def _t(seconds): return np.arange(int(seconds * SR)) / SR
def hz(midi): return 440.0 * 2 ** ((midi - 69) / 12)


def _edge(x, a=0.004, r=0.02):
    """Short fades so no clip starts or stops with a click."""
    n = len(x); a, r = min(n, int(a * SR)), min(n, int(r * SR)); x = x.astype(np.float32)
    if a: x[:a] *= np.linspace(0, 1, a, dtype=np.float32)
    if r: x[-r:] *= np.linspace(1, 0, r, dtype=np.float32)
    return x


def _norm(x, peak=0.8):
    return (x * (peak / max(1e-9, np.abs(x).max()))).astype(np.float32)


def _band(x, lo, hi):
    """Soft-edged band-pass in the frequency domain."""
    f = np.fft.rfftfreq(len(x), 1 / SR); X = np.fft.rfft(x)
    g = 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** 6) / np.sqrt(1 + (f / hi) ** 6)
    return np.fft.irfft(X * g, len(x)).astype(np.float32)


def place(buf, clip, at, gain=1.0):
    i = int(round(at * SR)); s = max(0, -i); i = max(0, i)
    j = min(len(buf), i + len(clip) - s)
    if j > i: buf[i:j] += gain * clip[s: s + j - i]


# ------------------------------------------------------------------ instruments
def lute(midi, seconds=0.9, bright=1.0):
    t = _t(seconds); f = hz(midi); y = np.zeros(len(t))
    for k in range(1, 15):
        fk = f * k * np.sqrt(1 + 0.00012 * k * k)
        if fk > 11000: break
        y += np.sin(np.pi * k * 0.19) / k * bright ** (k - 1) * np.sin(2 * np.pi * fk * t) * np.exp(-t * (2.6 + 0.55 * k + f / 260))
    return _norm(_edge(y, 0.0015, 0.05), 0.7)


def squeezebox(notes, seconds):
    """Two slightly detuned reeds per note, with a bellows swell."""
    t = _t(seconds); y = np.zeros(len(t))
    for m in notes:
        for cents in (-5, 6):
            f = hz(m) * 2 ** (cents / 1200)
            for k in range(1, 9): y += np.sin(2 * np.pi * f * k * t + k * m) / k ** 1.5 * (1.0 if k % 2 else 0.55)
    return _norm(_edge(y * (0.82 + 0.18 * np.sin(2 * np.pi * 0.7 * t)), 0.09, 0.14), 0.5)


def tuba(midi, seconds=0.34):
    t = _t(seconds); f = hz(midi) * (1 - 0.03 * np.exp(-t * 40)); ph = 2 * np.pi * np.cumsum(f) / SR
    bloom = 1 - np.exp(-t * 45)
    y = sum(np.sin(k * ph) / k ** 1.35 * bloom ** (k * 0.6) for k in range(1, 9))
    return _norm(_edge(y * np.exp(-t * 3.2), 0.008, 0.07), 0.8)


def horn(midi, seconds=0.4, vib=0.004):
    """A brassy call: upper partials open as the note is pushed."""
    t = _t(seconds); f = hz(midi) * (1 + vib * np.sin(2 * np.pi * 5.4 * t) * np.clip(t / 0.25 - 0.4, 0, 1))
    ph = 2 * np.pi * np.cumsum(f) / SR; push = np.clip(t / 0.06, 0, 1) * (0.72 + 0.28 * np.exp(-t * 3))
    y = sum(np.sin(k * ph) / k ** 0.95 * push ** (0.5 + 0.42 * k) for k in range(1, 13) if hz(midi) * k < 10000)
    return _norm(_edge(y, 0.012, 0.09), 0.7)


def drum(low=78.0, seconds=0.3):
    t = _t(seconds); f = low * (1 + 0.9 * np.exp(-t * 45))
    skin = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 13)
    slap = _band(np.random.default_rng(3).standard_normal(len(t)), 700, 3200) * np.exp(-t * 85) * 0.35
    return _norm(_edge(skin + slap, 0.001, 0.04), 0.85)


def tambourine(seed=0, seconds=0.12):
    t = _t(seconds); n = _band(np.random.default_rng(seed).standard_normal(len(t)), 5200, 12500)
    return _norm(_edge(n * np.exp(-t * 42), 0.002, 0.03), 0.5)


# ------------------------------------------------------------------ effects
def bell(f0=587.0, seconds=2.2, dull=1.0):
    """Cast-brass bell: a hum tone, inharmonic partials, and a clapper knock."""
    t = _t(seconds); y = np.zeros(len(t))
    for r, a, d in ((0.5, .55, .9), (1, 1, 1.5), (1.19, .6, 1.9), (1.5, .45, 2.3), (2, .75, 2.8), (2.62, .42, 4.2), (3.01, .34, 5.2), (4.17, .25, 7.5), (5.43, .16, 10)):
        y += a * np.sin(2 * np.pi * f0 * r * t) * np.exp(-t * d * dull * 1.15) * (1 + 0.08 * np.sin(2 * np.pi * 3.1 * r * t))
    knock = _band(np.random.default_rng(5).standard_normal(len(t)), 1500, 7000) * np.exp(-t * 130) * 0.8
    return _norm(_edge(y + knock, 0.001, 0.3), 0.8)


def coin(seed=0, seconds=0.5):
    """One gold piece: bright uneven partials, then a couple of quick bounces."""
    r = np.random.default_rng(seed); t = _t(seconds); y = np.zeros(len(t)); f = r.uniform(2300, 3300)
    ratios = np.array([1, 1.48, 2.09, 2.71, 3.36]) * r.uniform(0.985, 1.015, 5)
    for at, g in ((0.0, 1.0), (r.uniform(.07, .10), .42), (r.uniform(.14, .18), .2)):
        i = int(at * SR); tt = t[: len(t) - i]
        y[i:] += g * sum(a * np.sin(2 * np.pi * f * q * tt) * np.exp(-tt * d) for q, a, d in zip(ratios, (1, .8, .55, .35, .2), (15, 19, 25, 33, 44)))
    return _norm(_edge(y, 0.0008, 0.06), 0.6)


def coins(seed=0, n=5, spread=0.42, rise=True):
    """A small pay-out. rise=True stacks upward (a gain)."""
    r = np.random.default_rng(seed); out = np.zeros(int((spread + 0.6) * SR), np.float32)
    for k in range(n):
        c = coin(seed * 31 + k); g = 0.55 + 0.45 * (k + 1) / n
        step = 1 + (0.05 * k if rise else -0.06 * k)
        c = np.interp(np.arange(0, len(c), step), np.arange(len(c)), c).astype(np.float32)
        place(out, c, spread * k / max(1, n - 1) + r.uniform(-.012, .012), g)
    return _norm(out, 0.7)


def purse(seed=0):
    """A purse of gold set down on the counter: a soft thump and a crush of small coins."""
    r = np.random.default_rng(seed); out = np.zeros(int(0.9 * SR), np.float32)
    place(out, drum(62, 0.25), 0, 0.7)
    for k in range(13): place(out, coin(seed * 17 + k, 0.35), abs(r.normal(0.03, 0.07)), r.uniform(.12, .4))
    return _norm(out, 0.75)


def slump(seed=0):
    """A price falling: two sagging tuba notes and one coin rolling off."""
    out = np.zeros(int(0.85 * SR), np.float32)
    for at, a, b in ((0.0, 50, 49), (0.2, 46, 43)):
        t = _t(0.3); f = hz(a) * (hz(b) / hz(a)) ** (t / 0.3); ph = 2 * np.pi * np.cumsum(f) / SR
        place(out, _edge(sum(np.sin(k * ph) / k ** 1.2 for k in range(1, 8)) * np.exp(-t * 3), 0.01, 0.08), at, 0.4)
    place(out, coin(seed + 400), 0.34, 0.4)
    return _norm(out, 0.7)


def steam(seed=0, seconds=0.5):
    """A pressure valve: a rising hiss that shuts off, for layout changes."""
    t = _t(seconds); r = np.random.default_rng(seed); x = r.standard_normal(len(t)); u = t / seconds
    low, high = _band(x, 500, 2200), _band(x, 2400, 9000)
    env = np.clip(u / 0.42, 0, 1) ** 1.8 * np.clip((1 - u) / 0.5, 0, 1) ** 1.3
    return _norm(_edge((low * (1 - u) + high * (0.35 + u)) * env, 0.01, 0.05), 0.55)


def ratchet(seed=0, clicks=6, seconds=0.3):
    """A brass gear catching, quicker as it turns."""
    out = np.zeros(int((seconds + 0.1) * SR), np.float32); r = np.random.default_rng(seed)
    for k in range(clicks):
        t = _t(0.035); f = r.uniform(1500, 1900)
        c = (np.sin(2 * np.pi * f * t) + .6 * np.sin(2 * np.pi * f * 2.37 * t)) * np.exp(-t * 190) + _band(r.standard_normal(len(t)), 900, 5000) * np.exp(-t * 320) * .5
        place(out, _edge(c, 0.0005, 0.005), seconds * (k / clicks) ** 0.8, 0.5 + 0.5 * k / clicks)
    return _norm(out, 0.55)


def turn(seed=0):
    """The set's machinery changing the picture: steam, with a gear under it. 0.18 s before the cut."""
    out = np.zeros(int(0.6 * SR), np.float32); place(out, steam(seed), 0, 0.9); place(out, ratchet(seed), 0.05, 0.45)
    return _norm(out, 0.6)


def tick(seed=0):
    """A brass price ticker printing one line."""
    r = np.random.default_rng(seed); out = np.zeros(int(0.5 * SR), np.float32)
    for at in np.cumsum(r.choice([.045, .045, .09], 7)): place(out, ratchet(seed, 1, 0.01), at, r.uniform(.5, 1))
    return _norm(out, 0.4)


def alarm(seed=0):
    """Breaking news: a hand-rung alarm bell, not an electronic beep."""
    out = np.zeros(int(1.25 * SR), np.float32)
    for k in range(6): place(out, bell(1046 if k % 2 == 0 else 1174, 0.5, 4.0), k * 0.095, 1 - 0.08 * k)
    return _norm(out, 0.7)


def opening(key=50, seed=0):
    """The show opens: the floor bell, a drum and a three-note horn call, out of the way before the first word lands."""
    out = np.zeros(int(2.6 * SR), np.float32)
    place(out, bell(hz(key + 24), 2.4), 0.0, 0.75); place(out, drum(64, 0.4), 0.0, 0.9); place(out, purse(seed), 0.02, 0.35)
    for at, iv, d, g in ((0.0, 0, .15, .6), (0.14, 7, .15, .65), (0.28, 12, .55, .8)):
        place(out, horn(key + 12 + iv, d), at, g); place(out, horn(key + iv, d), at, g * .55)
    place(out, drum(70), 0.28, 0.8)
    return _norm(out, 0.9)


def closing(key=50, seed=0):
    """Sign-off: the call answered downward, a full chord, coins and the bell."""
    out = np.zeros(int(3.0 * SR), np.float32)
    for at, iv, d in ((0, 12, .16), (.16, 7, .16), (.32, 0, .9)): place(out, horn(key + 12 + iv, d), at, .6)
    for k, iv in enumerate((0, 7, 12, 16, 19)): place(out, lute(key + iv, 1.6), .32 + k * .022, .5)
    place(out, tuba(key - 12, .7), .32, .6); place(out, drum(64, .4), .32, .8)
    place(out, purse(seed + 9), .40, .45); place(out, bell(hz(key + 24), 2.2), .32, .4)
    return _norm(out, 0.85)


# ------------------------------------------------------------------ the bed and the hall
MODE = (0, 2, 3, 5, 7, 9, 10)                     # dorian: sly rather than sad
PROGS = ((0, 3, 0, 4), (0, 6, 3, 0), (0, 2, 3, 4), (0, 5, 3, 6))


def degree(key, d): return key + 12 * (d // 7) + MODE[d % 7]
def key_of(seed): return (50, 48, 52, 45)[seed % 4]


def bed(seconds, seed=0, soft=False):
    """A tavern band keeping time under the read: tuba and lute trading beats, hand drum, squeezebox chords, and a short
    lute figure in the gaps. Swung, and thin between 1 and 4 kHz where the words are."""
    rng = np.random.default_rng(seed); key = key_of(seed); bpm = (100, 104, 108)[seed // 4 % 3]; beat = 60 / bpm; swing = 0.62
    n = int(seconds * SR); out = np.zeros(n + SR * 3, np.float32); prog = PROGS[seed // 12 % len(PROGS)]
    bars = int(np.ceil(seconds / (4 * beat)))
    figure = [int(v) for v in rng.choice([0, 1, 2, 4, 5], 6)]                # this episode's own little tune
    slots = sorted(rng.choice([1, 2, 3, 4, 5, 6, 7], 5, replace=False))
    memo = {}
    def note(fn, *a):
        if (fn, a) not in memo: memo[(fn, a)] = fn(*a)
        return memo[(fn, a)]
    for b in range(bars):
        t0 = b * 4 * beat; root = prog[b % len(prog)]; chord = tuple(degree(key + 12, root + s) for s in (0, 2, 4)); fill = b % 4 == 3
        place(out, note(tuba, degree(key - 12, root)), t0, .60)
        place(out, note(tuba, degree(key - 12, root + 4) - 12 * (root + 4 >= 7)), t0 + 2 * beat, .50)
        if fill: place(out, note(tuba, degree(key - 12, root + 2)), t0 + (3 + swing) * beat, .38)
        for k in (1, 3):
            for s, m in enumerate(chord): place(out, note(lute, m, .42), t0 + k * beat + s * .011, .30)
        dr = soft_drum if soft else drum   # soft: a felt beater and a quiet tambourine (Kevin, Dec 22)
        place(out, note(dr, 78.0), t0, .42); place(out, note(dr, 96.0), t0 + 2 * beat, .30); place(out, note(dr, 110.0), t0 + (2 + swing) * beat, .2)
        for k in range(4): place(out, note(tambourine, k), t0 + (k + swing) * beat, (.07 if k % 2 else .11) * (.4 if soft else 1))
        if b % 2 == 0: place(out, note(squeezebox, chord, round(4 * beat * .96, 4)), t0, .20)
        if b % 4 in (1, 3):
            for s, d in zip(slots, figure):
                place(out, note(lute, degree(key + 24, root + d), .7), t0 + (s // 2 + (swing if s % 2 else 0)) * beat, .24)
    return _norm(out[:n], 0.8)


def hall(seconds, seed=0):
    """The trading floor behind the desk: many low voices with no words, far-off coins, gears and steam."""
    rng = np.random.default_rng(seed + 77); n = int(seconds * SR); out = np.zeros(n, np.float32); t = np.arange(n) / SR
    for v in range(9):
        f0 = rng.uniform(95, 210); rate = rng.uniform(2.6, 4.6)
        knots = int(seconds * rate) + 3; kx = np.arange(knots) / rate
        pitch = np.interp(t, kx, f0 * 2 ** (rng.normal(0, 2.2, knots) / 12)); loud = np.interp(t, kx, rng.choice([0, .25, .7, 1], knots, p=[.4, .2, .25, .15]))
        ph = 2 * np.pi * np.cumsum(pitch) / SR; y = sum(np.sin(k * ph) / k for k in range(1, 12)) * loud
        out += _band(y, rng.uniform(250, 380), rng.uniform(750, 1250)) * rng.uniform(.5, 1)
    out = _norm(out, 0.5) + 0.05 * _norm(_band(rng.standard_normal(n), 120, 700), .5)
    at = rng.uniform(.8, 2)
    while at < seconds:
        k = rng.integers(4); s = int(rng.integers(1 << 20))
        clip = (coins(s, 3), ratchet(s, 8, .5), steam(s, .9), tick(s))[k]
        place(out, _band(clip, 200, 3800), at, (.20, .16, .12, .22)[k]); at += rng.uniform(1.1, 2.9)
    far = np.zeros(int(.5 * SR)); far[0] = 1                                   # a wooden hall's short tail
    for k in range(60): far[int(rng.uniform(.012, .48) * SR)] += rng.normal(0, .12) * np.exp(-k / 25)
    m = n + len(far); wet = np.fft.irfft(np.fft.rfft(out, m) * np.fft.rfft(far, m), m)[:n]
    e = np.minimum(1, np.minimum(t / .5, (seconds - t) / .8)).clip(0, 1)
    return _norm(wet * e, 0.5)


# ------------------------------------------------------------------ softer voices (Kevin, Dec 22: "the intro jingle is a bit
# agressive ... rework some sounds and music"; "wow goblin themed sounds"). Same goblin trading house, played gently: round
# tones with few upper partials, slow attacks, no drum slap, and nothing bright between 2 and 5 kHz where it bites.
def _lowpass(x, hi):
    f = np.fft.rfftfreq(len(x), 1 / SR); X = np.fft.rfft(x)
    return np.fft.irfft(X / np.sqrt(1 + (f / hi) ** 4), len(x)).astype(np.float32)


def mellow_horn(midi, seconds=0.5, attack=0.05):
    """A muted harbour horn: the brass call with its edge taken off (six partials, falling fast, rounded attack)."""
    t = _t(seconds); f = hz(midi) * (1 + 0.003 * np.sin(2 * np.pi * 5.0 * t) * np.clip(t / 0.3 - 0.3, 0, 1))
    ph = 2 * np.pi * np.cumsum(f) / SR; swell = np.clip(t / attack, 0, 1) ** 2
    y = sum(np.sin(k * ph) / k ** 1.9 for k in range(1, 7) if hz(midi) * k < 3500) * swell
    return _norm(_edge(_lowpass(y, 2400), 0.01, min(0.18, seconds * 0.4)), 0.7)


def soft_drum(low=70.0, seconds=0.35):
    """A felt beater on a hand drum: the skin only, no slap."""
    t = _t(seconds); f = low * (1 + 0.35 * np.exp(-t * 30))
    return _norm(_edge(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * np.clip(t / 0.006, 0, 1), 0.004, 0.06), 0.8)


def soft_bell(f0=587.0, seconds=2.4):
    """The counting-house bell struck with a padded hammer: hum and strike tones, the high partials and knock gone."""
    t = _t(seconds); y = np.zeros(len(t))
    for r, a, d in ((0.5, .7, .7), (1, 1, 1.2), (1.19, .45, 1.8), (1.5, .3, 2.4), (2, .35, 3.0), (2.62, .12, 5.0)):
        y += a * np.sin(2 * np.pi * f0 * r * t) * np.exp(-t * d) * (1 + 0.06 * np.sin(2 * np.pi * 2.7 * r * t))
    return _norm(_edge(y * np.clip(t / 0.012, 0, 1), 0.002, 0.3), 0.8)


def tine(midi, seconds=1.4):
    """A goblin clockwork music box: one steel tine, struck soft."""
    t = _t(seconds); f = hz(midi)
    y = np.sin(2 * np.pi * f * t) * np.exp(-t * 2.4) + 0.22 * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t * 5) \
        + 0.06 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t * 14)
    return _norm(_edge(y * np.clip(t / 0.004, 0, 1), 0.002, 0.2), 0.6)


def soft_coins(seed=0, n=3, spread=0.3):
    """A few gold pieces set down, not thrown: lower, duller and quieter than coins()."""
    r = np.random.default_rng(seed); out = np.zeros(int((spread + 0.6) * SR), np.float32)
    for k in range(n):
        c = coin(seed * 31 + k)
        c = np.interp(np.arange(0, len(c), 0.72), np.arange(len(c)), c).astype(np.float32)   # a fourth lower
        place(out, _lowpass(c, 3200), spread * k / max(1, n - 1) + r.uniform(-.01, .01), 0.5 + 0.3 * k / n)
    return _norm(out, 0.55)


def soft_steam(seed=0, seconds=0.55):
    """A pressure valve sighing open: the hiss kept low and short, no top end."""
    t = _t(seconds); x = np.random.default_rng(seed).standard_normal(len(t)); u = t / seconds
    env = np.sin(np.pi * np.clip(u, 0, 1)) ** 2
    return _norm(_edge(_lowpass(_band(x, 300, 2600), 2200) * env, 0.02, 0.06), 0.45)


# ---- three softer openings to pick from (each about 2.4 s, out of the way before the first word)
def opening_counting_house(key=50, seed=0):
    """A: the counting house opens. A padded bell, a lute rolling up the chord over a squeezebox swell, coins set down."""
    out = np.zeros(int(2.8 * SR), np.float32); chord = (degree(key + 12, 0), degree(key + 12, 2), degree(key + 12, 4))
    place(out, soft_bell(hz(key + 12), 2.4), 0.0, 0.55)
    place(out, squeezebox(chord, 2.2), 0.05, 0.45)
    for k, iv in enumerate((0, 7, 12, 16, 19)): place(out, lute(key + iv, 1.4, 0.7), 0.10 + k * 0.11, 0.38 + 0.03 * k)
    place(out, tuba(key - 12, 0.9), 0.08, 0.35)
    place(out, soft_coins(seed + 3), 0.62, 0.30)
    return _norm(_lowpass(out, 5000), 0.75)


def opening_harbour_horn(key=50, seed=0):
    """B: today's three-note call kept (so the show still sounds like itself), on a muted horn, a felt drum and a padded bell."""
    out = np.zeros(int(2.8 * SR), np.float32)
    place(out, soft_bell(hz(key + 12), 2.4), 0.0, 0.45); place(out, soft_drum(62, 0.4), 0.0, 0.45)
    for at, iv, d, g in ((0.0, 0, .22, .45), (0.22, 7, .22, .5), (0.44, 12, .9, .6)):
        place(out, mellow_horn(key + 12 + iv, d), at, g); place(out, mellow_horn(key + iv, d), at, g * .5)
    place(out, tuba(key - 12, 1.0), 0.44, 0.4); place(out, soft_drum(70), 0.44, 0.35)
    place(out, soft_coins(seed + 5, 2), 0.58, 0.22)
    return _norm(_lowpass(out, 4500), 0.75)


def opening_tinker_box(key=50, seed=0):
    """C: a goblin tinker's music box. A gear winds, a valve sighs, a sly little tune on the tines, a coin to end it."""
    out = np.zeros(int(2.8 * SR), np.float32)
    place(out, _lowpass(ratchet(seed, 5, 0.25), 3000), 0.0, 0.28); place(out, soft_steam(seed), 0.12, 0.30)
    tune = ((0, 0.38), (2, 0.52), (4, 0.66), (3, 0.80), (4, 0.94), (7, 1.08))     # dorian, up and a wink at the top
    for d, at in tune: place(out, tine(degree(key + 24, d), 1.3), at, 0.42)
    place(out, squeezebox((degree(key + 12, 0), degree(key + 12, 4)), 1.5), 0.36, 0.22)
    place(out, tuba(key - 12, 0.8), 1.08, 0.32); place(out, soft_coins(seed + 7, 2), 1.16, 0.25)
    return _norm(_lowpass(out, 5000), 0.72)


# ---- the rest of the set, played gently to match (same cues, same places in the show)
def turn_soft(seed=0):
    """Layout change: the valve sighs and one gear catches, under 2.5 kHz."""
    out = np.zeros(int(0.6 * SR), np.float32); place(out, soft_steam(seed), 0, 0.9)
    place(out, _lowpass(ratchet(seed, 3, 0.18), 2500), 0.12, 0.35)
    return _norm(out, 0.5)


def alarm_soft(seed=0):
    """Breaking news: the floor bell rung four times by hand, padded, instead of six bright strikes."""
    out = np.zeros(int(1.6 * SR), np.float32)
    for k in range(4): place(out, soft_bell(784 if k % 2 == 0 else 880, 0.9), k * 0.17, 1 - 0.12 * k)
    return _norm(out, 0.65)


def closing_soft(key=50, seed=0):
    """Sign-off: the muted horn answers downward, a lute chord, the tuba and a few coins on the padded bell."""
    out = np.zeros(int(3.0 * SR), np.float32)
    for at, iv, d in ((0, 12, .2), (.2, 7, .2), (.4, 0, .9)): place(out, mellow_horn(key + iv, d), at, .5)
    for k, iv in enumerate((0, 7, 12, 16, 19)): place(out, lute(key + iv, 1.6, 0.7), .40 + k * .03, .42)
    place(out, tuba(key - 12, .8), .40, .5); place(out, soft_drum(64, .4), .40, .4)
    place(out, soft_coins(seed + 9), .50, .3); place(out, soft_bell(hz(key + 12), 2.2), .40, .3)
    return _norm(_lowpass(out, 4500), 0.8)


def purse_soft(seed=0):
    return _norm(_lowpass(purse(seed), 3500), 0.6)


def tick_soft(seed=0):
    return _norm(_lowpass(tick(seed), 3000), 0.35)


def ding(seed=0):
    """The figure lands (ROADMAP V5): one gold piece set on the counter, short and bright, no bounces."""
    t = _t(0.32); r = np.random.default_rng(seed); f = r.uniform(2500, 2900)
    y = sum(a * np.sin(2 * np.pi * f * q * t) * np.exp(-t * d) for q, a, d in ((1, 1, 14), (1.48, .5, 20), (2.09, .28, 28), (2.71, .12, 38)))
    return _norm(_edge(y, 0.0008, 0.05), 0.5)


def ding_soft(seed=0):
    """The soft set's ding: a third lower, the top end rolled off (like soft_coins)."""
    c = ding(seed); c = np.interp(np.arange(0, len(c), 0.8), np.arange(len(c)), c).astype(np.float32)
    return _norm(_lowpass(c, 3600), 0.45)


OPENINGS = dict(counting_house=opening_counting_house, harbour_horn=opening_harbour_horn, tinker_box=opening_tinker_box)
# Level of each opening over the silent title second: measured after the -14 LUFS master step, so the opening sits about
# 3 LU under the voice (the Dec 19 opening played 3.6 LU over it, which is what made it feel aggressive).
INTRO_GAIN = dict(counting_house=.59, harbour_horn=.42, tinker_box=.63)


# ------------------------------------------------------------------ desk sound tags (ROADMAP W8)
# One short original sound when a desk's strap comes up, under 1 s each: a steam whistle for the Gadgetzan Wire (alerts),
# a far zeppelin horn for Across the Counter (the faction gap) and a till's ratchet for the Dockside Flip. Synthesized
# here like every other cue; nothing sampled. GOLDCANDLE_DESK_TAGS=off leaves them out.
def whistle(seed=0, seconds=0.62):
    """A small steam whistle: two pipes a sixth apart, a breathy start, a slight droop as the steam runs out."""
    t = _t(seconds); u = t / seconds; r = np.random.default_rng(seed)
    bend = 1 + 0.025 * np.clip(u / 0.12, 0, 1) - 0.04 * u ** 2
    tone = sum(a * np.sin(2 * np.pi * f * np.cumsum(bend) / SR) for f, a in ((1180.0, 1.0), (1980.0, 0.55), (2360.0, 0.2)))
    air = _band(r.standard_normal(len(t)), 1500, 6000) * (0.5 * np.exp(-u * 9) + 0.12)
    env = np.clip(u / 0.06, 0, 1) * np.clip((1 - u) / 0.25, 0, 1)
    return _norm(_edge((tone * 0.7 + air) * env, 0.005, 0.05), 0.5)


def zeppelin_horn(seed=0, seconds=0.92):
    """A zeppelin's horn far across the harbour: a low reedy note, its top rolled off by the distance."""
    t = _t(seconds); u = t / seconds; f = hz(43) * (1 + 0.004 * np.sin(2 * np.pi * 4.5 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.3 * np.sin(3 * ph) + 0.15 * np.sin(5 * ph)
    env = np.clip(u / 0.18, 0, 1) ** 1.5 * np.clip((1 - u) / 0.35, 0, 1)
    return _norm(_edge(_lowpass(tone * env, 900), 0.02, 0.08), 0.5)


def till(seed=0):
    """A goblin till: the ratchet of the drawer handle, then a small bell. About 0.7 s."""
    out = np.zeros(int(0.75 * SR), np.float32)
    place(out, ratchet(seed, clicks=7, seconds=0.26), 0, 0.8); place(out, soft_bell(1318.0, 0.42), 0.3, 0.45)
    return _norm(out, 0.55)


# ------------------------------------------------------------------ the harbour, for the podcast (ROADMAP W5)
# GoldCandle Weekly by ear: a harbour bed (waves on the pilings, gulls far off, a dock plank creaking) under the cold open
# only, one padded ship's bell at each segment change and a lower one for the sign-off. Synthesized here from noise and
# sine waves like every other cue: nothing sampled, nothing downloaded. media/podcast.py places them
# (GOLDCANDLE_PODCAST_EAR=off leaves them out).
def waves(seconds, seed=0):
    """Small harbour waves against the pilings: low rolling noise that swells and falls every few seconds, with a soft
    wash of spray on each crest."""
    r = np.random.default_rng(seed + 501); n = int(seconds * SR); t = np.arange(n) / SR
    body = _lowpass(_band(r.standard_normal(n), 50, 900), 650)
    wash = _band(r.standard_normal(n), 900, 3600)
    env = np.zeros(n); at = -r.uniform(0, 3)
    while at < seconds + 3:
        period = r.uniform(4.5, 7.5); peak = at + period * 0.45
        env += r.uniform(.6, 1) * np.exp(-((t - peak) / (period * 0.26)) ** 2)
        at += period * r.uniform(.55, .8)
    env = 0.3 + env / max(1e-9, env.max())
    crest = (env / env.max()) ** 4
    return _norm(_edge(_norm(body, 1) * env + 0.22 * _norm(wash, 1) * crest, 0.3, 0.3), 0.6)


def gull(seed=0, calls=3):
    """A gull far off over the water: a few falling, nasal "kyow" calls, softened by the distance."""
    r = np.random.default_rng(seed + 601); out = np.zeros(int(1.6 * SR), np.float32); at = 0.0
    for k in range(calls):
        d = r.uniform(.17, .26); t = _t(d); u = t / d; f0 = r.uniform(1450, 1850)
        f = f0 * (0.9 + 0.3 * np.exp(-((u - 0.18) / 0.14) ** 2) - 0.32 * u)       # up quickly, then a long fall
        ph = 2 * np.pi * np.cumsum(f) / SR
        y = sum(np.sin(k * ph) / k ** (0.8 if k % 2 else 1.6) for k in range(1, 7))
        y *= (1 + 0.35 * np.sin(2 * np.pi * 68 * t)) * np.sin(np.pi * u) ** 0.7     # the rasp, and the call's own swell
        place(out, _edge(y, 0.004, 0.03), at, 1 - 0.18 * k); at += d + r.uniform(.07, .15)
    return _norm(_edge(_lowpass(out[: int((at + .05) * SR)], 3800), 0.002, 0.05), 0.5)


def creak(seed=0, seconds=0.8):
    """An old dock plank taking weight: the wood's stick-slip, a slowing then quickening train of dry clicks, through
    the board's hollow ring."""
    r = np.random.default_rng(seed + 701); t = _t(seconds); u = t / seconds
    rate = r.uniform(26, 40) * (1 + 1.1 * np.sin(np.pi * u) ** 2)
    ph = np.cumsum(rate) / SR; x = np.zeros(len(t))
    at = np.flatnonzero(np.diff(np.floor(ph)) > 0); x[at] = r.uniform(.55, 1, len(at))
    fr = r.uniform(380, 620); kt = _t(0.03)
    kern = np.sin(2 * np.pi * fr * kt) * np.exp(-kt * 170) + 0.5 * np.sin(2 * np.pi * 2.31 * fr * kt) * np.exp(-kt * 260)
    y = np.convolve(x, kern)[: len(t)] * np.sin(np.pi * u) ** 0.8
    return _norm(_edge(_lowpass(y, 2600), 0.01, 0.05), 0.5)


def harbour(seconds, seed=0):
    """The harbour bed: waves all the way, a gull now and then and the dock creaking, fading in and out."""
    r = np.random.default_rng(seed + 801); n = int(seconds * SR)
    out = 0.85 * waves(seconds, seed).astype(np.float32)
    at, k = r.uniform(.3, .9), 0
    while at < seconds - 1.0:
        place(out, gull(seed * 7 + k, int(r.integers(2, 4))), at, r.uniform(.16, .26)); at += r.uniform(3.5, 6.0); k += 1
    at, k = r.uniform(1.4, 2.4), 0
    while at < seconds - 0.9:
        place(out, creak(seed * 11 + k, r.uniform(.6, 1.0)), at, r.uniform(.2, .3)); at += r.uniform(2.6, 4.6); k += 1
    t = np.arange(n) / SR; e = np.clip(np.minimum(t / 0.8, (seconds - t) / 1.0), 0, 1)
    return _norm(out * e, 0.5)


SHIP_BELL, SHIP_BELL_LOW = hz(81), hz(74)   # A5 for a segment change, the D a fifth below for the sign-off


def ship_bell(seed=0, low=False):
    """A ship's bell on the dock struck once with a padded clapper (soft_bell's tone): a segment change, or, lower and
    longer, the sign-off."""
    return _norm(_lowpass(soft_bell(SHIP_BELL_LOW if low else SHIP_BELL, 2.8 if low else 1.8), 4500), 0.7)


DESK_TAGS = {"BREAKING": "whistle", "ACROSS THE COUNTER": "zephorn", "DOCKSIDE FLIP": "till"}
TAG_GAIN = dict(whistle=.4, zephorn=.5, till=.5)
def desk_tags_on(): return os.environ.get("GOLDCANDLE_DESK_TAGS", "on").strip().lower() != "off"


# ------------------------------------------------------------------ the mix
FXS = dict(turn=turn, up=lambda s: coins(s, 5), down=slump, flat=tick, gold=purse, alarm=alarm, tick=tick, ding=ding,
           whistle=whistle, zephorn=zeppelin_horn, till=till)
FXS_SOFT = dict(turn=turn_soft, up=lambda s: soft_coins(s, 4), down=slump, flat=tick_soft, gold=purse_soft, alarm=alarm_soft, tick=tick_soft, ding=ding_soft,
                whistle=whistle, zephorn=zeppelin_horn, till=till)
# GOLDCANDLE_SOUND=classic brings back the Dec 19 set (bright horn call, drums with slap, six-strike alarm).
# GOLDCANDLE_INTRO picks the opening from OPENINGS.
DEFAULT_INTRO = "counting_house"   # Kevin, Dec 22: "A: Counting house"


def style(name=None): return (name or os.environ.get("GOLDCANDLE_SOUND") or "soft").strip().lower()
def intro_name(name=None):
    n = (name or os.environ.get("GOLDCANDLE_INTRO") or DEFAULT_INTRO).strip().lower()
    return n if n in OPENINGS else DEFAULT_INTRO


def duck(voice, low, attack=0.05, hold=0.22):
    """Gain curve: 1 in the gaps, `low` under speech, held over the short breaths so the bed does not pump."""
    hop = SR // 100; m = len(voice) // hop + 1
    v = np.abs(np.pad(voice, (0, m * hop - len(voice)))).reshape(m, hop).max(axis=1) > 0.03
    h = int(hold * 100); a = int(attack * 100)
    on = np.convolve(v, np.ones(h + a + 1))[a: a + m] > 0                         # a little before, longer after
    g = np.where(on, low, 1.0); k = np.hanning(17); g = np.convolve(np.pad(g, 8, mode="edge"), k / k.sum(), mode="valid")
    return np.interp(np.arange(len(voice)), np.arange(m) * hop, g).astype(np.float32)


# Kevin, Dec 22: "grix voice starts of un audible with the intro sound". The 2.25 s opening plays under the title second and
# was still ringing through Grix's first words (ducked only to half). It now fades to OPEN_UNDER and is down before the
# first word, so the hook is heard clearly and the opening's tail stays as a faint ring under it.
OPEN_UNDER, OPEN_FADE, OPEN_CLEAR = 0.08, 0.35, 0.05
def open_under(n, first):
    """Gain for the opening: 1, then a smooth OPEN_FADE fade to OPEN_UNDER that ends OPEN_CLEAR before the first word."""
    t = np.arange(n) / SR; end = first - OPEN_CLEAR; u = np.clip((t - (end - OPEN_FADE)) / OPEN_FADE, 0, 1)
    return (1 - (1 - OPEN_UNDER) * (0.5 - 0.5 * np.cos(np.pi * u))).astype(np.float32)


def mix(voice, events, total, seed=0, sound=None, intro=None):
    """voice: float mono, already placed on the show clock. events: (name, seconds) with names from FXS.
    Returns the mix at the voice's length; loudness is set afterwards by the encoder's measured gain."""
    n = len(voice); key = key_of(seed)
    speech = voice * (VOICE_PEAK / max(1e-6, float(np.abs(voice).max())))
    fit = lambda x: np.pad(x[:n], (0, max(0, n - len(x))))
    soft = style(sound) != "classic"; fxs = FXS_SOFT if soft else FXS
    open_fn = OPENINGS[intro_name(intro)] if soft else opening; close_fn = closing_soft if soft else closing
    music = fit(bed(total, seed, soft)); t = np.arange(n) / SR
    music *= np.interp(t, [0, .5, 1.3, max(1.31, total - 1.6), max(1.32, total - .7)], [0, 0, 1, 1, 0]).astype(np.float32)   # opening and closing play alone
    said = np.flatnonzero(np.abs(speech) > .03); last = said[-1] / SR if len(said) else 0.0
    fx = np.zeros(n, np.float32); op = np.zeros(n, np.float32)
    place(op, open_fn(key, seed), 0, (INTRO_GAIN[intro_name(intro)] if soft else .95) if not len(said) or said[0] / SR > .4 else .4)     # under the voice when the news opens the show
    if len(said): op *= open_under(n, said[0] / SR)
    fx += op
    place(fx, close_fn(key, seed), max(0, min(last + .05, total - 1.0) - .32), .6)     # its chord lands as the last word ends
    for k, (name, at) in enumerate(events): place(fx, fxs[name](seed % 9973 + k), at, dict(turn=.5, tick=.5, flat=.6, alarm=.9, ding=DING, **TAG_GAIN).get(name, .75))
    out = speech + BED * music * duck(voice, DUCK_BED) + HALL * fit(hall(total, seed)) * duck(voice, DUCK_HALL) + FX * fx * duck(voice, DUCK_FX)
    f = np.interp(t, [0, max(.01, total - .25), max(.02, total)], [1, 1, 0]).astype(np.float32)
    out = out * f; peak = float(np.abs(out).max())
    return (out / peak * .98 if peak > .98 else out).astype(np.float32)
