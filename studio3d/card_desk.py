"""The desk under a card (media/ROADMAP.md P28, "the lower third of the frame is empty while a card is up"; Kevin, Jan 2, 2027:
"do the show"): while a chart card is on, the frame under the market wire was only a dark blur. Now the front of Grix's desk
stands there, with the props of that show: coins, the raid's potions, the news scroll, the alert bell, the weekly ledger.

It is the same painted set as the covers (media/thumb-art, rendered once by thumb_art.py from his own 3D newsroom), so it costs
no render time. It is kept dim and has no words on it: the apps write their own text and buttons over this part of the frame
(from y 1450, broadcast_v2), and the card stays the brightest thing on screen. The candlelight on it breathes very slowly.

Where it sits: from y 1600, fading in over 90 px, to the bottom; the "Next" tag (y 1398 to 1444) and the captions stay clear of it.
Switch: GOLDCANDLE_CARD_DESK=off. Any trouble draws nothing; it can never stop a show.
"""
from __future__ import annotations
import functools, math, os, pathlib, sys
import numpy as np
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "media"))
import broadcast_v2 as v2  # noqa: E402

ART = pathlib.Path(__file__).resolve().parent.parent / "media" / "thumb-art"
# one picture per show; the faction show and any other kind have the daily's coins
PICTURE = {"daily": "daily-down", "gap": "daily-down", "weekly": "weekly-down", "raid": "raid", "news": "news", "alert": "alert-down"}
TOP, FADE = 1600, 90         # his hands rest on the painted desk down to about y 1630: the fade leaves them out
DIM = 0.50                   # how much of the painting's light is kept
BRIGHTEST = 112              # the gold and the paper never get lighter than this, so the apps' white text over them still reads
BREATH, STEPS, PERIOD = 0.05, 20, 5.2


def on() -> bool:
    return os.environ.get("GOLDCANDLE_CARD_DESK", "on").strip().lower() not in ("off", "0", "false", "no")


@functools.lru_cache(maxsize=4)
def _desk(kind):
    """[the strip at each step of the candlelight], and its fade."""
    im = Image.open(ART / f"{PICTURE.get(kind, PICTURE['daily'])}.jpg").convert("RGB").resize((v2.W, v2.H), Image.LANCZOS)
    a = np.asarray(im.crop((0, TOP, v2.W, v2.H)), np.float32)
    x = np.linspace(-1, 1, v2.W)[None, :, None]; a = a * (1 - 0.35 * x ** 2)   # darker to the sides, as the live shot is
    knee = BRIGHTEST * .7; over = np.maximum(0, a * (DIM + BREATH) - knee); room = BRIGHTEST - knee
    a = (np.minimum(a * (DIM + BREATH), knee) + room * (1 - np.exp(-over / room))) / (DIM + BREATH)   # eased, so the coins keep their shine
    strips = [Image.fromarray(np.clip(a * (DIM + BREATH * (2 * k / (STEPS - 1) - 1)), 0, 255).astype(np.uint8), "RGB") for k in range(STEPS)]
    ramp = np.clip(np.arange(v2.H - TOP) / FADE, 0, 1); ramp = ramp * ramp * (3 - 2 * ramp)
    return strips, Image.fromarray(np.repeat((255 * ramp)[:, None], v2.W, 1).astype(np.uint8), "L")


def draw(im, kind, now) -> None:
    """The desk on a composed card frame, in place, at this second of the show. kind: the show's own kind (host)."""
    try:
        if not on(): return
        strips, fade = _desk(kind)
        glow = .5 + .35 * math.sin(2 * math.pi * now / PERIOD) + .15 * math.sin(2 * math.pi * now / (PERIOD * .37))
        im.paste(strips[round(glow * (STEPS - 1))], (0, TOP), fade)
    except Exception as e:  # noqa: BLE001 - a desk that fails is only left out
        print("DESK left out:", type(e).__name__, e, flush=True)
