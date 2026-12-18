"""Hand-painted style textures for the GoldCandle newsroom, generated in Blender's own Python (numpy).

The look we want is WoW's goblin districts: painted wood planks, riveted iron plates, worn brass and big
flagstones, with the light painted into the colour (lit top edges, dark seams) rather than shiny CG
reflections. Everything here is drawn from random noise with a fixed seed, so it is original work, costs
nothing, needs no download and renders the same every time. No game asset is used or copied.
"""
import bpy
import numpy as np

SIZE = 1024


# ------------------------------------------------------------------ noise
def _up(a, n):
    """Bilinear, wrap-around upscale of a small grid to n x n (tileable)."""
    g = a.shape[0]
    t = np.arange(n) * g / n
    i0 = np.floor(t).astype(int) % g; i1 = (i0 + 1) % g; f = t - np.floor(t)
    f = f * f * (3 - 2 * f)
    rows = a[i0] * (1 - f)[:, None] + a[i1] * f[:, None]
    return rows[:, i0] * (1 - f)[None, :] + rows[:, i1] * f[None, :]


def fbm(n, seed, base=4, octaves=5):
    """Tileable fractal noise in 0..1."""
    rng = np.random.default_rng(seed); out = np.zeros((n, n)); amp, tot = 1.0, 0.0
    for o in range(octaves):
        g = base * 2 ** o
        out += _up(rng.random((g, g)), n) * amp; tot += amp; amp *= .5
    return out / tot


def _stretch(a, k):
    """Stretch noise along y by k (sample fewer rows), keeping it tileable."""
    n = a.shape[0]
    rows = (np.arange(n) // k) % n
    return a[rows]


def _clamp(a): return np.clip(a, 0, 1)


def _rgb(c, shade):
    return np.stack([_clamp(shade * c[0]), _clamp(shade * c[1]), _clamp(shade * c[2])], -1)


def _poster(a, steps):
    """Soft posterise: painted textures have a few clear value steps, not smooth photo gradients."""
    q = np.round(a * steps) / steps
    return a * .45 + q * .55


# ------------------------------------------------------------------ textures
def wood_planks(seed=11, tint=(.42, .24, .12), plank_px=128):
    n = SIZE; rng = np.random.default_rng(seed)
    x = np.arange(n)[None, :].repeat(n, 0); y = np.arange(n)[:, None].repeat(n, 1)
    plank = x // plank_px; px = (x % plank_px) / plank_px
    # each plank: own value, own grain offset; boards are cut at staggered heights
    pv = rng.uniform(.78, 1.12, n // plank_px + 1)
    cut = rng.integers(0, n, n // plank_px + 1)
    grain_noise = _stretch(fbm(n, seed + 1, 8, 4), 6)
    warp = fbm(n, seed + 2, 4, 3)
    grain = np.sin((px * 9 + plank * 3.7 + warp * 6 + grain_noise * 2.5) * np.pi)
    grain = (grain * .5 + .5) ** 3
    v = pv[plank] * (.86 + .14 * _poster(fbm(n, seed + 3, 6, 4), 4)) - grain * .16
    # painted light: lit left edge of each board, dark seam on the right, darker board ends
    v += np.where(px < .045, .22, 0) - np.where(px > .955, .45, 0)
    end = np.abs(((y - cut[plank]) % n) - 0)
    v -= np.where(end < 5, .42, 0); v += np.where((end >= 5) & (end < 10), .12, 0)
    # a few knots
    for _ in range(9):
        cx, cy, r = rng.integers(0, n), rng.integers(0, n), rng.integers(9, 18)
        d = np.sqrt(((x - cx + n // 2) % n - n // 2) ** 2 + (((y - cy + n // 2) % n - n // 2) / 1.6) ** 2)
        v -= np.where(d < r, .28, 0) * (1 - d / r).clip(0, 1) + np.where((d >= r) & (d < r + 4), .08, 0)
    return _rgb(tint, _poster(_clamp(v / 1.25), 6) * 1.25)


def iron_plates(seed=21, tint=(.20, .22, .25), plate_px=256):
    n = SIZE; rng = np.random.default_rng(seed)
    x = np.arange(n)[None, :].repeat(n, 0); y = np.arange(n)[:, None].repeat(n, 1)
    px, py = x % plate_px, y % plate_px
    pv = rng.uniform(.82, 1.08, ((n // plate_px) + 1, (n // plate_px) + 1))[y // plate_px, x // plate_px]
    v = pv * (.8 + .25 * _poster(fbm(n, seed, 4, 5), 4))
    # painted bevel: lit top and left edges, shadowed bottom and right, dark seam between plates
    e = 10
    v += np.where(py < e, .30, 0) + np.where(px < e, .14, 0)
    v -= np.where(py > plate_px - e, .30, 0) + np.where(px > plate_px - e, .18, 0)
    v -= np.where((py < 3) | (px < 3), .55, 0)
    # worn, brighter metal on the edges (where hands and boots would rub)
    wear = fbm(n, seed + 5, 16, 3)
    edge = np.minimum(np.minimum(px, plate_px - px), np.minimum(py, plate_px - py))
    v += np.where((edge < 22) & (wear > .58), .22, 0)
    # rivets along the plate edges: dark ring, painted highlight on top
    rv = np.zeros((n, n))
    for gy in range(0, n, plate_px):
        for gx in range(0, n, plate_px):
            for k in range(4):
                for (cx, cy) in ((gx + 24 + k * 69, gy + 22), (gx + 24 + k * 69, gy + plate_px - 22)):
                    d2 = (x - cx) ** 2 + (y - cy) ** 2
                    rv = np.where(d2 < 64, .35 - (y - cy) * .04, rv)
                    rv = np.where((d2 >= 64) & (d2 < 110), -.4, rv)
    v += rv
    # a little warm rust in the seams
    rust = _clamp((fbm(n, seed + 9, 8, 4) - .62) * 4) * (edge < 30)
    rgb = _rgb(tint, _clamp(v))
    rgb = rgb * (1 - rust[..., None] * .6) + np.array([.34, .14, .05]) * rust[..., None] * .6
    return rgb


def brass(seed=31, tint=(.80, .52, .16)):
    n = SIZE
    y = np.arange(n)[:, None].repeat(n, 1)
    bands = np.sin(y / n * np.pi * 6 + fbm(n, seed, 3, 3) * 4) * .5 + .5
    v = .78 + .22 * _poster(bands, 3) - .3 * _clamp((fbm(n, seed + 1, 8, 4) - .55) * 3)
    v += .25 * _clamp((_stretch(fbm(n, seed + 2, 16, 2), 3) - .7) * 5)  # painted glints
    rgb = _rgb(tint, _clamp(v))
    tarnish = _clamp((fbm(n, seed + 3, 6, 4) - .6) * 3)[..., None]
    return rgb * (1 - tarnish * .3) + np.array([.18, .20, .10]) * tarnish * .3


def flagstones(seed=41, tint=(.30, .28, .26), cells=26):
    """Big irregular stones, dark mortar, lit upper bevel: the Undermine / Orgrimmar street floor."""
    n = 512; rng = np.random.default_rng(seed)
    pts = rng.random((cells, 2)) * n
    pts = np.concatenate([pts + np.array([dx, dy]) * n for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
    ys, xs = np.mgrid[0:n, 0:n]
    d = np.sqrt((xs[..., None] - pts[:, 0]) ** 2 + (ys[..., None] - pts[:, 1]) ** 2)
    idx = np.argsort(d, -1)[..., :2]
    d1 = np.take_along_axis(d, idx[..., :1], -1)[..., 0]; d2 = np.take_along_axis(d, idx[..., 1:2], -1)[..., 0]
    edge = d2 - d1
    cid = idx[..., 0] % cells
    cv = rng.uniform(.78, 1.15, cells)[cid]
    hue = rng.uniform(-.012, .012, (cells, 3))[cid]
    v = cv * (.84 + .2 * _poster(fbm(n, seed, 6, 4), 4))
    # lit bevel on the stone side facing up (smaller y), shadow on the other
    toward = (ys - pts[idx[..., 0], 1])
    v += np.where((edge < 14) & (toward < 0), .2, 0) - np.where((edge < 14) & (toward >= 0), .22, 0)
    v = np.where(edge < 4, .16, v)
    rgb = _rgb(tint, _clamp(v)) + hue * (edge >= 4)[..., None]
    rgb = _clamp(rgb)
    big = np.zeros((SIZE, SIZE, 3))
    for c in range(3): big[..., c] = _up(rgb[..., c], SIZE)
    return big


def screen_glass():
    """Dark CRT-ish glass for the monitor panels: faint scanlines and a vignette."""
    n = 512
    ys, xs = np.mgrid[0:n, 0:n] / n
    vig = 1 - .55 * (((xs - .5) * 2) ** 2 + ((ys - .5) * 2) ** 2) ** 1.4
    scan = .9 + .1 * (np.arange(n)[:, None] % 4 < 2)
    v = _clamp(vig) * scan
    return np.stack([.010 * v + .002, .030 * v + .004, .066 * v + .008], -1)


# ------------------------------------------------------------------ Blender glue
def image(name, rgb):
    img = bpy.data.images.get(name)
    if img: return img
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False)
    rgba = np.concatenate([rgb[::-1], np.ones((h, w, 1))], -1).astype(np.float32)  # Blender rows go bottom-up
    img.pixels.foreach_set(rgba.ravel())
    img.pack()  # stored inside the .blend, so render shards and episodes see the same texture
    return img


_GEN = {
    "GC painted wood": lambda: wood_planks(),
    "GC painted dark wood": lambda: wood_planks(17, (.20, .11, .06), 96),
    "GC painted iron": lambda: iron_plates(),
    "GC painted brass": lambda: brass(),
    "GC painted flagstones": lambda: flagstones(),
}


def material(name, tex, scale=1.0, rough=.8, metal=0.0, bump=.25, tint=None):
    """Matte painted material with box-projected texture (works on the set's UV-less cubes)."""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links
    b = N.get("Principled BSDF")
    # world-space position: the set's cubes carry unapplied scale, so object coordinates would stretch the paint
    tc = N.new("ShaderNodeNewGeometry"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale,) * 3
    it = N.new("ShaderNodeTexImage"); it.image = image(tex, _GEN[tex]()); it.projection = "BOX"; it.projection_blend = .15
    L.new(tc.outputs["Position"], mp.inputs["Vector"]); L.new(mp.outputs["Vector"], it.inputs["Vector"])
    col = it.outputs["Color"]
    if tint:
        mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1.0
        L.new(col, mx.inputs[6]); mx.inputs[7].default_value = (*tint, 1); col = mx.outputs[2]
    L.new(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = .3
    if bump:
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = .01
        L.new(it.outputs["Color"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (.3, .25, .2, 1)
    return m
