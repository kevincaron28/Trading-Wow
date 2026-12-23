"""Pictures painted in code for the clear studio set (goblin_studio.py, Dec 23): the tall side screens' market column and
the harbour town seen through the big window. Original, drawn here from rectangles, gradients and noise: no game art.

Each function returns rows of RGBA floats (0..1), bottom row first (Blender's image order), as a numpy array of shape
(h, w, 4). Kept free of Blender so the unit tests can draw them in plain Python (with numpy).
"""
import math

try:
    import numpy as np
except ImportError:          # pragma: no cover - the tests skip the drawing without numpy
    np = None

NAVY = (0.010, 0.022, 0.045)
GOLD = (1.00, 0.72, 0.22)
UP = (0.18, 0.92, 0.45)
DOWN = (0.98, 0.28, 0.24)


def _rng(seed):
    return np.random.default_rng(seed)


def _box(img, x0, y0, x1, y1, col, a=1.0):
    """Fill a rectangle given in 0..1 units (y from the bottom)."""
    h, w = img.shape[:2]
    X0, X1 = int(max(0, min(w, x0 * w))), int(max(0, min(w, x1 * w)))
    Y0, Y1 = int(max(0, min(h, y0 * h))), int(max(0, min(h, y1 * h)))
    if X1 <= X0 or Y1 <= Y0: return
    img[Y0:Y1, X0:X1, :3] = img[Y0:Y1, X0:X1, :3] * (1 - a) + np.array(col) * a


def ticker_column(w=256, h=900, seed=1):
    """A portrait market screen like the pillar panels on a business channel's set: a gold header band, a candle chart in
    the top third, then rows of price bars (green up, red down) on a deep navy ground with faint row stripes."""
    r = _rng(seed); img = np.zeros((h, w, 4)); img[..., 3] = 1; img[..., :3] = NAVY
    _box(img, 0, .955, 1, 1, GOLD, .95)                                  # header band
    _box(img, .06, .962, .55, .99, (0.06, 0.05, 0.03), .8)               # a dark title slot in the band
    # candle chart, top third
    n = 18; price = .5
    for i in range(n):
        o = price; price = min(.92, max(.08, price + r.normal(0, .09))); c = price
        lo, hi = min(o, c) - abs(r.normal(0, .045)), max(o, c) + abs(r.normal(0, .045))
        x = .06 + i * .88 / n; col = UP if c >= o else DOWN
        y = lambda v: .66 + v * .26
        _box(img, x + .018, y(lo), x + .026, y(hi), col, .9)                 # wick
        _box(img, x + .005, y(min(o, c)), x + .04, y(max(o, c)) + .004, col, .95)   # body
    _box(img, .04, .655, .96, .658, GOLD, .6)                              # baseline
    # rows of price bars
    rows = 14
    for k in range(rows):
        y0 = .03 + k * .6 / rows; y1 = y0 + .6 / rows * .78
        if k % 2: _box(img, 0, y0 - .004, 1, y1 + .004, (0.03, 0.06, 0.10), 1.0)
        up = r.random() > .4; col = UP if up else DOWN
        _box(img, .06, y0 + .006, .36, y1 - .006, (0.55, 0.62, 0.72), .55)    # the name, as a grey bar
        _box(img, .42, y0 + .006, .42 + .44 * r.uniform(.25, 1), y1 - .006, col, .85)
        _box(img, .9, y0 + .01, .94, y1 - .01, col, .95)                  # arrow block
    return np.clip(img, 0, 1)


def harbour_dusk(w=1024, h=768, seed=7):
    """A goblin harbour town at dusk, as seen through a big studio window: a violet-to-amber sky, a low sun, a teal bay
    with glints, a town of huts on stilts along the shore, dock cranes, a two-masted ship at the pier and a round
    airship over the hills. Silhouettes in dark plum, warm lit windows."""
    r = _rng(seed); img = np.zeros((h, w, 4)); img[..., 3] = 1
    ys = np.linspace(0, 1, h)[:, None]; xs = np.linspace(0, 1, w)[None, :]
    horizon = .42
    sky_t = np.clip((ys - horizon) / (1 - horizon), 0, 1)
    top, mid, low = np.array((.16, .10, .26)), np.array((.62, .28, .34)), np.array((1.0, .62, .28))
    sky = np.where(sky_t[..., None] < .35, low + (mid - low) * (sky_t[..., None] / .35),
                   mid + (top - mid) * ((sky_t[..., None] - .35) / .65))
    sea_t = np.clip((horizon - ys) / horizon, 0, 1)
    sea = np.array((.07, .26, .30)) + (np.array((.02, .09, .12)) - np.array((.07, .26, .30))) * sea_t[..., None]
    img[..., :3] = np.where((ys >= horizon)[..., None], sky, sea)
    # sun and its glow
    sx, sy = .63, horizon + .06
    d = np.sqrt(((xs - sx) * w / h) ** 2 + (ys - sy) ** 2)
    img[..., :3] += np.clip(.9 - d * 9, 0, 1)[..., None] * np.array((1.0, .85, .5))
    img[..., :3] += np.clip(.35 - d * 1.6, 0, 1)[..., None] * np.array((.5, .25, .1)) * (ys >= horizon)[..., None]
    # glints on the water under the sun
    glint = (ys < horizon) & (np.abs(xs - sx) < .05 + (horizon - ys) * .25)
    stripes = (np.sin(ys * 340 + np.sin(xs * 90 + ys * 30) * 3 + r.normal(0, .4, (h, 1))) > .7)
    img[..., :3] += (glint & stripes)[..., None] * np.array((.9, .6, .3)) * .45
    plum = (0.09, 0.05, 0.10)
    # hills behind the town
    hill = horizon + .05 + .06 * np.sin(xs * 5.5 + 1) + .03 * np.sin(xs * 13)
    img[..., :3] = np.where((ys < hill)[..., None] & (ys >= horizon - .005)[..., None], np.array((0.20, 0.10, 0.18)), img[..., :3])
    # the town on stilts along the left shore
    x = .02
    while x < .52:
        bw = r.uniform(.04, .08); bh = r.uniform(.05, .12); base = horizon + .01
        _box(img, x, horizon - .03, x + .004, base, plum)                          # stilts
        _box(img, x + bw - .006, horizon - .03, x + bw - .002, base, plum)
        _box(img, x, base, x + bw, base + bh, plum)
        steps = 12                                                                   # a pointed roof
        for k in range(steps):
            f = k / steps; rw = bw * (1 - f) / 2
            _box(img, x + bw / 2 - rw - .006, base + bh + f * .05, x + bw / 2 + rw + .006, base + bh + (f + 1.5 / steps) * .05, plum)
        for _ in range(r.integers(1, 3)):                                           # warm windows
            wx = x + r.uniform(.008, bw - .02); wy = base + r.uniform(.015, bh - .02)
            _box(img, wx, wy, wx + .010, wy + .016, (1.0, .70, .30))
        x += bw + r.uniform(.006, .02)
    # dock cranes
    for cx, ch in ((.56, .24), (.66, .19)):
        _box(img, cx, horizon - .02, cx + .008, horizon + ch, plum)
        _box(img, cx - .07, horizon + ch - .012, cx + .06, horizon + ch, plum)
        _box(img, cx - .065, horizon + ch - .09, cx - .062, horizon + ch - .012, plum)
    # pier and ship
    _box(img, .60, horizon - .035, .98, horizon - .02, plum)
    _box(img, .74, horizon - .02, .94, horizon + .03, plum)                         # hull
    for mx_, mh in ((.79, .23), (.88, .19)):
        _box(img, mx_, horizon + .03, mx_ + .005, horizon + .03 + mh, plum)
        _box(img, mx_ - .035, horizon + .03 + mh * .55, mx_ + .04, horizon + .03 + mh * .58, plum)
    # a round airship over the hills
    ax, ay, arx, ary = .30, .84, .09, .045
    inside = (((xs - ax) / arx) ** 2 + ((ys - ay) / ary) ** 2) < 1
    img[..., :3] = np.where(inside[..., None], np.array((0.22, 0.11, 0.16)), img[..., :3])
    _box(img, ax - .025, ay - ary - .02, ax + .025, ay - ary - .004, plum)          # gondola
    _box(img, ax + arx - .01, ay - .02, ax + arx + .02, ay + .02, plum)             # tail fin
    return np.clip(img, 0, 1)


def emerald_chart(w=2048, h=900, seed=11):
    """The one big market screen of Kevin's reference picture (Dec 23): a deep green-black ground with a faint grid, a long
    run of bright green candles climbing with pullbacks, a soft lime moving-average line through them and a row of
    volume bars along the bottom. Original, drawn from rectangles."""
    r = _rng(seed); img = np.zeros((h, w, 4)); img[..., 3] = 1
    ys = np.linspace(0, 1, h)[:, None]
    img[..., 0] = .010 + .012 * ys; img[..., 1] = .10 + .12 * ys; img[..., 2] = .045 + .05 * ys
    for k in range(1, 8): _box(img, 0, k / 8 - .0015, 1, k / 8 + .0015, (0.20, 0.55, 0.30), .30)     # grid
    for k in range(1, 16): _box(img, k / 16 - .0008, 0, k / 16 + .0008, 1, (0.20, 0.55, 0.30), .22)
    n = 50; price = .28; closes = []
    for i in range(n):
        drift = .008 + .022 * math.sin(i / 6.0)
        o = price; price = min(.86, max(.22, price + drift + r.normal(0, .045))); c = price; closes.append(c)
        lo, hi = min(o, c) - abs(r.normal(0, .02)), max(o, c) + abs(r.normal(0, .02))
        x = .03 + i * .94 / n; bw = .94 / n * .62; up = c >= o
        col = (0.75, 1.0, 0.80) if up else (0.02, 0.30, 0.12)
        _box(img, x + bw / 2 - .0012, lo, x + bw / 2 + .0012, hi, col, .95)
        _box(img, x, min(o, c), x + bw, max(o, c) + .006, col, 1.0)
        _box(img, x, .02, x + bw, .02 + abs(r.normal(.06, .03)), (0.45, 0.95, 0.55), .85)          # volume
    ma = np.convolve(closes, np.ones(6) / 6, mode="same")
    for i in range(3, n - 3):
        x0 = .03 + i * .94 / n; x1 = x0 + .94 / n
        y0, y1 = ma[i], ma[i + 1] if i + 1 < n else ma[i]
        for t in np.linspace(0, 1, 8):
            yy = y0 + (y1 - y0) * t; xx = x0 + (x1 - x0) * t
            _box(img, xx - .002, yy - .004, xx + .002, yy + .004, (1.0, 0.95, 0.30), .95)
    return np.clip(img, 0, 1)


def emerald_backdrop(w=1024, h=512):
    """The big screen's ground behind the live chart: deep emerald, a faint grid, darker toward the edges."""
    img = np.zeros((h, w, 4)); img[..., 3] = 1
    ys = np.linspace(-1, 1, h)[:, None]; xs = np.linspace(-1, 1, w)[None, :]
    v = 1 - .35 * (xs ** 2) - .25 * (ys ** 2)
    img[..., 0] = .006 * v; img[..., 1] = .085 * v; img[..., 2] = .040 * v
    for k in range(1, 10): _box(img, 0, k / 10 - .0012, 1, k / 10 + .0012, (0.10, 0.40, 0.20), .25)
    for k in range(1, 20): _box(img, k / 20 - .0007, 0, k / 20 + .0007, 1, (0.10, 0.40, 0.20), .18)
    return np.clip(img, 0, 1)
