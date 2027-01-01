"""Episode headlines: the YouTube title and the Grix thumbnail (Kevin, Dec 19: "do all 3": thumbnails and sharper titles).

One hook per episode, built only from its lead scene, feeds both, so the title and the picture never disagree. Rule 1 of
AI_HANDOFF.md holds: every number and name is copied from the verified scene, and a verb is only as strong as the number.

The picture is a painted-set portrait of Grix (media/thumb-art/<look>.jpg, rendered once by studio3d/thumb_art.py from his
own 3D model and newsroom, no live figures in it) with the headline drawn here, 1080x1920 (YouTube asks for 9:16 on Shorts).

Since Dec 23 the YouTube cover is the show's own title card instead (Kevin: "why is YouTube the only one without
different thumbnail for the different shows?"). YouTube took this portrait on every Short, so every show looked the
same there, while TikTok, Instagram and Facebook pick their cover at 0.5 s, which is the title card
(studio3d/title_frame.py, Kevin's art for each show). show3d.py compose saves that frame as title-frame.jpg next to the
video; when it is there, thumbnail.jpg is that picture, so YouTube shows the same cover as the other apps. A folder
without it (an older format) still gets the portrait. GOLDCANDLE_YT_THUMB=grix brings the portrait back everywhere.

  python media/thumbnail.py <folder with publication.json> [--out thumbnail.jpg]
"""
from __future__ import annotations
import argparse, datetime as dt, io, json, os, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
ART = HERE / "thumb-art"
RAID_MOVE = 5.0              # raid prices that move less are "little change", as Grix's call says (studio3d/show_verdicts.py RAID_MOVE)
BIG, HUGE = 30.0, 100.0      # percent: a big move, and more than double
TITLE_MAX = 100              # YouTube's limit
COVER = "title-frame.jpg"   # frame 0 of the video, saved by studio3d/show3d.py compose
MAX_BYTES = 2_000_000        # YouTube refuses a thumbnail over 2 MB
sys.path.insert(0, str(HERE))
import shows                 # noqa: E402  one name per show (media/shows.py)
SHOW = {k: v["name"] for k, v in shows.SHOWS.items()}


def pct(text):
    m = re.search(r"([+\-−]?\d+(?:\.\d+)?)\s*%", str(text or ""))
    return float(m.group(1).replace("−", "-")) if m else None


def verb(p):
    """As strong as the number and no stronger."""
    if p > HUGE: return "more than doubles"
    if p >= BIG: return "jumps"
    if p > 0: return "rises"
    return "plunges" if p <= -BIG else "drops"


def whole(p):
    # A half goes up, as Grix says it (spoken_money.round_pct): on Jan 1 the title said "down 8%" and he said "about 9 percent" for 8.5.
    return f"{int(abs(p) + 0.5)}%" if abs(p) >= 1 else f"{abs(p):.1f}%"


def signed(p):
    return ("+" if p > 0 else "−" if p < 0 else "") + whole(p)


def hook(ep):
    """headline (title text), kicker, big and name (picture text) and the art to use, from the episode's lead scene."""
    s, kind = ep["scenes"][0], ep["kind"]
    name, metric, label, p = str(s.get("title", "")), str(s.get("metric", "")), str(s.get("label", "")), pct(s.get("metric"))
    way = "down" if s.get("tone") == "down" else "up"
    why = f" {s['why']['clause']}" if s.get("why") else ""   # what else moved with it, only when shown (media/reason.py)
    if kind in ("daily", "weekly") and p:
        when = "this week" if kind == "weekly" else "in a day"
        move = f"{name} {verb(p)}" + ("" if p > HUGE else f" {whole(p)}") + f" {when}" + why
        return dict(headline=move, kicker=label + (" THIS WEEK" if kind == "weekly" else " TODAY"), big=signed(p), name=name, art=f"{kind}-{way}")
    if kind == "alert" and p:
        side = "above" if p > 0 else "below"
        return dict(headline=f"{name} is {whole(p)} {side} its 7-day average{why}", kicker="PRICE ALERT", big=signed(p), name=name,
                    note="VS 7-DAY AVERAGE", art=f"alert-{way}")
    if kind == "gap" and label.startswith("CHEAPER ON ") and p:
        side = label[len("CHEAPER ON "):]
        return dict(headline=f"{name} costs {whole(p)} less on {side.title()}", kicker="FACTION GAP", big=f"{whole(p)} LESS", name=name,
                    note=f"ON {side}", art="daily-up")
    if kind == "raid":
        if label == "RAID BILL":   # its gold (media/raid_bill.py, ROADMAP P30g)
            c, night = s["change"], s["night"]
            head = f"Raid night bill: {metric} for one of each, " + ("same as" if abs(c) < 1 else f"{'up' if c > 0 else 'down'} {whole(c)} since") + f" {night}"
            return dict(headline=head, kicker="TONIGHT'S RAID BILL" if not ep.get("raid_on") else "RAID BILL", big=metric, name="One of each: flasks & potions", art="raid")
        if label == "RAID PREP INDEX" and p and abs(p) >= 1:
            # Jan 1 (ROADMAP P30-4): Dec 29's title said "gets pricier" at +3.9 percent and Grix's call "Little change"
            lead = "Raid night prices hold steady" if abs(p) < RAID_MOVE else f"Raid night gets {'pricier' if p > 0 else 'cheaper'}"
            return dict(headline=f"{lead}: flasks and potions {'up' if p > 0 else 'down'} {whole(p)}",
                        kicker="RAID PREP PRICES", big=signed(p), name="Flasks, elixirs & potions", art="raid")
        return dict(headline="Raid night shopping list: today's flask and potion prices", kicker="RAID PREP", big="SHOPPING LIST",
                    name="Flasks, elixirs & potions", art="raid")
    if ep.get("player_news"):   # media/player_news.py: its own hook, said the way the title card has it
        return dict(headline=str(s.get("hook") or name).rstrip("."), kicker="PLAYER NEWS", big=metric, name=name, art="news")
    if kind == "news":
        n = int(metric) if metric.isdigit() and int(metric) >= 2 else None
        what = {"HOTFIXES": "hotfixes", "PATCH NOTES": "patch notes", "SERVER NEWS": "server news"}.get(label)
        # The post's own title, unless it only repeats the label and a date ("Hotfixes - December 18, 2026").
        plain = bool(what) and not re.sub(rf"{label}|updated?|january|february|march|april|may|june|july|august|september|october|november|december|[\d\W]",
                                          "", name, flags=re.I)
        second = str(ep["scenes"][1].get("title", "")) if n and len(ep["scenes"]) > 1 else ""
        if plain:
            head = f"Blizzard posts {n} WoW Forever changes" if n else f"Blizzard posts new WoW Forever {what}"
            if n and second and not second.endswith("…") and len(head) + len(second) <= 72: head += f": {second}"
        else:
            head = name.rstrip("…").strip()
        return dict(headline=head, kicker="BLIZZARD NEWS", big=f"{n} CHANGES" if n else (label if what else "JUST POSTED"),
                    name=(what or "").upper() if plain else name, art="news")
    return dict(headline=f"{name} {metric}".strip(), kicker=label, big=metric, name=name, art=f"daily-{way}")


def data_day(ep):
    """The day the numbers are from, in Eastern time, like the date in the video (show3d.header_date). The Dec 20 faction
    show said "Dec 20" in its title and DEC 19 on screen. An episode without a snapshot time keeps its key day."""
    snap = ep.get("snapshot")
    if isinstance(snap, (int, float)) and not isinstance(snap, bool) and snap > 0:
        from zoneinfo import ZoneInfo
        return dt.datetime.fromtimestamp(snap, ZoneInfo("America/New_York")).date()
    return dt.date.fromisoformat(ep["key"][:10])


def title(ep):
    """The show first, so a viewer sees which show it is (Kevin, Dec 21), then the payoff, then the game (what people
    search for) and the day: "Gold News | Death Lotus plunges 41% in a day | WoW Forever, Dec 19"."""
    day = data_day(ep); head = hook(ep)["headline"]
    head = head[:1].upper() + head[1:]
    show = shows.name(shows.kind_of(ep)) + " | "
    game = "" if "wow forever" in head.lower() else "WoW Forever"
    tails = ([f" | {game}, {day:%b} {day.day}", f" | {game}"] if game else [f" | {day:%b} {day.day}"]) + [""]
    for tail in tails:
        if len(show) + len(head) + len(tail) <= TITLE_MAX: return show + head + tail
    tail = f" | {game}" if game else ""
    cut = head[:TITLE_MAX - len(show) - len(tail) - 1]
    return show + cut[:cut.rfind(" ")].rstrip(" ,:;-") + "…" + tail


# ---------------------------------------------------------------- the picture
def _lines(d, text, font, width):
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if cur and d.textlength(t, font=font) > width: out.append(cur); cur = w
        else: cur = t
    return out + [cur]


def draw(h, out, art=ART):
    from PIL import Image, ImageDraw, ImageFilter
    import broadcast_v2 as v2
    W, H = v2.W, v2.H
    im = Image.open(pathlib.Path(art) / f"{h['art']}.jpg").convert("RGB").resize((W, H), Image.LANCZOS)
    # Warm dark shade at the top, where the headline sits.
    ramp = Image.new("L", (1, H)); ramp.putdata([int(225 * max(0.0, 1 - max(0, y - 420) / 420)) for y in range(H)])
    im = Image.composite(Image.new("RGB", (W, H), (20, 11, 6)), im, ramp.resize((W, H)))
    col = v2.GREEN if h["big"].startswith("+") else v2.RED if h["big"].startswith("−") else v2.GOLD
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(layer); pad, width = 60, W - 120
    kf = v2.fit(d, h["kicker"], 64, width - 60, "Black", 36); kw = d.textlength(h["kicker"], font=kf)
    d.rounded_rectangle((pad, 110, pad + kw + 60, 214), radius=18, fill=v2.GOLD)
    d.text((pad + 30, 162), h["kicker"], font=kf, fill=v2.INK, anchor="lm")
    bf = v2.fit(d, h["big"], 340, width, "Black", 90); y = 250
    box = d.textbbox((0, 0), h["big"], font=bf); d.text((pad - box[0], y - box[1]), h["big"], font=bf, fill=col, stroke_width=8, stroke_fill=(18, 9, 4))
    y += box[3] - box[1] + 46
    size, room = 116, 760 - y - (66 if h.get("note") else 0)   # clear of his hair and ears, which start at about 760
    while size > 54:
        n = len(_lines(d, h["name"], v2.font(size, "Black"), width))
        if n <= 2 and n * size * 1.14 <= room: break
        size -= 4
    nf = v2.font(size, "Black")
    for line in _lines(d, h["name"], nf, width)[:2]:
        d.text((pad, y), line, font=nf, fill=v2.WHITE, stroke_width=7, stroke_fill=(18, 9, 4)); y += int(size * 1.14)
    if h.get("note"):
        d.text((pad, y + 14), h["note"], font=v2.font(46, "Bold"), fill=v2.GOLD, stroke_width=5, stroke_fill=(18, 9, 4))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); shadow.putalpha(layer.getchannel("A").filter(ImageFilter.GaussianBlur(16)).point(lambda a: int(a * .7)))
    im = Image.alpha_composite(Image.alpha_composite(im.convert("RGBA"), shadow), layer).convert("RGB")
    im.save(out, quality=90); return out


def use_title_card():
    return os.environ.get("GOLDCANDLE_YT_THUMB", "title").strip().lower() not in ("grix", "portrait", "off")


def from_title_card(src, out):
    """thumbnail.jpg from the title frame: same pixels, 1080x1920 JPEG, under YouTube's 2 MB."""
    from PIL import Image
    im = Image.open(src).convert("RGB")
    for q in (92, 85, 78, 70, 60):
        buf = io.BytesIO(); im.save(buf, "JPEG", quality=q)
        if buf.tell() <= MAX_BYTES: break
    pathlib.Path(out).write_bytes(buf.getvalue()); return out


def main():
    p = argparse.ArgumentParser(); p.add_argument("folder", type=pathlib.Path); p.add_argument("--out", type=pathlib.Path); a = p.parse_args()
    card = a.folder / COVER
    if card.is_file() and use_title_card():
        print("Thumbnail:", from_title_card(card, a.out or a.folder / "thumbnail.jpg"), "(the show's title card, the cover TikTok and Instagram show)")
        return
    h = json.loads((a.folder / "publication.json").read_text(encoding="utf-8")).get("thumbnail")
    if not h: print("No headline in publication.json; no thumbnail."); return
    print("Thumbnail:", draw(h, a.out or a.folder / "thumbnail.jpg"))


if __name__ == "__main__":
    sys.path.insert(0, str(HERE)); main()
