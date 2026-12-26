"""Price Alert and Faction Gap title cards (media/ROADMAP.md G5): the Gold News card's own Grix and room, relit, with a bell and
a pair of scales modelled in cover_props.py. No game art, no emblems, no paid tools. Needs bpy (props), numpy, scipy, Pillow.

  python studio3d/cover_props.py bell work/bell.png 860 && python studio3d/cover_props.py scales work/scales.png 800
  python studio3d/cover_cards.py media/title-art work    # writes work/price-alert.png and work/faction-gap.png"""
import sys, numpy as np
from PIL import Image, ImageFilter, ImageOps, ImageDraw
from scipy import ndimage as nd
art, here = sys.argv[1], sys.argv[2]
W, H = 1080, 1920
base = np.asarray(Image.open(f"{art}/gold-news.png").convert("RGB")).astype(float) / 255
yy, xx = np.mgrid[0:H, 0:W].astype(float)

def no_arrow(a):
    """The green chart line off the dark screen: that patch is filled from the screen around it. His skin and cloth stay
    (their light has red in it, the line's doesn't)."""
    r, g, b = a[..., 0], a[..., 1], a[..., 2]; area = (xx > 575) & (yy > 760) & (yy < 1230)
    m = (g > 1.3 * r + .01) & (g > 1.35 * b) & area
    m = nd.binary_dilation(nd.binary_fill_holes(nd.binary_opening(m, iterations=1)), iterations=7)
    room = area & ~m & (a.max(-1) < .22); w = nd.gaussian_filter(room.astype(float), 26) + 1e-6
    fill = np.stack([nd.gaussian_filter(a[..., i] * room, 26) / w for i in range(3)], -1); lum = fill.mean(-1, keepdims=True) * np.array([1.25, .95, .7])
    keep = nd.gaussian_filter(m.astype(float), 3)[..., None]; return a * (1 - keep) + lum * keep

def no_coins(a, x0, x1, src):
    """The two or three coin stacks at one side off the desk (the prop stands there): bare desk copied from beside them."""
    out = a.copy(); w = x1 - x0; y0 = 1612; patch = a[y0:, src:src + w]
    k = np.ones((H - y0, w)); e = 34; ramp = np.clip(np.arange(w) / e, 0, 1); k *= ramp if x0 > 0 else 1; k *= ramp[::-1] if x1 < W else 1; k *= np.clip(np.arange(H - y0) / 14, 0, 1)[:, None]
    out[y0:, x0:x1] = a[y0:, x0:x1] * (1 - k[..., None]) + patch * k[..., None]; return out

def light(a, x, y, rad, col, k):
    f = np.exp(-(((xx - x) ** 2 + (yy - y) ** 2) / (2 * rad ** 2)))[..., None] * k; c = np.array(col)
    lum = a.mean(-1, keepdims=True); return a * (1 - .45 * f) + (a * .35 + lum * .9) * c * f + .025 * c * f

def put(im, prop, x, bottom, h, shadow=.75):
    p = Image.open(prop); p = p.crop(p.getbbox()); p = p.resize((round(p.width * h / p.height), h), Image.LANCZOS)
    x = W - p.width - 10 if x is None else x; y = bottom - h; s = Image.new("L", im.size, 0); d = ImageDraw.Draw(s)
    d.ellipse((x + p.width * .08, bottom - h * .09, x + p.width * .92, bottom + h * .035), fill=int(255 * shadow)); s = s.filter(ImageFilter.GaussianBlur(16))
    c = Image.new("L", im.size, 0); c.paste(p.getchannel("A"), (x + 14, y + 14)); c = c.filter(ImageFilter.GaussianBlur(18)).point(lambda v: v * .55)
    for q in (s, c): im.paste((8, 4, 2), (0, 0), q)
    im.paste(p, (x, y), p); return (x, y, p.width, h)

def finish(im, name):
    fade = np.interp(np.arange(H), [1600, 1800], [255, 40]); m = Image.fromarray(np.repeat(fade[:, None], W, 1).astype('uint8'))   # below the cover's edge
    im = Image.composite(im, Image.new('RGB', im.size, (6, 4, 3)), m)
    im.save(f"{here}/{name}.png", optimize=True)
toim = lambda a: Image.fromarray((np.clip(a, 0, 1) * 255).round().astype("uint8"))
clean = no_arrow(base)

Z, TOP = .8, 640
def back(a):
    """A step back from the desk: title_frame.py drops a card 480 px, which leaves his desk (and anything on it) below the
    picture. The room is made wider by carrying its own edges on (rails, planks and desk all run sideways)."""
    w, h = round(W * Z), round(H * Z); im = np.asarray(toim(a).resize((w, h), Image.LANCZOS)).astype(float) / 255
    y0 = round(TOP - TOP * Z); x0 = (W - w) // 2; out = np.zeros((H, W, 3))
    src = np.clip(np.arange(H) - y0, 0, h - 1); wide = np.empty((h, W, 3)); wide[:, x0:x0 + w] = im
    for lo, hi, edge in ((0, x0, im[:, :5].mean(1)), (x0 + w, W, im[:, -5:].mean(1))): wide[:, lo:hi] = nd.gaussian_filter1d(edge, 1.2, axis=0)[:, None]
    out[:] = wide[src]; n = H - (y0 + h)                      # and the desk's front edge runs on below
    if n > 0: out[y0 + h:] = wide[-n:][::-1] * np.linspace(1, .55, n)[:, None, None]
    return out
face = np.exp(-(((xx - 556) / 195) ** 2 + ((yy - 815) / 265) ** 2) ** 2)[..., None]   # his face keeps its own colour
def lit(a, spots, f):
    b = a
    for s in spots: b = light(b, *s)
    return b * (1 - .8 * f) + a * .8 * f

a = back(no_coins(clean[:, ::-1], 40, 364, 362))    # Price Alert: he leans the other way, the bell at his empty side
a = lit(a, [(170, 960, 260, (1.5, .16, .08), .85), (40, 1400, 300, (1.3, .14, .07), .5), (1080, 850, 200, (1.3, .2, .08), .4)], face[:, ::-1])
im = toim(a); box = put(im, f"{here}/bell.png", 14, 1560, 690)
g = np.asarray(im).astype(float) / 255; lx, ly = box[0] + box[2] / 2, box[1] + 62
lamp = np.clip(1.6 - (((xx - lx) / 62) ** 2 + ((yy - ly) / 62) ** 2), 0, 1)[..., None]   # the signal lamp itself, a deep red
g = g * (1 - lamp) + g * np.array([1, .3, .22]) * lamp
glow = np.exp(-(((xx - lx) ** 2 + (yy - ly) ** 2) ** .5) / 120)[..., None] * np.array([1, .1, .04]) * .6
finish(toim(1 - (1 - g) * (1 - np.clip(glow, 0, .9))), "price-alert")

a = back(no_coins(clean, 712, 1000, 400))           # Faction Gap: red light on one side, blue on the other, the scales between
a = lit(a, [(0, 1050, 280, (1.45, .15, .08), .9), (1080, 980, 320, (.16, .42, 1.6), 1.05)], face)
im = toim(a); put(im, f"{here}/scales.png", None, 1575, 610); finish(im, "faction-gap")
