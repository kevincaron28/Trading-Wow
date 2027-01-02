"""The corner clock (media/ROADMAP.md P30i; CNBC's and Fox's clock to the closing bell; Kevin, Jan 2, 2027: "do the show"): in the
last two days before the weekly reset, or before a running in-game event ends, the corner says when that is.

Why it doesn't tick: a Short is watched hours or days after it is posted, so "3h 12m" or "1 day left" would be false by then. It
says the moment itself, with its date ("US weekly reset: Tue, Jan 5, 10 AM ET"), which is as true on Thursday as on Sunday.

  * The reset is the repo's own (media/produce.py RESET_WEEKDAY, RESET_HOUR: Tuesday 15:00 UTC, US realms), all year, so the ET
    time is worked out for that day: 10 AM in winter, 11 AM in summer.
  * An event's last day comes from the shared calendar's Blizzard-sourced spans only (media/game_events.py). Blizzard names no
    hour, so none is shown. GOLDCANDLE_EVENTS=off leaves events out.
  * The nearer one is shown. Daily, faction gap and raid prep: from two days before (the event) or 48 hours (the reset), and no
    longer on the day itself or within LEAST_H hours, when most viewers would see it too late. The weeklies, English and French,
    come out just after a reset, so they only say an event that ends in the week they open. Alerts and news never: they are about
    one thing. Any other day there is nothing in the corner.

Where it sits: y 335 to 381, right edge at x 880, under the top strip. The date tag has that row for the first 3.2 s, so the clock
comes in as the tag leaves; the captions start at y 404. It steps out while the event's own card is on. The "Next" line (P30h) is under the ticker: both can be on together.

Switch: GOLDCANDLE_COUNTDOWN=off. Any trouble draws nothing; it can never stop a show.
"""
from __future__ import annotations
import datetime as dt, functools, math, os, pathlib, sys
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "media"))
import broadcast_v2 as v2  # noqa: E402
import french as FR  # noqa: E402
import game_events as GE  # noqa: E402

UTC, ET = dt.timezone.utc, ZoneInfo("America/New_York")
BEFORE_H, LEAST_H = 48, 6          # hours before the reset it is shown from, and until
EVENT_DAYS, WEEK_DAYS = (1, 2), (1, 2, 3, 4, 5, 6)   # days before an event's last day: everyday shows, weeklies
DAILY, WEEKLY = ("daily", "gap", "raid"), ("weekly",)
TOP, HIGH = 335, 46                # its row on screen (the date tag's: show3d.STRIP)
SIZE = 27
OUT = 0.25
LEAST_S = 3                        # a shorter moment on screen is left out


def on() -> bool:
    return os.environ.get("GOLDCANDLE_COUNTDOWN", "on").strip().lower() not in ("off", "0", "false", "no")


def next_reset(now):
    """The US weekly reset after `now`."""
    import produce as P
    at = now.astimezone(UTC); day = at.date() + dt.timedelta(days=(P.RESET_WEEKDAY - at.weekday()) % 7)
    r = dt.datetime.combine(day, dt.time(P.RESET_HOUR), UTC)
    return r if r > at else r + dt.timedelta(days=7)


def reset_words(at, lang="en"):
    """'US weekly reset: Tue, Jan 5, 10 AM ET', in the time that day's clocks show in the East."""
    t = at.astimezone(ET)
    if lang == "fr": return f"Remise à zéro (É.-U.) : {FR.JOURS[t.weekday()][:3]}. {_jour(t)}, {t.hour} h HE"
    return f"US weekly reset: {t:%a}, {t:%b} {t.day}, {t:%I} {t:%p} ET".replace(" 0", " ")


def _jour(d):
    return f"{'1er' if d.day == 1 else d.day} {FR.MONTHS[d.month - 1]}"


def event_words(event, last, lang="en"):
    """'Feast of Winter Veil ends Sat, Jan 2', or "" for a French show when the calendar has no French name."""
    if lang == "fr":
        name = (event.get("name") or {}).get("fr")
        return f"{name} : fin {FR.JOURS[last.weekday()][:3]}. {_jour(last)}" if name else ""
    return f"{GE.title(event)} ends {last:%a}, {last:%b} {last.day}"


def corner(host, moment, lang="en", events=None):
    """(what the corner says in this show or "", the event it is about or None). host: the show's kind; moment: when its
    numbers were taken."""
    near = []
    if host in DAILY:
        r = next_reset(moment); left = (r - moment).total_seconds() / 3600
        if LEAST_H <= left <= BEFORE_H: near.append((r.astimezone(ET).date(), 0, reset_words(r, lang), None))
    days = EVENT_DAYS if host in DAILY else WEEK_DAYS if host in WEEKLY else ()
    if days and GE.on():
        today = moment.astimezone(ET).date()
        for e in GE.calendar() if events is None else events:
            for first, last, _ in GE.spans(e):
                if first <= today and (last - today).days in days: near.append((last, 1, event_words(e, last, lang), e.get("id")))
    return min((n for n in near if n[2]), default=(0, 0, "", None), key=lambda n: n[:2])[2:]


def plan(show, moment, beats, since):
    """([(from, to)], words) on the show's clock, or None: from `since` (the date tag is gone) to the sign-off, whose card has
    the floor, and not while the event's own card or line says the same. moment: a function that gives the show's data time
    (show3d.data_moment). None when off, or on any trouble."""
    try:
        if not on() or show.get("player_news"): return None
        said, event = corner(show.get("host"), moment(show), "fr" if show.get("lang") == "fr" else "en")
        if not said: return None
        end = next((b["start"] for b in beats if b["role"] == "sign"), beats[-1]["start"] + beats[-1]["length"])
        own = [(b["start"], b["start"] + b["length"]) for b in beats if event and b["role"] == "story" and (b.get("scene") or {}).get("event") == event]
        edges = [since] + [x for o in own for x in o] + [end]
        on_screen = [(a, z) for a, z in zip(edges[::2], edges[1::2]) if z - a > LEAST_S]
        return (on_screen, said) if on_screen else None
    except Exception as e:  # noqa: BLE001 - a clock that fails is only left out
        print("COUNTDOWN left out:", type(e).__name__, e, flush=True); return None


def _dial(size=26) -> Image.Image:
    """A small brass clock face, drawn big and brought down. Its hands stand still: nothing here counts."""
    n = size * 4; im = Image.new("RGBA", (n, n), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = n / 2
    d.ellipse((2, 2, n - 3, n - 3), fill=v2.GOLD); d.ellipse((15, 15, n - 16, n - 16), fill=v2.INK)
    for deg, r in ((-90, .30), (-30, .22)):
        d.line((c, c, c + n * r * math.cos(math.radians(deg)), c + n * r * math.sin(math.radians(deg))), fill=v2.WHITE, width=10)
    return im.resize((size, size), Image.LANCZOS)


@functools.lru_cache(maxsize=8)
def tag(words) -> Image.Image:
    """The clock and its words on a slim navy plate, as the graphics kit draws the date tag."""
    kit = v2.kit(); probe = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    f = v2.fit(probe, words, SIZE, v2.SAFE_R - v2.SAFE_L - 70, "SemiBold"); w = int(probe.textlength(words, font=f)) + 70
    if kit: im = kit.plate(w, HIGH, 4, 8, False, "navy", 244).copy()
    else:
        im = Image.new("RGBA", (w, HIGH), (0, 0, 0, 0)); ImageDraw.Draw(im).rounded_rectangle((0, 2, w - 1, HIGH - 3), 9, fill=(*v2.INK, 225))
    im.alpha_composite(_dial(), (15, 10)); ImageDraw.Draw(im).text((52, HIGH / 2), words, font=f, fill=v2.WHITE, anchor="lm")
    return im


def draw(im, clock, now) -> None:
    """The tag on the composed frame at this moment of the show; it slides in from the right edge and out the same way."""
    try:
        a, z = next((w for w in (clock or ((), ""))[0] if w[0] <= now < w[1]), (None, None))
        if a is None: return
        pic = tag(clock[1]); kit = v2.kit(); dx = 0; span = v2.W - v2.SAFE_R + pic.width
        if kit:
            dx, al = kit.slide(now - a, span)
            if now > z - OUT: dx, al = kit.slide_out(z - now, span)
            pic = kit.fade(pic, al)
        im.paste(pic, (v2.SAFE_R - pic.width - dx, TOP), pic)
    except Exception as e:  # noqa: BLE001 - never stops a show
        print("COUNTDOWN left out:", type(e).__name__, e, flush=True)
