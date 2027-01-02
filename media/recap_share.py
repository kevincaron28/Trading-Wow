"""The share picture of each GoldCandle recap page on kcaron.top (media/ROADMAP.md, "a picture per recap for shared links").

A link to a recap page shows one general picture today. This draws one per recap, 1200 x 630 (the size link previews use), in
English and in French: the recap's date, its auction house, the GoldCandle 100 and the item that rose and the item that fell the most.

  python media/recap_share.py <data dir> --house 113 --kind weekly --key 2026-12-22 --out recap-share [--r2] [--missing]

<data dir> has the R2 layout (meta.json, items.json, recap/<house>/<kind>-<key>.json), as the Post recap workflow downloads it.
--r2 uploads each picture to https://data.kcaron.top/recap/<house>/share/<kind>-<key>-<lang>.jpg, where the kcaron.top build
looks for it. --missing (with --r2) also draws the weekly and monthly recaps, listed in list.json, that have no picture there yet.

Rule 1 of AI_HANDOFF.md holds: every name and figure is copied from the recap file the page is built from, with the page's own
rounding (kcaron site/recaps.mjs pct and money), so the picture and the page never disagree. A row whose change does not follow from
its two prices is left out, and a recap with nothing sound to show gets no picture (the page then keeps the general one).

Switch: GOLDCANDLE_RECAP_SHARE, on unless set to off (then nothing is drawn or uploaded).
"""
from __future__ import annotations
import argparse, datetime as dt, json, math, os, pathlib, re, sys, urllib.error, urllib.request
from decimal import ROUND_HALF_UP, Decimal

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

W, H = 1200, 630
LANGS = ("en", "fr")
REGION = "US"                # the recaps of the other regions have no pages (kcaron worker/routes.mjs recapHouses)
BASE = "https://data.kcaron.top/"
MAX_BYTES = 290_000          # WhatsApp drops a preview picture over about 300 KB
MAX_MISSING = 30             # older recaps drawn in one run
NBSP = "\u00a0"
REALMS = {"pvp": ("PvP", "JcJ"), "b": ("Normal", "Normal"), "c": ("RP", "JdR"), "d": ("RP-PvP", "JdR-JcJ")}   # collector/discord-recap.ts
FACTIONS = {"alliance": ("Alliance", "Alliance"), "horde": ("Horde", "Horde"), "blackwater": ("Blackwater", "Bourbe-Noire")}
MONTHS = {"en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"),
          "fr": ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")}
WORDS = {
    "en": dict(daily="DAILY RECAP", weekly="WEEKLY RECAP", monthly="MONTHLY RECAP", to="Week to ", up="ROSE THE MOST", down="FELL THE MOST",
               game="WoW Forever auction house"),
    "fr": dict(daily="RÉSUMÉ QUOTIDIEN", weekly="RÉSUMÉ HEBDO", monthly="RÉSUMÉ MENSUEL", to="Semaine au ", up="PLUS FORTE HAUSSE", down="PLUS FORTE BAISSE",
               game="Hôtel des ventes de WoW Forever"),
}


def on(env=None) -> bool:
    return str((env if env is not None else os.environ).get("GOLDCANDLE_RECAP_SHARE", "on") or "on").strip().lower() not in ("off", "0", "false", "no")


# ---------------------------------------------------------------- words and figures, as the page prints them
def _fixed(x, digits):
    """JavaScript's toFixed on a positive number (a half goes up)."""
    return str(Decimal(x).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


def _group(n, lang):
    return f"{int(math.floor(n + 0.5)):,}".replace(",", NBSP if lang == "fr" else ",")


def pct(x, lang):
    n = _fixed(abs(x), 0 if abs(x) >= 10 else 1)
    sign = "+" if x > 0 else "−" if x < 0 else ""
    return sign + (n.replace(".", ",") + NBSP + "%" if lang == "fr" else n + "%")


def money(copper, lang):
    def short(n, digits):
        t = _fixed(n, digits)
        t = t.rstrip("0").rstrip(".") if "." in t else t
        return t.replace(".", ",") if lang == "fr" else t
    if copper >= 1_000_000: return _group(copper / 10_000, lang) + "g"
    if copper >= 10_000: return short(copper / 10_000, 2) + "g"
    if copper >= 100: return short(copper / 100, 1) + "s"
    return f"{int(math.floor(copper + 0.5))}c"


def day_text(seconds, lang):
    t = dt.datetime.fromtimestamp(seconds, dt.timezone.utc); month = MONTHS[lang][t.month - 1]
    return f"{month} {t.day}, {t.year}" if lang == "en" else f"{'1er' if t.day == 1 else t.day} {month} {t.year}"


def when(recap, lang):
    """The recap's date in the page's words: "December 15, 2026", "Week to December 22, 2026", "November 2026"."""
    if recap["kind"] == "monthly":
        y, m = recap["key"].split("-")[:2]; name = MONTHS[lang][int(m) - 1]
        return f"{name[:1].upper()}{name[1:]} {y}"
    return (WORDS[lang]["to"] if recap["kind"] == "weekly" else "") + day_text(recap["end"], lang)


# ---------------------------------------------------------------- what goes on the picture
def _num(x): return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _sound(before, after, change):
    """The change is the one its two figures give (half a point of room for the collector's own rounding)."""
    return _num(before) and _num(after) and _num(change) and before > 0 and after > 0 and abs((after / before - 1) * 100 - change) <= 0.5


def mover(rows, items, sign, lang):
    """The first row of the page's table (the biggest move) when it is sound, as {name, icon, change, before, after}."""
    row = (rows or [None])[0]
    if not isinstance(row, list) or len(row) < 4 or not _sound(*row[1:4]) or row[3] * sign <= 0: return None
    item = items.get(str(row[0]))
    if not isinstance(item, list) or not item: return None
    name = (item[1] if lang == "fr" and len(item) > 1 and item[1] else item[0]) or ""
    if not name: return None
    return dict(name=str(name), icon=item[5] if len(item) > 5 else None, before=row[1], after=row[2], change=row[3])


def facts(recap, items, meta, house, lang):
    """Everything the picture says, or None when the recap has nothing sound to show."""
    info = next((h for h in (meta or {}).get("houses") or [] if h.get("id") == house), None)
    if not info or info.get("realm") not in REALMS or info.get("faction") not in FACTIONS: return None
    k = LANGS.index(lang); w = WORDS[lang]
    index = next((x for x in recap.get("indexes") or [] if isinstance(x, list) and len(x) >= 4 and x[0] == "gl100" and _sound(*x[1:4])), None)
    up, down = mover(recap.get("risers"), items, 1, lang), mover(recap.get("fallers"), items, -1, lang)
    if not up and not down: return None
    return dict(kind=recap["kind"], lang=lang, tag=w[recap["kind"]], date=when(recap, lang),
                house=f"{REALMS[info['realm']][k]} {FACTIONS[info['faction']][k]}, {REGION}", up=up, down=down,
                index=index and dict(before=index[1], after=index[2], change=index[3]))


# ---------------------------------------------------------------- the picture
def _room(f):
    """Grix's newsroom portrait (media/thumb-art) on the right, fading into the show's navy on the left."""
    from PIL import Image
    import numpy as np
    import goblin_kit as kit
    falling = f["index"] and f["index"]["change"] <= -0.5
    art = Image.open(HERE / "thumb-art" / f"{'daily' if f['kind'] == 'daily' else 'weekly'}-{'down' if falling else 'up'}.jpg").convert("RGB")
    art = art.resize((540, 960), Image.LANCZOS).crop((0, 318, 540, 318 + H))
    base = Image.fromarray(np.clip(kit._navy(W, H, 5), 0, 255).astype(np.uint8), "RGB")
    x0 = W - 540 + 56   # his ear may leave the picture, his face never stands under a plate
    ramp = np.clip((np.arange(540) - 40) / 150, 0, 1) ** 1.2 * 255
    mask = Image.fromarray(np.repeat(ramp[None, :], H, 0).astype(np.uint8), "L")
    base.paste(art, (x0, 0), mask)
    return base


def _plate(im, f, m, y, word, col):
    """One brass plate: icon, label, full item name, its two prices, and the move as the big figure."""
    from PIL import Image, ImageDraw
    import broadcast_v2 as v2, goblin_kit as kit, item_info
    x, w, h = 40, 790, 176
    im.paste(kit.plate(w, h), (x, y), kit.plate(w, h))
    d = ImageDraw.Draw(im)
    big = kit.display(92); text = pct(m["change"], f["lang"])
    while d.textlength(text, font=big) > 270: big = kit.display(big.size - 4)
    right = x + w - 34; d.text((right, y + h / 2 + 2), text, font=big, fill=col, anchor="rm")
    room = right - d.textlength(text, font=big) - 24
    tx = x + 32
    pic = item_info.icon(m["icon"], 96) if m["icon"] else None
    if pic is not None:
        iy = y + (h - 96) // 2
        d.rounded_rectangle((tx - 3, iy - 3, tx + 98, iy + 98), radius=9, fill=v2.INK, outline=v2.GOLD, width=3)
        mask = Image.new("L", (96, 96), 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, 95, 95), radius=7, fill=255)
        im.paste(pic, (tx, iy), mask); d = ImageDraw.Draw(im); tx += 96 + 22
    width = room - tx
    # The full name: one line, else two even lines, and smaller before it is ever cut.
    nf = v2.fit(d, m["name"], 40, width, "ExtraBold", 32); lines = [m["name"]]
    if d.textlength(m["name"], font=nf) > width:
        for size in range(31, 19, -1):
            nf = v2.font(size, "ExtraBold"); lines = v2.balanced_two(d, m["name"].split(), nf)
            if all(d.textlength(t, font=nf) <= width for t in lines): break
    two = len(lines) == 2; ny = y + (54 if not two else 44)
    d.text((tx, y + (24 if not two else 17)), word, font=v2.fit(d, word, 25 if not two else 23, width, "Black", 18), fill=col)
    for t in lines: d.text((tx, ny), t, font=nf, fill=v2.WHITE); ny += int(nf.size * 1.12)
    price = f"{money(m['before'], f['lang'])} → {money(m['after'], f['lang'])}"
    d.text((tx, y + h - (27 if not two else 21)), price, font=v2.fit(d, price, 33 if not two else 31, width, "Bold", 24), fill=(206, 216, 230), anchor="ls")


def draw(f, out):
    """Draws facts() to `out` as a JPEG under MAX_BYTES."""
    import io
    from PIL import ImageDraw
    import broadcast_v2 as v2, goblin_kit as kit
    im = _room(f); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 7), fill=kit.BRASS)
    v2.logo(d, 42, 30, 0.8)
    d.text((96, 64), "GOLDCANDLE", font=kit.display(42), fill=v2.GOLD, anchor="lm")
    x = 96 + d.textlength("GOLDCANDLE", font=kit.display(42)) + 26
    kit.label_badge(d, int(x), 36, f["tag"], v2.GOLD, 30)
    date = kit.fit_display(d, f["date"], 54, 764, 36)
    d.text((42, 128), f["date"], font=date, fill=v2.WHITE, anchor="lm")
    where = f"{WORDS[f['lang']]['game']} • {f['house']}"
    d.text((42, 178), where, font=v2.fit(d, where, 29, 790, "SemiBold", 22), fill=(190, 203, 220), anchor="lm")
    rows = [(f["up"], WORDS[f["lang"]]["up"], v2.GREEN), (f["down"], WORDS[f["lang"]]["down"], v2.RED)]
    rows = [r for r in rows if r[0]]
    y = 206 if len(rows) == 2 else 280
    for m, word, col in rows: _plate(im, f, m, y, word, col); y += 182
    if f["index"]:
        d = ImageDraw.Draw(im); i = f["index"]; col = v2.GREEN if i["change"] > 0 else v2.RED if i["change"] < 0 else v2.GOLD
        dec = (lambda n: _fixed(n, 2).replace(".", ",")) if f["lang"] == "fr" else (lambda n: _fixed(n, 2))
        x = 42; yy = 600
        for t, font, fill in (("GoldCandle 100", v2.font(31, "ExtraBold"), v2.GOLD), (pct(i["change"], f["lang"]), v2.font(36, "Black"), col),
                              (f"{dec(i['before'])} → {dec(i['after'])}", v2.font(29, "SemiBold"), (206, 216, 230))):
            d.text((x, yy), t, font=font, fill=fill, anchor="lm"); x += d.textlength(t, font=font) + 22
    out = pathlib.Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    for q in (90, 84, 78, 70, 60):
        buf = io.BytesIO(); im.save(buf, "JPEG", quality=q, optimize=True)
        if buf.tell() <= MAX_BYTES: break
    out.write_bytes(buf.getvalue())
    return out


# ---------------------------------------------------------------- files and the upload
def r2_key(house, kind, key, lang): return f"recap/{house}/share/{kind}-{key}-{lang}.jpg"


def _fetch(rel):
    req = urllib.request.Request(f"{BASE}{rel}?t={int(dt.datetime.now().timestamp())}", headers={"User-Agent": "GoldCandleMedia/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r: return json.loads(r.read())


def _published(rel):
    """True when the picture is already on R2; False only on a clear "not there"."""
    req = urllib.request.Request(f"{BASE}{rel}?t={int(dt.datetime.now().timestamp())}", method="HEAD", headers={"User-Agent": "GoldCandleMedia/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20): return True
    except urllib.error.HTTPError as e:
        if e.code == 404: return False
        raise


def missing(house, fetch=_fetch, published=_published):
    """(kind, key) of the weekly and monthly recaps without a picture, newest first. Daily recaps have no page of their own
    (only the newest, which this run draws)."""
    doc = fetch(f"recap/{house}/list.json"); out = []
    for kind in ("weekly", "monthly"):
        for row in doc.get(kind) or []:
            key = str(row[0])
            if re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", key) and not all(published(r2_key(house, kind, key, lang)) for lang in LANGS): out.append((kind, key))
    return out[:MAX_MISSING]


def upload(path, key, env=None):
    from instagram import r2_link
    req = urllib.request.Request(r2_link("PUT", key, env or os.environ, seconds=600), data=pathlib.Path(path).read_bytes(), method="PUT",
                                 headers={"Content-Type": "image/jpeg", "Cache-Control": "public, max-age=86400"})
    with urllib.request.urlopen(req, timeout=30) as r:
        if r.status not in (200, 201): raise RuntimeError(f"R2 refused {key} ({r.status})")


def make(recap, items, meta, house, out, r2=False, put=upload):
    """Both languages of one recap; returns the files drawn."""
    done = []
    for lang in LANGS:
        f = facts(recap, items, meta, house, lang)
        if not f: print(f"{recap.get('kind')} {recap.get('key')}: nothing sound to show, no picture"); return done
        file = draw(f, pathlib.Path(out) / f"{recap['kind']}-{recap['key']}-{lang}.jpg"); done.append(file)
        if r2: put(file, r2_key(house, recap["kind"], recap["key"], lang))
        print(("uploaded " if r2 else "drawn ") + file.name, file.stat().st_size, "bytes")
    return done


def main(argv=None):
    p = argparse.ArgumentParser(); p.add_argument("data", type=pathlib.Path); p.add_argument("--house", type=int, default=113)
    p.add_argument("--kind", choices=("daily", "weekly", "monthly"), required=True); p.add_argument("--key", required=True)
    p.add_argument("--out", type=pathlib.Path, default=pathlib.Path("recap-share")); p.add_argument("--r2", action="store_true"); p.add_argument("--missing", action="store_true")
    a = p.parse_args(argv)
    if not on(): print("GOLDCANDLE_RECAP_SHARE is off: no share pictures"); return 0
    if not re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", a.key): p.error("bad key")
    read = lambda rel: json.loads((a.data / rel).read_text(encoding="utf-8"))
    items, meta = read("items.json"), read("meta.json")
    r2 = a.r2 and all(os.environ.get(k) for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"))
    if a.r2 and not r2: print("R2 is not configured: drawn, not uploaded")
    make(read(f"recap/{a.house}/{a.kind}-{a.key}.json"), items, meta, a.house, a.out, r2)
    if r2 and a.missing:
        for kind, key in missing(a.house):
            if (kind, key) == (a.kind, a.key): continue
            try: make(_fetch(f"recap/{a.house}/{kind}-{key}.json"), items, meta, a.house, a.out, r2)
            except Exception as e: print(f"{kind} {key}: no picture ({type(e).__name__}: {e})")   # the others still get theirs
    return 0


if __name__ == "__main__": sys.exit(main())
