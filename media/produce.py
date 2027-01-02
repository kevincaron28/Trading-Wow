"""Generate English GoldCandle video episodes from its public, versioned JSON feed."""
from __future__ import annotations
import alert_context
import argparse, datetime as dt, functools, hashlib, json, os, re, math, pathlib, time, urllib.request
from zoneinfo import ZoneInfo
from render import render
import live_day, release

BASE = "https://data.kcaron.top/"
PLAY = "https://play.google.com/store/apps/details?id=top.kcaron.goldline"
RECAP = "https://kcaron.top/goldcandle/recaps/"
HOUSE = 113
# An early week (media/weekly_early.py) is computed from the hourly prices themselves, not read from a published recap.
EARLY_SOURCE = BASE + f"index/{HOUSE}.json"
UTC = dt.timezone.utc
ET = ZoneInfo("America/Toronto")
# The weekly recap runs from one US weekly reset to the next (collector/regions.ts WEEKLY_RESET: Tuesday 15:00 UTC;
# house 113 is a US house) and is keyed by the reset day. It is ready about half an hour after the reset, once the
# collector has the first snapshot after it (collector/recaps.ts). Older weekly recaps (until December 2026) ran to
# Monday 13:00 UTC and are keyed by that Monday; they still validate (weekly_end).
RESET_WEEKDAY, RESET_HOUR = 1, 15
WEEKLY_READY = (RESET_HOUR, 30)
# A weekly can still be made this many hours after its week ended, like the French one (french.py MAX_AGE_H): its figures are the
# week's and don't change. 30 until Dec 24 (Kevin: "make sure shows are not skipped even if they dont start on time").
WEEKLY_MAX_AGE_H = 72
# Price alerts (Kevin, Dec 20: "Yes, switch to it"): at most one per Eastern day, started 4 PM to 8 PM Eastern, for a move
# of 50% or more from the 7-day average that has held for 3 hours, with real trade behind it, and the same item at most
# once in 7 days. Replayed on two weeks of prices, 89% of such moves were still there 3 hours later (25% before), and
# 10 of 13 days had one; the other days have no alert.
ALERT_FROM, ALERT_UNTIL = 16, 20
ALERT_MOVE, ALERT_HOLD, ALERT_SOLD, ALERT_TRADED, ALERT_REPEAT_DAYS = 50, 3, 100, 10_000_000, 7   # %, hours, sales/day, copper/day, days

def fetch(path):
    for i in range(3):
        try:
            req = urllib.request.Request(BASE + path + "?t=" + str(int(time.time())//60), headers={"User-Agent":"GoldCandleMedia/1.0", "Accept":"application/json"})
            with urllib.request.urlopen(req, timeout=35) as res:
                data=res.read(24*1024*1024+1)
                if len(data)>24*1024*1024: raise ValueError("data file too large")
                return json.loads(data)
        except (OSError, ValueError):
            if i==2: raise
            time.sleep(2**i)

def number(x): return isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x)
def positive(x): return number(x) and x>0
def flat(c):
    """A move so small that it shows as 0.0 percent. Dec 30 the daily said "The market rose 0 percent" under a green "+0.0%":
    a flat move has no direction, no sign and no colour, and the anchors say it "barely moved"."""
    return number(c) and f"{abs(c):.1f}"=="0.0"
def pct(x,signed=True):
    if not number(x): raise ValueError("nonfinite percent")
    if flat(x):return "0%"
    n=f"{abs(x):.0f}" if abs(x)>=10 else f"{abs(x):.1f}"
    return ("+" if x>0 and signed else "−" if x<0 and signed else "")+n+"%"
def speech_pct(x): return pct(x,False).replace(".0%","%").replace("%"," percent")
def gold(copper):
    if not positive(copper): raise ValueError("invalid price")
    c=round(copper); g,r=divmod(c,10000);s,c=divmod(r,100)
    return " ".join(v for v in (f"{g:,}g" if g else "",f"{s}s" if s else "",f"{c}c" if c else "") if v)
def speech_gold(copper):
    """Spoken price: exact below 1 gold, otherwise rounded to the nearest silver (or gold from 100g).
    The exact value is always on screen; this only keeps narration short."""
    c=round(copper)
    if c<10000:
        s,c=divmod(c,100)
        return ", ".join(v for v in (f"{s} silver" if s else "",f"{c} copper" if c else "") if v)
    if c>=1_000_000:return f"{round(c/10000):,} gold"
    g,s=divmod(round(c/100),100)
    return f"{g} gold, {s} silver" if s else f"{g} gold"
def move_phrase(c):
    """Factual, spoken description of a percentage move (no causes)."""
    if flat(c):return "barely moved"
    if c>200:return "more than tripled"
    if c>100:return "more than doubled"
    if c==100:return "doubled"
    if c<-50:return f"lost more than half its value, down {speech_pct(c)}"
    return f"{'jumped' if c>=25 else 'rose' if c>0 else 'dropped' if c<=-25 else 'fell'} {speech_pct(c)}"
def spark_extreme(spark,after):
    """'high'/'low' when the period's last chart point is the period's highest/lowest known price."""
    vals=[v for v in spark or [] if positive(v)]
    if len(vals)<4 or not positive(after) or vals[-1]!=(spark or [None])[-1] or abs(vals[-1]-after)>after*.001:return None
    return "high" if vals[-1]>=max(vals) else "low" if vals[-1]<=min(vals) else None
def variant(key,n):
    """Deterministic per-episode choice, so consecutive episodes do not read as one repeated template."""
    return int(hashlib.sha256(str(key).encode()).hexdigest(),16)%n
def shape(key,slot,n):
    """Which of n sentence shapes a card's line uses (media/ROADMAP.md item 38, Dec 21). With a dated key the shapes are
    walked one per day from a place fixed per card, so a card never says its figures the same way two days running.
    Every shape carries the same verified figures; only the words around them change."""
    try:d=(dt.date.fromisoformat(str(key)[:10])-dt.date(2026,1,1)).days
    except ValueError:return variant(f"{key}/{slot}",n)
    return (d+int(hashlib.sha256(slot.encode()).hexdigest(),16))%n
def name(catalog,item):
    row=catalog.get(str(item))
    return row[0].strip() if isinstance(row,list) and row and isinstance(row[0],str) and row[0].strip() else None
# A day ends at 12:00 UTC from 22 Dec 2026 on (7 AM Toronto, Kevin, Dec 21), at 13:00 UTC before: collector/recaps.ts dayEnd.
DAY_HOUR_FROM=dt.date(2026,12,22)
def day_hour(day):
    """UTC hour at which the day (a date or YYYY-MM-DD) ends, for the daily recap and everything made from it."""
    day=dt.date.fromisoformat(day) if isinstance(day,str) else day
    return 12 if day>=DAY_HOUR_FROM else 13
def day_end(day):
    """When the day (a date or YYYY-MM-DD) ends, in unix seconds."""
    day=dt.date.fromisoformat(day) if isinstance(day,str) else day
    return dt.datetime.combine(day,dt.time(day_hour(day)),UTC).timestamp()
def daily_day(now):
    """The latest day whose daily recap is ready (half an hour after the day ends)."""
    day=now.date()
    return day if (now.hour,now.minute)>=(day_hour(day),30) else day-dt.timedelta(days=1)
def key_for(kind, now):
    day=now.date()
    if kind=="alert": return now.astimezone(ET).date().isoformat()
    if kind=="gap" and live_day.on(now): return live_day.today(now)   # its day is Toronto's (media/live_day.py)
    if kind in ("news","gap"): return day.isoformat()
    if kind=="weekly":
        # The latest US weekly reset whose recap is ready: the reset day from 15:30 UTC, else the reset before.
        if (now.hour,now.minute)<WEEKLY_READY: day-=dt.timedelta(days=1)
        return (day-dt.timedelta(days=(day.weekday()-RESET_WEEKDAY)%7)).isoformat()
    return daily_day(now).isoformat()
def weekly_end(key):
    """End of the weekly recap keyed `key`: the reset (Tuesday 15:00 UTC), or 13:00 UTC for an older Monday week."""
    day=dt.date.fromisoformat(key)
    return dt.datetime.combine(day,dt.time(RESET_HOUR if day.weekday()==RESET_WEEKDAY else 13),UTC).timestamp()
def recap_end(r,key):
    """When this weekly recap file's week must end: the reset, or for the shows' early week (collector/weekly-early.ts, marked
    early, from Dec 29) Tuesday 6 AM Toronto. A file that says early for an older week is held to the reset, so it is refused."""
    return release.weekly_early_end(key).timestamp() if r.get("early") is True and release.early_weekly(key) else weekly_end(key)
def check_recap(r,kind,key,now,manual=False):
    if r.get("live") is True:   # the last 24 hours up to the newest snapshot (media/live_day.py), for the daily and raid prep
        if r.get("v")!=1 or kind!="daily" or not live_day.valid(r,key,None if manual else now):raise ValueError("not this day's live prices, or too old")
        return
    end=recap_end(r,key) if kind=="weekly" else day_end(key)
    if (r.get("v"),r.get("house"),r.get("kind"),r.get("key"))!=(1,HOUSE,kind,key):
        raise ValueError("recap identity mismatch")
    # A day starts where the day before ended: 22 Dec 2026 (the first day ending at 12:00 UTC) starts at 13:00 on 21 Dec
    # and is 23 hours long (collector/recaps.ts periods).
    start=end-7*86400 if kind=="weekly" else day_end(dt.date.fromisoformat(key)-dt.timedelta(days=1))
    if r.get("end")!=end or r.get("start")!=start:
        raise ValueError("recap period mismatch")
    if end>now.timestamp() or (not manual and now.timestamp()-end> (30 if kind=="daily" else WEEKLY_MAX_AGE_H)*3600):
        raise ValueError("future or stale recap")
def tone(c):return "gold" if flat(c) else "up" if c>0 else "down"
def moved(c):
    """What an index or a total did: "rose 1.3 percent", "fell 4 percent", "barely moved"."""
    return "barely moved" if flat(c) else f"{'rose' if c>0 else 'fell'} {speech_pct(c)}"
def compare(label,title,before,after,change,voice,price=False,spark=None,note="End of period comparison"):
    return dict(label=label,title=title,metric=pct(change),tone=tone(change),before=before,after=after,
                # Index cards say "pts" so 27.60 -> 25.04 never reads as gold (Dec 19 accuracy review).
                before_label=gold(before) if price else f"{before:.2f} pts",after_label=gold(after) if price else f"{after:.2f} pts",
                voice=voice,note=note,spark=spark)
def consistent(before,after,change):
    return positive(before) and positive(after) and number(change) and abs((after/before-1)*100-change)<0.2
def valid_movers(rows,catalog,sign):
    return sorted([x for x in rows or [] if isinstance(x,list) and len(x)>=5 and name(catalog,x[0]) and
                   consistent(x[1],x[2],x[3]) and x[3]*sign>0 and positive(x[4]) and x[4]>=10 and min(x[1:3])>=10000 and x[4]*x[2]>=5_000_000],key=lambda x:-abs(x[3]))
BIG_MONEY_MOVE=8      # percent in 24 hours: a smaller move on a much-traded item is no story
def big_money_on():
    return os.environ.get("GOLDCANDLE_BIG_MONEY","on").strip().lower() not in ("0","off","no","false")
def big_money(r,catalog,top):
    """The day's big money story (media/ROADMAP.md P30d, Kevin Jan 1: "continue with all the work"): of the items most gold was
    spent on, the busiest one that moved 8% or more, when more gold went into it than into the day's biggest mover. Those movers are
    often things few people own (Dec 29: EZ-Thro Shell +89% on 560 gold of trade). None on a day no big item moved.
    Returns [item, price a day ago, price now, change %, sold a day, gold traded a day (copper)]."""
    if not big_money_on() or r.get("salesKnown") is False:return None
    other=max((x[4]*x[2] for x in top),default=0)
    for x in sorted((x for x in r.get("traded") or [] if isinstance(x,list) and len(x)>=5 and all(positive(v) for v in x[1:4])),key=lambda x:-x[1]):
        item,traded,sold,price,c=x[:5]
        if not number(c) or abs(c)<BIG_MONEY_MOVE or c<=-100 or sold<10 or not name(catalog,item) or traded<=other:continue
        if any(item==t[0] for t in top):continue   # already on air as a mover
        return [item,round(price/(1+c/100)),price,c,sold,traded]
    return None
def format_date(ts):return dt.datetime.fromtimestamp(ts,UTC).strftime("%b %d, %Y").upper()
def weekly_period(end):
    """On-screen period of a weekly: reset to reset ("7D • RESET TO RESET 15:00 UTC"), or an older Monday week's."""
    t=dt.datetime.fromtimestamp(end,UTC)
    return f"7D • RESET TO RESET {t:%H:%M} UTC" if t.weekday()==RESET_WEEKDAY and t.hour==RESET_HOUR else f"7D • ENDS {t:%H:%M} UTC"
def base_episode(kind,key,end):
    # An evening show's date is Toronto's: after 7 PM the UTC date is already tomorrow's.
    when=live_day.show_date(end).strftime("%b %d, %Y").upper() if live_day.live(kind,key) else format_date(end)
    day={"day":live_day.show_date(end).isoformat()} if live_day.live(kind,key) else {}   # what its greeting goes by
    return {**day,"type":{"daily":"DAILY MARKET","weekly":"WEEKLY MARKET","alert":"PRICE WATCH","raid":"RAID MARKET","news":"BLIZZARD NEWS","gap":"FACTION GAP"}[kind],
      "date":when,"period":(weekly_period(end) if kind=="weekly" else f"24H • ENDS {dt.datetime.fromtimestamp(end,UTC):%H:%M} UTC") if kind not in ("alert","news","gap") else dt.datetime.fromtimestamp(end,UTC).strftime(("POSTED %H:%M UTC" if kind=="news" else "SNAPSHOT %H:%M UTC")),
      "house":"US • PVP • HORDE, ALLIANCE, BLACKWATER" if kind=="gap" else "US • PVP HORDE","filename":f"goldcandle-113-{kind}-{key}","kind":kind,"key":key,"snapshot":end,
      "source":BASE+(f"latest/{HOUSE}.json" if kind in ("alert","gap") else f"recap/{HOUSE}/{'daily' if kind=='raid' else kind}-{key}.json"),
      "scenes":[]}
def raid_bars(raid):
    """Units sold per day before/after, only when both are published and agree with the change."""
    b,a,c=raid.get("prevSoldPerDay"),raid.get("soldPerDay"),raid.get("change")
    if not consistent(b,a,c):return {}
    return dict(before=b,after=a,before_label=f"{b:,.0f}/day",after_label=f"{a:,.0f}/day",before_key="PREVIOUS PERIOD",after_key="THIS PERIOD")
def ticker_rows(rows,catalog,limit=6):
    """Extra verified movers for the on-screen market wire: (text, tone)."""
    return [(f"{name(catalog,x[0]).upper()} {pct(x[3])}",tone(x[3])) for x in rows[:limit]]

# ---------------------------------------------------------------- script helpers (Dec 18 polish)
# Sector indexes the recap publishes next to the GoldCandle 100, with the words the narration uses.
SECTORS={"herbs":"Herbs","ores":"Ore","cloth":"Cloth","leather":"Leather","enchanting":"Enchanting mats",
         "elemental":"Elemental mats","consumables":"Consumables","raidprep":"Raid prep"}
# Spoken words per episode (the closing line not counted). Measured with the anchor voices (about 2.5 words a
# second with prices read out, plus the scene pauses) this keeps daily, raid and alert near 30-35 s and the weekly
# near 45 s (Shorts research in AI_HANDOFF.md). The lowest-priority scenes drop first when a day runs long.
# Daily 70 -> 85 on Dec 21 for the ruleset card (media/rulesets.py); the live show (studio3d/show_script.py) still trims
# to its own length, so this only keeps the flip and craft as candidates next to it.
# Dec 23 (Kevin, "include more information"): +15 for the sector board on the daily and weekly.
WORD_BUDGET={"daily":100,"weekly":107,"raid":70,"alert":45,"news":80}
def words(text):return len(str(text).split())
def more_info():
    """Kevin, Dec 23 ("include more information in some shows"): the sector board on the daily and weekly, and one raid
    shopping list card with the top three items. GOLDCANDLE_MORE_INFO=off gives back the shows of before."""
    return os.environ.get("GOLDCANDLE_MORE_INFO","on").strip().lower() not in ("off","0","no","false")
def speech_amount(g):
    """A large gold amount, spoken: 'about 770 thousand', 'about 1.05 million'."""
    if g>=1_000_000:return "about "+f"{g/1e6:.2f}".rstrip("0").rstrip(".")+" million"
    if g>=10_000:return f"about {round(g/1000):,} thousand"
    return f"about {round(g):,}"
def short_amount(g):
    """The same amount on screen: '770K', '1.05M'."""
    if g>=1_000_000:return f"{g/1e6:.2f}".rstrip("0").rstrip(".")+"M"
    if g>=10_000:return f"{round(g/1000):,}K"
    return f"{round(g):,}"
def short_gold(copper):
    """Screen price without the clutter: 268g, 4g 57s, 66s."""
    g=copper/10000
    if g>=100:return f"{g:,.0f}g"
    if g>=1:
        silver=round(copper/100);return f"{silver//100}g {silver%100}s" if silver%100 else f"{silver//100}g"
    return f"{max(1,round(copper/100))}s"
def index_row(r,iid):
    return next((x for x in r.get("indexes") or [] if isinstance(x,list) and len(x)>=4 and x[0]==iid and consistent(x[1],x[2],x[3])),None)
def sector_rows(r,exclude=("raidprep",),n=3,floor=1.0):
    """The sector indexes that moved most, biggest move first: [(id, before, after, change)], at least `floor` percent each."""
    rows=[x for x in r.get("indexes") or [] if isinstance(x,list) and len(x)>=4 and x[0] in SECTORS and x[0] not in exclude
          and consistent(x[1],x[2],x[3]) and number(x[3]) and abs(x[3])>=floor]
    return sorted(rows,key=lambda x:-abs(x[3]))[:n]
def sector_board(r,window,market):
    """INDEX BOARD (Kevin, Dec 23: "we see the GoldCandle 100 but not other indexes that moved a lot"): the GoldCandle 100
    and the three sector indexes that moved most, one row each. None with fewer than two sectors that moved 1% or more.
    The sectors are said as plain numbers ("herbs up 3.1"), once "percent" has been heard. Short on purpose (Dec 27): this
    card held 10 of the Dec 26 daily's 43 seconds, and an index line is where a daily lost most viewers (retention-log.csv).
    Shorter again on Dec 28 (ROADMAP P29g; it still ran 8 s): the voice says two sectors, the biggest move and the biggest one
    the other way; the card keeps every row, and the description the full line ("copy")."""
    rows=sector_rows(r)
    if len(rows)<2 or not market:return None
    # A flat market says no figure ("The market barely moved"), so the first sector says "percent" in its place.
    line=lambda xs:", ".join(f"{SECTORS[x[0]].lower()} {'up' if x[3]>0 else 'down'} {speech_pct(x[3]) if flat(market[3]) and not i else speech_pct(x[3]).replace(' percent','')}" for i,x in enumerate(xs))
    two=[rows[0],next((x for x in rows[1:] if (x[3]>0)!=(rows[0][3]>0)),rows[1])]
    move=moved(market[3])
    return dict(label="INDEX BOARD",title="GoldCandle indexes",metric=pct(market[3]),tone=tone(market[3]),
                note=f"GoldCandle indexes, {'7 days' if window=='this week' else '24 hours'} • biggest sector moves",
                rows=[dict(key="GoldCandle 100",label=pct(market[3]),value=abs(market[3]),tone=tone(market[3]),best=True)]+
                     [dict(key=SECTORS[x[0]],label=pct(x[3]),value=abs(x[3]),tone=tone(x[3]),bare=True) for x in rows],
                voice=f"The market {move}: {line(two)}.",copy=f"The GoldCandle one hundred {move}: {line(rows)}.")
def biggest_sector(r,exclude=()):
    rows=[x for x in r.get("indexes") or [] if isinstance(x,list) and len(x)>=4 and x[0] in SECTORS and x[0] not in exclude and consistent(x[1],x[2],x[3])]
    return max(rows,key=lambda x:abs(x[3]),default=None)
def best_flip(flips,catalog):
    """The flip GoldCandle's flip finder found with the biggest profit that reached its resale target, still pays at
    today's market and sells at least 10 a day (the app's own rules, replayed by the collector)."""
    rows=[x for x in (flips or {}).get("rows") or [] if isinstance(x,list) and len(x)>=8 and name(catalog,x[0]) and positive(x[2]) and
          positive(x[3]) and x[3]>x[2] and positive(x[4]) and x[7]==1 and number(x[6]) and x[6]>0 and not (len(x)>8 and number(x[8]) and x[8]<10)]
    return max(rows,key=lambda x:x[4],default=None)
def best_craft(crafts,catalog):
    """The craft with the biggest profit per craft at today's prices (after the auction house cut)."""
    rows=[x for x in (crafts or {}).get("rows") or [] if isinstance(x,list) and len(x)>=6 and name(catalog,x[0]) and positive(x[4]) and number(x[5]) and x[5]>0]
    return max(rows,key=lambda x:x[4],default=None)
def cooldown_pick(cooldowns,catalog,skip=()):
    """The craft most worth a cooldown today (the collector's Cooldown Crafts rows, src/lib/cooldowns.ts WORTH), or None:
    [recipe, item, seconds, group, profit, cost, sell, sold/day, worth]. Only a row the collector itself marked worth it.
    skip: items yesterday's daily picked (Jan 1, ROADMAP P30-6): who took that advice has a cooldown of days running, so the
    next best craft that is worth it goes on air instead (the collector lists them best first), or none."""
    cd=cooldowns or {}
    best=cd.get("best")
    if not number(best):return None
    rows=[x for x in cd.get("rows") or [] if isinstance(x,list) and len(x)>=9]
    if any(x[0]==best and str(x[1]) in skip for x in rows):best=None
    return next((x for x in rows if (x[0]==best if best is not None else str(x[1]) not in skip) and x[8]==1 and
                 name(catalog,x[1]) and positive(x[4]) and positive(x[5]) and positive(x[6]) and x[6]>x[4]),None)
def per_day(profit,secs):
    """Gold a day (Kevin, Dec 21): profit per cooldown spread over the cooldown, as src/lib/cooldowns.ts computes it."""
    return round(profit*86400/secs)
def cooldown_note(row,catalog,hours):
    """The card's small print: gold a day, each material with its unit price, then the cooldown:
    '≈ 9g 99s a day • 2× Felcloth at 53s • every 95 h'."""
    mats=row[9] if len(row)>9 and isinstance(row[9],list) else []
    parts=[f"{q}× {name(catalog,i) or 'item'} at {gold(u)}" for i,q,u in (m for m in mats if isinstance(m,list) and len(m)>=3 and positive(m[2]))]
    day=per_day(row[4],row[2])
    return (f"≈ {short_gold(day)} a day • " if positive(day) else "")+" + ".join(parts[:2])+(" + more" if len(parts)>2 else "")+f"{' • ' if parts else ''}every {hours} h, after the AH cut"
def trim(ep,kind,optional):
    """Fit the narration to the episode's word budget: the core scenes stay, then the optional scenes are kept in
    priority order (`optional` lists the lowest priority first) while they still fit."""
    budget=WORD_BUDGET.get(kind,90)
    used=sum(words(s["voice"]) for s in ep["scenes"] if not any(s is o for o in optional))
    keep=[]
    for sc in reversed(optional):
        if used+words(sc["voice"])<=budget:keep.append(sc);used+=words(sc["voice"])
    ep["scenes"]=[s for s in ep["scenes"] if not any(s is o for o in optional) or any(s is k for k in keep)]
    return ep
def sign_off(ep):
    """Which anchor presents the episode and the closing line in their voice (media/voices.py)."""
    import voices
    ep["anchor"]=voices.anchor_for(ep["kind"]);ep["cta"]=voices.SIGN_OFF[ep["anchor"]]
    return ep

def recap_episode(r,catalog,kind,key,now,manual=False,rulesets=None,hardcore=None,europe=None,fresh=None,after_patch=None,darkmoon=None,gathering=None,event=None,yesterday=None):
    """yesterday() -> the items yesterday's daily picked as its cooldown (asked only on a day one pays).
    rulesets(skip) -> the daily's ALL RULESETS scene or None (media/rulesets.py); skip: item ids already on air.
    hardcore(skip) -> the daily's HARDCORE WEEK scene or None (media/hardcore.py), only in Hardcore's launch week.
    europe(skip) -> the daily's EUROPE scene or None (media/europe.py).
    fresh(skip) -> the daily's NEW THIS WEEK scene or None (media/new_items.py).
    after_patch() -> the daily's AFTER THE PATCH scene or None (media/after_patch.py).
    darkmoon(skip) -> the daily's DARKMOON CARDS scene or None (media/darkmoon.py), only on the Faire's Blizzard-posted days.
    gathering() -> the daily's GATHERED MATS scene or None (media/gathering.py).
    event(skip) -> the daily's or weekly's IN-GAME EVENT scene or None (media/game_events.py), only around an in-game event's
    Blizzard-posted dates."""
    check_recap(r,"weekly" if kind=="weekly" else "daily",key,now,manual)
    ep=base_episode(kind,key,r["end"])
    weekly=kind=="weekly"
    if (weekly and r.get("early") is True) or r.get("live") is True:ep["source"]=EARLY_SOURCE
    window="this week" if weekly else "in 24 hours"
    before="last week" if weekly else "the day before"
    market=index_row(r,"gl100")
    risers=valid_movers(r.get("risers"),catalog,1); fallers=valid_movers(r.get("fallers"),catalog,-1)
    sparks=r.get("sparks") or {}; sales=r.get("salesKnown") is not False
    def mover(row,tag,lead=False):
        item,b,a,c,sold=row[:5]; title=name(catalog,item); spark=sparks.get(str(item))
        phrase=move_phrase(c); price=speech_gold(a)
        if lead:
            v=shape(key,"lead",3)
            voice=[f"{title} {phrase} {window}, to {price}.",
                   f"Biggest {'gainer' if c>0 else 'faller'} {window}: {title}. It {phrase}, to {price}.",
                   f"{title} is {'up' if c>0 else 'down'} {speech_pct(c)} {window}, now {price}."][v]
        else:
            voice=[f"{title} {phrase}, to {price}.",
                   f"{title}: {phrase}, now {price}.",
                   f"{title} {phrase}. Now {price}."][shape(key,tag,3)]
        ext=spark_extreme(spark,a)
        if ext:voice+=f" That is its {'weekly' if weekly else 'daily'} {ext}."
        return dict(compare(tag,title,b,a,c,voice,price=True,spark=spark,note=f"Estimated sales/day: {sold:,.0f}"),item=item)
    if kind=="raid":return raid_episode(r,catalog,key,ep,sparks)
    if not market or not (risers or fallers):return None
    # 1. Hook: the single biggest verified move, payoff first.
    top=sorted(risers[:1]+fallers[:1],key=lambda x:-abs(x[3]))
    big=None if weekly else big_money(r,catalog,top[:1])
    if big:
        sc=mover(big[:5],"BIG MONEY",lead=True);title,g=sc["title"],big[5]/10000
        sc["voice"]=[f"{title} {move_phrase(big[3])} {window}, to {speech_gold(big[2])}.",
                     f"{title} is {'up' if big[3]>0 else 'down'} {speech_pct(big[3])} {window}, now {speech_gold(big[2])}."][shape(key,"lead",2)]+f" {speech_amount(g)[:1].upper()+speech_amount(g)[1:]} gold of it traded in a day."
        sc.update(gold_traded=g,note=f"{round(g,-2):,.0f} gold traded • {big[4]:,.0f} sold/day")
        ep["scenes"].append(sc)
        top=[None,top[0]]   # the biggest move is the day's second story; the other side of it goes on the ticker
    else:ep["scenes"].append(mover(top[0],"TOP GAINER" if top[0][3]>0 else "TOP FALLER",lead=True))
    # 2. The whole market: GoldCandle 100, plus the sector index that moved most.
    voice=[f"The GoldCandle one hundred index {moved(market[3])} {window}.",
           f"Market wide, the GoldCandle one hundred {moved(market[3])} {window}.",
           f"{window[0].upper()+window[1:]}, the GoldCandle one hundred index {moved(market[3])}."][shape(key,"index",3)]
    sector=biggest_sector(r,exclude=("raidprep",))
    board=sector_board(r,window,market) if more_info() else None
    if board:sector=None   # the board says every sector that moved; the index line keeps to the GoldCandle 100
    if sector and abs(sector[3])>=5 and abs(sector[3])>abs(market[3]):
        voice+=f" {SECTORS[sector[0]]} moved most: {'up' if sector[3]>0 else 'down'} {speech_pct(sector[3])}."
    index=dict(compare("MARKET INDEX","GoldCandle 100",*market[1:4],voice,note="100 most-traded items"+(f" • {SECTORS[sector[0]]} {pct(sector[3])}" if sector else "")),index_id="gl100")
    ep["scenes"].append(index)
    if board:ep["scenes"].append(board)
    optional=[]
    # 3. The other side of the market.
    if len(top)>1:
        other=mover(top[1],"TOP GAINER" if top[1][3]>0 else "TOP FALLER");ep["scenes"].append(other);optional.append(other)
    # 4. Flips: the weekly reports the flip finder's scorecard, the daily its best flip.
    flips=r.get("flips") or {}; flip=best_flip(flips,catalog)
    if weekly and positive(flips.get("found")) and number(flips.get("reached")) and flips["reached"]<=flips["found"]:
        voice=[f"GoldCandle flagged {flips['found']} flips this week, and {flips['reached']} hit their target.",
               f"{flips['reached']} of {flips['found']} flips GoldCandle flagged this week hit their target."][shape(key,"scorecard",2)]
        if flip:voice+=f" Best: {name(catalog,flip[0])}, about {speech_gold(flip[4])} profit each."
        sc=dict(label="FLIP SCORECARD",title="Flips that hit their target",metric=f"{flips['reached']}/{flips['found']}",tone="up",
                note=f"Best: {name(catalog,flip[0])} +{short_gold(flip[4])} each" if flip else "GoldCandle flip finder, replayed on this week's prices",voice=voice)
        ep["scenes"].append(sc);optional.append(sc)
    elif flip:
        item,_,buy,target,profit=flip[:5];title=name(catalog,item)
        sc=dict(label="FLIP OF THE DAY",title=title,metric=f"+{short_gold(profit)}",tone="up",before=buy,after=target,icon_item=item,
                before_label=gold(buy),after_label=gold(target),before_key="SPOTTED AT",after_key="TARGET",
                # No price-history line here (Dec 19 polish): the item's period chart could fall while the flip itself went
                # from spotted to target, which read as a crash under "+66s". The two bars show the flip as it happened.
                note="Profit each after the auction house cut • reached its target",
                voice=[f"Flip of the day: {title}. Spotted at {speech_gold(buy)}, it hit its {speech_gold(target)} target.",
                       f"Today's flip: {title}. Spotted at {speech_gold(buy)}, it reached its {speech_gold(target)} target.",
                       f"Flip of the day: {title}, spotted at {speech_gold(buy)}. It hit the {speech_gold(target)} target."][shape(key,"flip",3)])
        ep["scenes"].append(sc);optional.append(sc)
    # 5. Crafting: the best margin at today's prices.
    craft=best_craft(r.get("crafts"),catalog)
    if craft:
        title=name(catalog,craft[0])
        sc=dict(label="TOP CRAFT",title=title,metric=f"+{short_gold(craft[4])}",tone="up",icon_item=craft[0],note=f"Profit per craft at today's prices, after the AH cut • {pct(craft[5],False)} margin",
                voice=[f"Best craft now: {title}, about {speech_gold(craft[4])} profit each.",
                       f"Today's best craft: {title}, about {speech_gold(craft[4])} profit each.",
                       f"Top craft today: {title}, about {speech_gold(craft[4])} profit each."][shape(key,"craft",3)])
        ep["scenes"].append(sc);optional.append(sc)
    # 5a. Daily only, and only on a day a cooldown craft pays (Kevin, Dec 21): a COOLDOWN PICK card with the materials and
    # their prices, the sale after the cut as two bars and the output's price line (Kevin: "more details ... graph with mats
    # prices and sell price"), plus one ticker line. When today's top craft is that same item, its card carries it instead.
    cooldown=None if weekly else cooldown_pick(r.get("cooldowns"),catalog)
    again=False
    if cooldown and yesterday:
        try:skip={str(x) for x in yesterday()}
        except Exception as e:print("yesterday's cooldown pick: not known,",type(e).__name__);skip=set()   # whatever it is, today's best goes out
        again=str(cooldown[1]) in skip
        if again:print("cooldown pick: yesterday's again,",name(catalog,cooldown[1]));cooldown=cooldown_pick(r.get("cooldowns"),catalog,skip)
    if cooldown:
        _,cd_item,secs,_,profit,cost,sell,_,_=cooldown[:9]
        cd_title=name(catalog,cd_item);hours=math.ceil(secs/3600-1e-9);after=cost+profit
        details=dict(before=cost,after=after,before_label=gold(cost),after_label=gold(after),before_key="MATERIALS",after_key="SELLS FOR",
                     spark=sparks.get(str(cd_item)),note=cooldown_note(cooldown,catalog,hours))
        craft_scene=next((s for s in ep["scenes"] if s.get("label")=="TOP CRAFT"),None)
        if craft_scene and craft and craft[0]==cd_item:
            craft_scene.update(details);craft_scene["voice"]+=" It is also worth a cooldown." if again else " It is also today's best cooldown."
        else:
            sc=dict(label="COOLDOWN PICK",title=cd_title,metric=f"+{short_gold(profit)}",tone="up",icon_item=cd_item,**details,
                    voice=[f"Cooldown pick: {cd_title}, about {speech_gold(profit)} per cooldown, or {speech_gold(per_day(profit,secs))} a day.",
                           f"{'Cooldown pick' if again else 'Best cooldown today'}: {cd_title}. Materials cost {speech_gold(cost)}, it sells for {speech_gold(after)} after the cut."][shape(key,"cooldown",2)])
            ep["scenes"].append(sc);optional.append(sc)
    # 5b. Daily only: one item on every US ruleset, Horde side (Kevin, Dec 21: yes to the cross-ruleset card).
    if not weekly and rulesets:
        skip={str(s["item"]) for s in ep["scenes"] if s.get("item")}|{str(x[0]) for x in (flip,craft) if x}
        try:sc=rulesets(skip)
        except (OSError,ValueError,KeyError,TypeError,IndexError) as e:print("no ruleset card:",e);sc=None
        if sc:ep["scenes"].append(sc);optional.append(sc)
    # 5c. Daily only, Hardcore's launch week (Feb 4 to 11, 2027; media/ROADMAP.md F1): the Hardcore item that moved most
    # since the doors opened.
    if not weekly and hardcore:
        skip={str(s.get("item") or s.get("ruleset_item") or "") for s in ep["scenes"]}
        try:sc=hardcore(skip)
        except (OSError,ValueError,KeyError,TypeError,IndexError) as e:print("no Hardcore card:",e);sc=None
        if sc:ep["scenes"].append(sc);optional.append(sc)
    # 5d. Daily only: the biggest 24-hour move on the EU PvP Horde house (media/ROADMAP.md F6).
    if not weekly and europe:
        skip={str(s.get("item") or s.get("ruleset_item") or "") for s in ep["scenes"]}
        try:sc=europe(skip)
        except (OSError,ValueError,KeyError,TypeError,IndexError) as e:print("no Europe card:",e);sc=None
        if sc:ep["scenes"].append(sc);optional.append(sc)
    # 5e. Daily only: the busiest item first seen on the house this week (media/ROADMAP.md F5).
    if not weekly and fresh:
        skip={str(s.get("item") or s.get("ruleset_item") or "") for s in ep["scenes"]}
        try:sc=fresh(skip)
        except (OSError,ValueError,KeyError,TypeError,IndexError) as e:print("no new-item card:",e);sc=None
        if sc:ep["scenes"].append(sc);optional.append(sc)
    # 5e2. Daily only, Darkmoon Faire week on Blizzard's posted dates (media/ROADMAP.md W11): the busiest Darkmoon deck or card.
    if not weekly and darkmoon:
        skip={str(s.get("item") or s.get("ruleset_item") or s.get("icon_item") or "") for s in ep["scenes"]}
        try:sc=darkmoon(skip)
        except (OSError,ValueError,KeyError,TypeError,IndexError) as e:print("no Darkmoon card:",e);sc=None
        if sc:ep["scenes"].append(sc);optional.append(sc)
    # 5f. Daily only, a day and a week after Blizzard's hotfixes, patch notes or class tuning: how our indexes moved
    # since the post (media/ROADMAP.md F2). Fenwick reads it (studio3d/show_script.py SEGMENT).
    if not weekly and after_patch:
        try:sc=after_patch()
        except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError) as e:print("no after-the-patch card:",e);sc=None
        if sc:ep["scenes"].append(sc);optional.append(sc)
    # 5g. Daily only, when herbs, ore and leather all moved the same way by 5%+ in seven days: the three gathered-material
    # indexes (media/ROADMAP.md F9). Fenwick reads it. GOLDCANDLE_GATHERING=off turns it off.
    if not weekly and gathering:
        try:sc=gathering()
        except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError) as e:print("no gathered-mats card:",e);sc=None
        if sc:ep["scenes"].append(sc);optional.append(sc)
    # 5h. Daily and weekly: an in-game event's dates and Blizzard's own highlights (Kevin, Dec 23: "mention in game wow events
    # ... when they start when they end important things to do in the event or things not to miss"; media/game_events.py).
    # The daily on the event's first day, the two days before its last and its last day, with its basket's biggest 24-hour
    # move; the weekly when the event runs, starts or ends that week. The first card cut when long. GOLDCANDLE_EVENTS=off.
    if event:
        skip={str(s.get("item") or s.get("ruleset_item") or s.get("icon_item") or "") for s in ep["scenes"]}
        try:sc=event(skip)
        except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError) as e:print("no in-game event card:",e);sc=None
        if sc:ep["scenes"].append(sc);optional.append(sc)
    # 6. Gold traded across the market.
    vol=r.get("volume") or {}
    if sales and positive(vol.get("perDay")):
        g=vol["perDay"]/10000;c=vol.get("change")
        voice=[f"Players traded {speech_amount(g)} gold a day{' this week' if weekly else ''}",
               f"{speech_amount(g)[:1].upper()+speech_amount(g)[1:]} gold changed hands a day{' this week' if weekly else ''}"][shape(key,"volume",2)]
        voice+=(f", {'up' if c>0 else 'down'} {speech_pct(c)} on {before}." if number(c) and abs(c)>=1 else f", about the same as {before}." if number(c) else ".")
        sc=dict(label="GOLD TRADED",title="Across the auction house",metric=f"{short_amount(g)}g",tone=tone(c) if number(c) and abs(c)>=1 else "gold",
                note=f"Gold traded per day{' • '+pct(c)+' vs '+before if number(c) else ''}",voice=voice)
        if consistent(vol.get("prevPerDay"),vol["perDay"],c):
            sc.update(before=vol["prevPerDay"],after=vol["perDay"],before_label=f"{short_amount(vol['prevPerDay']/10000)}g/day",
                      after_label=f"{short_amount(g)}g/day",before_key="LAST WEEK" if weekly else "DAY BEFORE",after_key="THIS WEEK" if weekly else "LAST 24H")
        ep["scenes"].append(sc);optional.append(sc)
    # 7. Weekly only: a new record high on a busy market.
    highs=[x for x in r.get("highs") or [] if isinstance(x,list) and len(x)>=6 and name(catalog,x[0]) and positive(x[1]) and positive(x[3]) and x[1]>x[3]]
    if weekly and highs:
        h=highs[0];title=name(catalog,h[0])
        sc=dict(label="RECORD HIGH",title=title,metric=short_gold(h[1]),tone="up",before=h[3],after=h[1],before_label=gold(h[3]),after_label=gold(h[1]),
                before_key="OLD RECORD",after_key="NEW RECORD",note=f"Highest daily close in {h[4]} days of data",spark=sparks.get(str(h[0])),
                voice=[f"{title} set a record high, closing at {speech_gold(h[1])}.",
                       f"New record high: {title} closed at {speech_gold(h[1])}.",
                       f"{title} closed at {speech_gold(h[1])}, a new record high."][shape(key,"high",3)])
        ep["scenes"].append(sc);optional.append(sc)
    # 8. Raid consumables (the raid prep episode covers them in depth on Tuesdays and Fridays).
    raid=r.get("raid") or {}
    if sales and number(raid.get("change")):
        c=raid["change"]
        sc=dict(label="RAID MARKET",title="Raid consumables sold",metric=pct(c),tone=tone(c),note=f"Flasks, elixirs and potions vs {before}",
                voice=[f"Raid consumable sales {moved(c)} from {before}.",
                       f"Raid consumable sales {moved(c)} {'from' if flat(c) else 'on'} {before}."][shape(key,"raidsales",2)],**raid_bars(raid))
        ep["scenes"].append(sc);optional.append(sc)
    # Priority when the narration runs long (highest first): the daily favours today's cooldown pick (it exists only on a
    # day one pays, and the live show airs it: Kevin, Dec 21), then the flip and craft; the weekly
    # the flip scorecard and the whole market's gold traded. The other side of the market always stays.
    # The IN-GAME EVENT card is last in both: the first one cut, never instead of a story.
    rank=["FLIP SCORECARD","GOLD TRADED","RECORD HIGH","TOP CRAFT","RAID MARKET","IN-GAME EVENT"] if weekly else ["HARDCORE WEEK","ALL RULESETS","COOLDOWN PICK","EUROPE","NEW THIS WEEK","DARKMOON CARDS","AFTER THE PATCH","GATHERED MATS","FLIP OF THE DAY","TOP CRAFT","GOLD TRADED","RAID MARKET","IN-GAME EVENT"]
    order=[s for label in reversed(rank) for s in optional if s["label"]==label]
    trim(ep,kind,order)
    if big:   # the other side's first mover isn't a story of its own that day
        aired={s.get("item") for s in ep["scenes"]};left=lambda rows:[x for x in rows if x[0] not in aired]
    else:left=lambda rows:rows[1:]
    ticker=ticker_rows(left(risers),catalog,4)+ticker_rows(left(fallers),catalog,4)
    if cooldown:ticker.insert(0,(f"COOLDOWN {name(catalog,cooldown[1]).upper()} +{short_gold(cooldown[4])}","up"))
    if not weekly and highs:ticker.insert(0,(f"RECORD HIGH {name(catalog,highs[0][0]).upper()} {gold(highs[0][1])}","up"))
    ep["ticker"]=ticker[:8]
    if len(ep["scenes"])<2:return None
    return sign_off(ep)
def raid_episode(r,catalog,key,ep,sparks):
    """Raid prep (Tue/Fri, from the daily recap): price of the raid basket, how much raiders bought, then the busiest
    flasks, elixirs and potions with today's price, and the herb mats behind them."""
    raid=r.get("raid") or {};change=raid.get("change")
    if r.get("salesKnown") is False or not number(change) or not positive(raid.get("soldPerDay")):return None
    # Sentence shapes (media/ROADMAP.md item 38): every card walks its shapes one per day with shape(), the same verified
    # figures in each, and no shape has more words than the line it replaced, so the show's timing budget still holds.
    lead=["Raid night shopping check.","Raid prep report.","Before raid night, here's your shopping list."][variant(key,3)]
    # A late one, up when the raid is on or over, never says "tonight" (studio3d/show_script.py not_tonight).
    over=live_day.raid_on(key,ep["snapshot"])
    if over:ep["raid_on"]=True
    idx=index_row(r,"raidprep")
    if idx:
        m=moved(idx[3])
        ep["scenes"].append(dict(compare("RAID PREP INDEX","Flasks, elixirs and potions",*idx[1:4],
            f"{lead} "+[f"Raid consumable prices {m} in 24 hours.",
                        f"In 24 hours, raid consumable prices {m}.",
                        f"Over 24 hours, raid prices {m}."][shape(key,"raidindex",3)],note="GoldCandle raid prep index, 24 hours"),index_id="raidprep"))
    units=raid["soldPerDay"]
    amt=speech_amount(units); Amt=amt[:1].upper()+amt[1:]
    if abs(change)>=1:
        way=f"{'up' if change>0 else 'down'} {speech_pct(change)} on the day before"
        said=[f"Raiders bought {amt} flasks, elixirs and potions, {way}.",
              f"{Amt} flasks, elixirs and potions sold, {way}.",
              f"Raid sales: {amt} flasks, elixirs and potions, {way}."][shape(key,"raidunits",3)]
    else:
        said=[f"Raiders bought {amt} flasks, elixirs and potions, about the same as the day before.",
              f"{Amt} flasks, elixirs and potions sold, about the same as the day before.",
              f"Raid sales held: {amt} flasks, elixirs and potions, like the day before."][shape(key,"raidunits",3)]
    ep["scenes"].append(dict(label="RAID CONSUMABLES",title="Sold in the last 24 hours",metric=f"{short_amount(units)}",tone=tone(change),
        note=f"Flasks, elixirs and potions • {pct(change)} vs the day before",
        voice=("" if idx else lead+" ")+said,**raid_bars(raid)))
    rows=[x for x in raid.get("rows",[]) if isinstance(x,list) and len(x)>=4 and name(catalog,x[0]) and positive(x[2])]
    # Busiest first by gold spent (the collector's order): what raiders actually buy, with today's price. Each place on the
    # list walks its shapes from its own start, so the three items of one show are not read the same way either.
    if more_info() and len(rows)>=2:
        ep["scenes"].append(raid_list(rows[:3],catalog,idx,key,over))
        rows_said=[]
    else:
        rows_said=rows[:3]
    for k,(item,sold,price,c) in enumerate(rows_said):
        nm=name(catalog,item);g=speech_gold(price)
        if number(c) and abs(c)>=1:
            move=f"{'up' if c>0 else 'down'} {speech_pct(c)}{'' if idx else ' in 24 hours'}"
            said=[f"{nm}: {g}, {move}.",f"{nm}, {move}: {g}.",f"{move[:1].upper()+move[1:]}, {nm}: {g}."][shape(key,f"shop{k}",3)]
        else:   # name and price only: no shorter wording reads differently, so this one keeps its single shape
            said=f"{nm}: {g}."
        ep["scenes"].append(dict(label="SHOPPING LIST",title=nm,metric=short_gold(price),price=price,tone=tone(c) if number(c) else "gold",icon_item=item,
            note=f"{sold:,.0f} sold/day"+(f" • {pct(c)} in 24h" if number(c) else ""),spark=sparks.get(str(item)),
            voice=said))
    herbs=index_row(r,"herbs")
    if herbs and abs(herbs[3])>=3:
        m=moved(herbs[3])
        sc=dict(compare("ALCHEMY MATS","Herb index",*herbs[1:4],[f"Herbs, the mats behind them, {m}.",
            f"The herbs behind them {m}.",f"Herb prices {m}."][shape(key,"herbs",3)],note="GoldCandle herb index, 24 hours"),index_id="herbs")
        ep["scenes"].append(sc)
    trim(ep,"raid",[s for s in ep["scenes"] if s["label"]=="ALCHEMY MATS"]+[s for s in ep["scenes"][::-1] if s["label"]=="SHOPPING LIST" and not s.get("rows")][:1])
    ep["ticker"]=[(f"{name(catalog,x[0]).upper()} {gold(x[2])}",tone(x[3]) if number(x[3]) else "gold") for x in rows[3:9]]
    if len(ep["scenes"])<2:return None
    return sign_off(ep)
def raid_list(rows,catalog,idx,key,over=False):
    """One SHOPPING LIST card with the busiest raid consumables and today's price each (Kevin, Dec 23: the show named one
    flask of the three). Grix's call on it goes by the raid prep index, the move of the whole basket."""
    parts=[]
    for item,sold,price,c in rows:
        parts.append(f"{name(catalog,item)}, {speech_gold(price)}")
    c=idx[3] if idx else None
    return dict(label="SHOPPING LIST",title="Raid shopping list" if over else "Tonight's shopping list",metric=f"TOP {len(rows)}",tone=tone(c) if number(c) else "gold",
                note=("Busiest first" if not number(c) else f"Raid prep index {pct(c)} in 24h • busiest first"),
                rows=[dict(item=item,key=name(catalog,item),label=gold(price),value=float(price),nobar=True,tone=(tone(ch) if number(ch) and abs(ch)>=1 else None))
                      for item,sold,price,ch in rows],
                voice=["Busiest on the list: ","Top of the list: ","Raiders buy most: "][shape(key,"shoplist",3)]+"; ".join(parts)+".")
def alert_window(now):
    """Alerts start from 4 PM and before 8 PM Eastern."""
    return ALERT_FROM<=now.astimezone(ET).hour<ALERT_UNTIL
def alert_move(market,listed,avg,sold):
    """Percent away from the 7-day average when a price qualifies for an alert, else None."""
    if not all(number(x) for x in (market,listed,avg,sold)) or min(market,avg)<10000 or listed<10 or sold<ALERT_SOLD or market*sold<ALERT_TRADED:return None
    c=(market/avg-1)*100
    return c if abs(c)>=ALERT_MOVE else None
def alert_held(hours,hour,c):
    """The same alert would have qualified at each of the ALERT_HOLD hourly snapshots before this one, in the same direction.
    hours: h64 rows [hour, lowest, market, listed, ., sold, ...]; the average and sales are the collector's own (7 days, 24 h)."""
    for at in range(hour-ALERT_HOLD,hour):
        week=[r for r in hours if at-168<r[0]<=at]
        if not week or week[-1][0]!=at or any(len(r)<6 or not number(r[2]) for r in week):return False
        was=alert_move(week[-1][2],week[-1][3],sum(r[2] for r in week)/len(week),sum(r[5] or 0 for r in week if r[0]>at-24))
        if was is None or (was>0)!=(c>0):return False
    return True
def alert_trail(hours,hour,market,avg,c):
    """How an alert's move built up, from the item's own hourly rows (h64: [hour, lowest, market, listed, ., sold, ...]).
    Returns the PRICE TRAIL line, its card note and sparkline, and a "busy" clause (sales against a normal day this week),
    or None when the rows don't cover the last day. Only counted facts: the price a day ago, how many hours in a row the
    price has sat at least ALERT_MOVE percent from its average in the same direction, and whether it is the week's high or
    low. No cause and no forecast (media/AI_HANDOFF.md rule 1)."""
    rows={r[0]:r for r in hours if isinstance(r,list) and len(r)>=6 and number(r[2])}
    if hour not in rows or hour-24 not in rows:return None
    day_ago=rows[hour-24][2]
    if not positive(day_ago):return None
    run=0
    for at in range(hour,hour-168,-1):
        r=rows.get(at)
        if not r:break
        week=[rows[h][2] for h in range(at-167,at+1) if h in rows]
        base=sum(week)/len(week)
        move=(r[2]/base-1)*100
        if abs(move)<ALERT_MOVE or (move>0)!=(c>0):break
        run+=1
    week=[rows[h] for h in range(hour-167,hour+1) if h in rows]
    hi=max(r[2] for r in week);lo=min(r[2] for r in week)
    up=c>0;side="above" if up else "below"
    said=[f"A day ago it was {speech_gold(day_ago)}."]
    if run>=2:said.append(f"It's been at least {ALERT_MOVE} percent {side} its average for {run} hours straight.")
    if up and market>=hi:said.append("This is its highest price of the week.")
    elif not up and market<=lo:said.append("This is its lowest price of the week.")
    note=f"A day ago {gold(day_ago)}"+(f" • {run} h in a row {ALERT_MOVE}%+ {side} average" if run>=2 else "")
    out=dict(voice=" ".join(said),note=note,day_ago=day_ago,spark=[rows[h][2] for h in range(hour-23,hour+1) if h in rows])
    # sales in the last day against a normal day this week (the week's hourly sales, a day's worth): said only when it
    # stands out, as a whole number of times or "about half"
    sold_day=sum(rows[h][5] or 0 for h in range(hour-23,hour+1) if h in rows)
    days=len(week)/24
    if days>=3:
        normal=sum(r[5] or 0 for r in week)/days
        if normal>0:
            x=sold_day/normal
            if x>=1.8:
                n=round(x);out.update(busy="twice a normal day" if n==2 else f"about {n} times a normal day",busy_note=f"{n}x a normal day's sales")
            elif x<=0.6:out.update(busy="about half a normal day" if x>=0.4 else "well under a normal day",busy_note="slower than a normal day")
    return out
def alert_episode(latest,catalog,key,now,history_loader=None,recent=()):
    stamp=latest.get("t")
    if not number(stamp) or not 0<=now.timestamp()-stamp<=3*3600:return None
    candidates=[]
    for item,row in latest.get("items",{}).items():
        if not isinstance(row,list) or len(row)<7 or not name(catalog,item):continue
        _,market,listed,_,_,avg,sold=row[:7]
        c=alert_move(market,listed,avg,sold)
        if c is None:continue
        if str(item) in recent:print("alerted in the last",ALERT_REPEAT_DAYS,"days:",name(catalog,item));continue
        candidates.append((abs(c),item,market,avg,c,sold,listed))
    if not candidates:return None
    candidate=None;shards={};hours=[]
    for row in sorted(candidates,reverse=True):
        _,item,market,avg,c,sold,listed=row
        hours=[]
        if history_loader:
            at=int(item)%64
            if at not in shards:shards[at]=history_loader(at)
            shard=shards[at]
            hours=(shard.get("items",{}).get(str(item)) or {}).get("h",[])
            # The latest table retains recently seen items; verify this item's price is from this snapshot.
            if not hours or hours[-1][0]!=int(stamp)//3600 or hours[-1][2]!=market:continue
            if not alert_held(hours,int(stamp)//3600,c):continue
        candidate=row;break
    if candidate is None:return None
    _,item,market,avg,c,sold,listed=candidate
    title=name(catalog,item);ep=base_episode("alert",key,stamp)
    # Sentence shapes (media/ROADMAP.md item 38): the same figures each day, never more words than the first shape.
    p,side,now_g,avg_g,n_sold,n_listed=speech_pct(c),"above" if c>0 else "below",speech_gold(market),speech_gold(avg),f"{sold:,.0f}",f"{listed:,.0f}"
    # Kevin, Dec 23 ("the script seems very basic, no analysis no stats othrr that repeating that one item went up 193% 2 or
    # 3 timed"): the hook says the percent once; the lines after it say what the percent doesn't. The price against its
    # usual price, how the move built up hour by hour (alert_trail, from the same h64 history the alert was checked on),
    # and how busy the market is against a normal day. Every figure is the collector's own or counted from its hours.
    watch=[f"Market alert. {title} trades at {now_g}. Its usual price this week is {avg_g}.",
           f"Market alert: {title} is at {now_g}, against a usual {avg_g} this week.",
           f"Price alert. {title} is at {now_g}; this week it usually sells for {avg_g}."][shape(key,"alert",3)]
    trail=alert_trail(hours,int(stamp)//3600,market,avg,c) if hours else None
    busy=f", {trail['busy']}" if trail and trail.get("busy") else ""
    activity=[f"About {n_sold} sold in the last twenty four hours{busy}, with {n_listed} listed now.",
              f"About {n_sold} sold in the last twenty four hours{busy}; {n_listed} listed now.",
              f"{n_listed} listed now, after about {n_sold} sold in the last twenty four hours{busy}."][shape(key,"activity",3)]
    ep["scenes"]=[compare("PRICE WATCH",title,avg,market,c,watch,price=True,note="Now vs its 7-day average")]
    if trail:
        # the card: a day ago against now, with the last day's hourly prices as its line (no second "193%" on screen)
        sc=compare("PRICE TRAIL",title,trail["day_ago"],market,(market/trail["day_ago"]-1)*100,trail["voice"],price=True,
                   spark=trail["spark"],note=trail["note"])
        sc.update(before_key="A DAY AGO",after_key="MARKET NOW",strap_title=f"{title}, the last day");ep["scenes"].append(sc)
    ep["scenes"]+=[dict(label="MARKET ACTIVITY",title=title,metric=f"{sold:,.0f} sold",tone="gold",
            note=f"Estimated sales in the last 24 hours • {listed:,.0f} listed now"+(f" • {trail['busy_note']}" if trail and trail.get("busy_note") else ""),
            voice=activity,
            # Kevin, Dec 22 ("can we add visual for the alersts also"): sold and listed as two bars, the figures the voice says
            rows=[dict(key="SOLD IN 24H",label=f"{sold:,.0f}",value=float(sold),best=True),dict(key="LISTED NOW",label=f"{listed:,.0f}",value=float(listed))])]
    # Has it jumped like this before, and did what shares its recipes move too (media/alert_context.py, ROADMAP A2 and A3)
    if hours:
        def rows_of(i):
            if int(i)%64 not in shards:shards[int(i)%64]=history_loader(int(i)%64)
            return (shards[int(i)%64].get("items",{}).get(str(i)) or {}).get("h",[])
        daily=(shards[int(item)%64].get("items",{}).get(str(item)) or {}).get("d",[])
        ep["scenes"]+=alert_context.scenes(item,title,c,ALERT_MOVE,latest,int(stamp)//3600,daily,rows_of,lambda i:name(catalog,i),lambda x:speech_pct(abs(x)),average=avg)
    ep["scenes"][0]["before_key"]="7D AVERAGE";ep["scenes"][0]["after_key"]="MARKET NOW"
    ep["ticker"]=[(f"7D AVG {gold(avg)}","gold"),(f"NOW {gold(market)}",tone(c)),(f"SOLD 24H {sold:,.0f}","gold"),(f"LISTED {listed:,.0f}","gold")]
    ep["item"]=ep["scenes"][0]["item"]=item;return sign_off(ep)
def news_ticker(ep,recap,catalog,daily_key,now):
    """Market wire for a Blizzard news episode (Dec 19 accuracy review: it scrolled "GOLDCANDLE MARKET NEWS" over and
    over). The post's own headline, then the latest verified daily recap: the GoldCandle 100 move and the top movers,
    in the daily ticker's own wording so a show with both desks lists each mover once. Nothing is shown from a recap
    that fails its checks; then the wire carries the headline alone."""
    who="PLAYERS" if ep.get("player_news") else "WOWHEAD" if ep.get("scenes") and ep["scenes"][0].get("label")=="WOWHEAD REPORTS" else "BLIZZARD"
    rows=[(f"{who}: {str(ep['scenes'][0].get('title','')).upper()}","gold")] if ep.get("scenes") and ep["scenes"][0].get("title") else []
    try:
        if recap is None:raise ValueError("no recap")
        check_recap(recap,"daily",daily_key,now)
    except (ValueError,KeyError,TypeError):return rows
    market=index_row(recap,"gl100")
    if market:rows.append((f"GOLDCANDLE 100 {pct(market[3])} IN 24H",tone(market[3])))
    risers=valid_movers(recap.get("risers"),catalog,1);fallers=valid_movers(recap.get("fallers"),catalog,-1)
    movers=[x for pair in zip(risers[:3],fallers[:3]) for x in pair]+risers[len(fallers[:3]):3]+fallers[len(risers[:3]):3]
    rows+=ticker_rows(movers,catalog,6)
    return rows[:8]
def screen_text(s):
    """Written copy shows figures the way the screen does: '44 percent' -> '44%', 'one hundred index' -> '100 index'."""
    s=re.sub(r"(\d[\d.,]*) percent",r"\1%",s)
    return s.replace("one hundred index","100 index").replace("GoldCandle one hundred","GoldCandle 100").replace("twenty four hours","24 hours")
def metadata(ep):
    from render import uses_presenter
    experimental = uses_presenter()
    disclosure = "AI-generated cartoon presenter and synthetic narration." if experimental else "Synthetic narration (AI voice)."
    story=ep["scenes"][0];kind=ep["kind"]
    import thumbnail;title=thumbnail.title(ep)
    where="US PvP: Horde, Alliance and Blackwater" if kind=="gap" else "US PvP Horde"
    first=f"{ep['type'].title()} • {where} • {ep['date']} ({ep['period']})."
    board=any(s.get("label")=="INDEX BOARD" for s in ep["scenes"])   # it opens with the index's own line: not twice in the copy
    detail=screen_text(" ".join(s.get("copy") or s["voice"] for s in ep["scenes"] if not (board and s.get("label")=="MARKET INDEX")))
    if kind=="news":
        wh=ep.get("wowhead") or []
        if ep.get("blizzard"):detail+=f"\nFull official post from Blizzard: {ep['blizzard']}"
        elif ep.get("player_news"):detail+="\nReported by "+" and ".join(f"{r['site']}: {r['link']}" for r in ep["reports"])
        elif ep.get("post_ids") or not wh:detail+=f"\nFull official post from Blizzard: {ep['source']}"
        # Wowhead's reports are credited and linked; the show tells them in GoldCandle's own words (media/wowhead.py).
        if wh:detail+="\nNews reported by Wowhead (wowhead.com), thank you: "+" ".join(wh)
    # Kevin, Dec 21: say which show it is and tune the copy for search. The show and its hook first (the part YouTube
    # shows before "more"), the show's own fixed lines (media/shows.py), then the episode, the links and the hashtags.
    import shows;sk=shows.kind_of(ep);show=shows.name(sk);hook=thumbnail.hook(ep)["headline"];hook=hook[:1].upper()+hook[1:]
    hook+="" if hook[-1:] in ".!?…" else "."
    about=shows.show(sk)["about"]
    desc=(f"{show} | {hook}\n{about}\n\n{first}\n{detail}\nMarket values and sales estimates; prices vary by auction house.\n\n"
          f"Track prices, charts and alerts with GoldCandle on Android: {PLAY}\nRecaps: {RECAP}\nEvery GoldCandle show: {shows.CHANNEL}\nGoldCandle Weekly, the podcast, on Spotify: {shows.PODCAST}\n{disclosure} Independent fan project.\n\n{shows.hashtags(sk)}")
    item=[str(story.get("title",""))] if kind in ("daily","weekly","alert","gap") and story.get("title") else []
    tags=shows.tags(sk,item)
    metric=f"{story['metric'].lower()} on {story['before_key'].title()}" if kind=="gap" else story["metric"]
    tiktok=f"{first} {story['title']}: {metric}. Track your auction house — search GoldCandle on Google Play. {disclosure} #WoWForever #AuctionHouse #GoldCandle"
    day=dt.date.fromisoformat(ep["key"][:10]);local=dt.datetime.combine(day,dt.time(12 if kind=="weekly" else 17 if kind in ("alert","raid","news") else 19),ET)
    if live_day.live(kind,ep["key"]):local=live_day.start(kind,ep["key"]).astimezone(ET)   # as soon as it is finished
    elif ep["source"]==EARLY_SOURCE:local=release.weekly_public(ep["key"]).astimezone(ET)
    return {**({"player_news":True} if ep.get("player_news") else {}),"episode_id":ep["filename"],"source":ep["source"],"data_timestamp_utc":dt.datetime.fromtimestamp(ep["snapshot"],UTC).isoformat(),"proposed_publish_at":local.isoformat(),"youtube":{"title":title,"description":desc,"tags":tags,"language":"en","made_for_kids":False},"tiktok":{"caption":tiktok,"language":"en","own_brand":True,"synthetic_narration":True,"ai_generated_content_label":True},"thumbnail":thumbnail.hook(ep),"alert_item":ep.get("item"),"approval_required":True,"publication_status":"awaiting_review","play_store":PLAY}
def main():
    p=argparse.ArgumentParser();p.add_argument("--kind",choices=["daily","weekly","alert","raid","news","gap"],required=True);p.add_argument("--key");p.add_argument("--manual",action="store_true");p.add_argument("--out",type=pathlib.Path,default=pathlib.Path("media-output"));p.add_argument("--fixtures",type=pathlib.Path);p.add_argument("--now");p.add_argument("--capture",type=pathlib.Path);p.add_argument("--plan-only",action="store_true")
    # The French weekly (media/french.py, Kevin Dec 23): the same week in French, key <reset day>-fr. Only with --kind weekly.
    # The weeklies made for the Tuesday maintenance (Kevin, Dec 24): the early week's file (media/weekly_early.py), read in
    # place of the published reset-to-reset recap. Without it a weekly reads the published one, as before.
    p.add_argument("--recap",type=pathlib.Path)
    # The daily and raid prep from Dec 25 (media/live_day.py): the 24 hours up to the newest snapshot, in place of the published
    # recap that ends at 7 AM Toronto. Without it they read the published one, as before.
    p.add_argument("--live",type=pathlib.Path)
    p.add_argument("--lang",choices=["en","fr"],default="en");args=p.parse_args()
    if args.recap and args.kind!="weekly":raise ValueError("--recap is only for the weekly")
    if args.live and args.kind not in ("daily","raid"):raise ValueError("--live is only for the daily and raid prep")
    early=json.loads((args.recap or args.live).read_text()) if args.recap or args.live else None
    if early is not None and early.get("live" if args.live else "early") is not True:raise ValueError("--recap takes an early week's file, --live a live day's")
    now=dt.datetime.fromisoformat(args.now).astimezone(UTC) if args.now else dt.datetime.now(UTC);key=args.key or key_for(args.kind,now)
    # Valid ISO date only; prevents path traversal from dispatch inputs.
    # A Wowhead story's news Short is keyed by its day and Wowhead's news id (2026-12-21-w384317, media/wowhead.py).
    wh_key=args.kind=="news" and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}-w\d{1,9}",key))
    if dt.date.fromisoformat(key[:10]).isoformat()!=key[:10] or (len(key)!=10 and not wh_key):raise ValueError("invalid key")
    # The show's own day is its key's day, not today's (Dec 23: the Dec 22 weekly was still waiting behind news Shorts at
    # midnight UTC, and from then on "Wednesday" kept it from ever being made). A late show is still made (Kevin, Dec 19).
    if not args.manual and args.kind in ("weekly","raid") and (dt.date.fromisoformat(key[:10]).weekday() not in ((RESET_WEEKDAY,) if args.kind=="weekly" else (1,4))):print("No episode scheduled today");return
    if args.kind=="alert" and key!=key_for("alert",now):raise ValueError("historical price watches require a historical snapshot")
    if args.kind=="alert" and not args.manual and not alert_window(now):print("Alerts start between 4 PM and 8 PM Eastern");return
    if not args.manual and early is None and args.kind not in ("alert","news") and key!=key_for(args.kind,now) and not (args.kind=="gap" and live_day.is_open("gap",key,now)):print("Event outside current period; skipped");return
    if args.kind=="news" and not wh_key and key!=key_for("news",now):raise ValueError("news episodes are made the same UTC day")
    if args.lang=="fr":
        import french
        if args.kind!="weekly":raise ValueError("only the weekly has a French episode")
        if not french.on():print("The French weekly is off (GOLDCANDLE_FRENCH_WEEKLY); nothing planned");return
        get=lambda f:json.loads((args.fixtures/f).read_text()) if args.fixtures else fetch(f)
        catalog=get("items.json")
        ep=french.weekly_episode(early or get(f"recap/{HOUSE}/weekly-{key}.json"),catalog,key,now,args.manual)
        if ep:
            add_candles(ep,lambda shard:get(f"h64/{HOUSE}/{shard}.json"))   # its real hours, so "son plus haut de la semaine" and the call are checked like the English ones
            add_index_charts(ep,lambda:get(f"index/{HOUSE}.json"))
        return finish(ep,args,french.metadata)
    if args.kind=="gap":
        import faction_gap as fg
        if key!=key_for("gap",now) and not live_day.is_open("gap",key,now):raise ValueError("a faction gap episode compares the houses now; no past days")
        if not args.manual and dt.date.fromisoformat(key).weekday()!=fg.WEEKDAY:print("No episode scheduled today");return
    source=f"latest/{HOUSE}.json" if args.kind=="alert" else f"recap/{HOUSE}/{'daily' if args.kind=='raid' else args.kind}-{key}.json"
    get=lambda f:json.loads((args.fixtures/f).read_text()) if args.fixtures else fetch(f)
    if args.kind=="news":
        import news
        import wowhead
        forum=lambda f:json.loads((args.fixtures/("forum-"+f.replace("/","_"))).read_text()) if args.fixtures else news.fetch(f)
        catalog=get("items.json");prices=get(f"latest/{HOUSE}.json").get("items",{})
        import player_news,more_news
        if player_news.KEY.match(key):
            # Player News (Kevin, Dec 26; media/player_news.py): the story is looked up again, by the same rules, right before it is made.
            raw=(lambda url:(args.fixtures/f"feed-{next(s for s,u in player_news.FEEDS.items() if u==url).lower().replace(' ','-')}.xml").read_bytes()) if args.fixtures else wowhead.fetch
            story=next((s for s in player_news.stories(player_news.read(raw),now,news.catalog_names(catalog)) if s["key"]==key),None)
            try:recap=get(f"recap/{HOUSE}/daily-{key_for('daily',now)}.json")
            except (OSError,ValueError):recap=None
            ep=story and player_news.episode(story,recap,now,base_episode,raid_bars)
        elif (wh_key or not args.manual) and more_news.on():
            # Kevin, Jan 1 2027: "More news" (media/more_news.py): one Short per Blizzard post, keyed like Wowhead's stories, so
            # the day's own key has nothing left to make. GOLDCANDLE_MORE_NEWS=off: the rules below.
            if not wh_key:print("Each Blizzard post has its own Short (media/more_news.py)");return finish(None,args)
            try:items=wowhead.parse((args.fixtures/"wowhead-forever.xml").read_bytes() if args.fixtures else wowhead.fetch())
            except (OSError,ValueError,SyntaxError) as e:items=[];print("SOURCE DOWN: wowhead",e)   # Blizzard's own posts still get theirs (a broken feed is a SyntaxError)
            try:tracker=forum(news.TRACKER)
            except (OSError,ValueError) as e:tracker=None;print("SOURCE DOWN: blizzard-forum",e)
            load_post=(lambda pid:news.load_post(pid,forum)) if args.fixtures else more_news.live_post
            def saved(s):
                page=args.fixtures/f"wowhead-article-{wowhead.key(s)}.html";return wowhead.article_parts(page.read_text()) if page.exists() else None
            # looked up again, by the same rules, right before it is made
            story=next((s for s in more_news.due_stories(tracker,load_post,items,saved if args.fixtures else more_news.live_article,now,news.catalog_names(catalog)) if s["key"]==key),None)
            ep=story and more_news.episode(story,catalog,prices,base_episode,speech_gold,tracker,load_post,shape)
        elif wh_key:
            # One Short for one WoW Forever announcement Wowhead reported (Kevin, Dec 21; media/wowhead.py). The forum is
            # only read to drop hotfix write-ups its own show covers: if it's down, that's named and the Short still goes.
            feed=(args.fixtures/"wowhead-forever.xml").read_bytes() if args.fixtures else wowhead.fetch()
            try:tracker=forum(news.TRACKER)
            except (OSError,ValueError) as e:tracker=None;print("SOURCE DOWN: blizzard-forum",e)
            story=wowhead.find(wowhead.parse(feed),key,now,news.forum_has_post(tracker,dt.date.fromisoformat(key[:10])))
            # Kevin, Dec 23: the story's own article lists every change; it is read too (wowhead.article_parts).
            article=None
            if story:
                page=args.fixtures/f"wowhead-article-{key}.html" if args.fixtures else None
                try:article=wowhead.article_parts(page.read_text() if page else wowhead.fetch_article(story["link"])) if (page is None or page.exists()) else None
                except (OSError,ValueError) as e:print("SOURCE DOWN: wowhead-article",key,e)
                # a page with no post text means Wowhead changed its page layout: that is named, so it gets fixed
                if article is not None and not article[0]:print("SOURCE DOWN: wowhead-layout",key,"the article page has no post text we can read (WH.markup.printHtml missing)");article=None
            ep=story and news.wowhead_episode(story,catalog,prices,key,base_episode,speech_gold,tracker,lambda pid:news.load_post(pid,forum),article=article)
            if story and not ep:print(f"SOURCE DOWN: wowhead-changes {key}: the story is about a change but lists none we can read, so no Short was made")
        else:ep=news.news_episode(forum(news.TRACKER),lambda pid:news.load_post(pid,forum),catalog,prices,key,now,base_episode,gold,speech_gold,shape=shape)
        # Newest changes stay; later ones drop if the narration runs past the news budget.
        if ep:
            # Every listed change is said (Kevin, Dec 23), so a full list isn't trimmed to the usual news length.
            if not ep.get("full_list"):trim(ep,"news",ep["scenes"][:0:-1])
            sign_off(ep)
            try:recap=get(f"recap/{HOUSE}/daily-{key_for('daily',now)}.json")
            except (OSError,ValueError):recap=None
            ep["ticker"]=news_ticker(ep,recap,catalog,key_for("daily",now),now)
        return finish(ep,args)
    if args.kind=="gap":
        houses={s:fg.HOUSES["pvp"][s] for s in ("alliance","horde","blackwater")};snaps={s:get(f"latest/{h}.json") for s,h in houses.items()};shards={}
        def in_snapshot(side,item,row):
            at=(houses[side],int(item)%64)
            if at not in shards:shards[at]=get(f"h64/{at[0]}/{at[1]}.json")
            hours=(shards[at].get("items",{}).get(str(item)) or {}).get("h",[])
            return bool(hours) and hours[-1][0]==int(snaps[side]["t"])//3600 and hours[-1][2]==row[1]
        catalog=get("items.json")
        ep=fg.episode(snaps,catalog,key,now,base_episode,dict(name=name,gold=gold,short_gold=short_gold,speech_gold=speech_gold),in_snapshot=in_snapshot)
        add_item_info(ep,catalog,get)
        return finish(ep and sign_off(ep),args)
    recent=()
    if args.kind=="alert" and not args.fixtures:
        import alert_history
        recent=alert_history.items(key,ALERT_REPEAT_DAYS)
        if recent is None:print("Could not check the last alerts; trying again next time");return
    data=early or get(source); catalog=get("items.json")
    last=picked=None
    if args.kind=="daily":   # yesterday's daily, downloaded once, and only when something asks for it
        import track_record
        saved=args.fixtures and args.fixtures/"last-show.json"
        last=functools.cache((lambda:json.loads(saved.read_text()) if saved.exists() else None) if args.fixtures else lambda:track_record.last_show(key))
        picked=lambda:track_record.cooldowns(last())
    ep=alert_episode(data,catalog,key,now,lambda shard:get(f"h64/{HOUSE}/{shard}.json"),recent) if args.kind=="alert" else recap_episode(data,catalog,args.kind,key,now,args.manual,rulesets=ruleset_card(get,catalog,now) if args.kind=="daily" else None,hardcore=hardcore_card(get,catalog,now) if args.kind=="daily" else None,europe=europe_card(get,now) if args.kind=="daily" else None,fresh=new_card(get,catalog,now) if args.kind=="daily" else None,darkmoon=darkmoon_card(get,catalog,now) if args.kind=="daily" else None,
                       after_patch=after_patch_card(get,now,(lambda f:json.loads((args.fixtures/("forum-"+f.replace("/","_"))).read_text())) if args.fixtures else None) if args.kind=="daily" else None,
                       gathering=gathering_card(get,now) if args.kind=="daily" else None,
                       event=event_card(get,catalog,key,args.kind,now) if args.kind in ("daily","weekly") else None,yesterday=picked)
    if args.kind=="daily":   # Grix's track record (media/track_record.py): yesterday's call and its price since, or nothing
        track_record.attach(ep,key,lambda item:(get(f"h64/{HOUSE}/{int(item)%64}.json").get("items",{}).get(str(item)) or {}).get("h",[]),short_gold,last,None if args.fixtures else lambda:track_record.earlier_calls(key))
    add_candles(ep,lambda shard:get(f"h64/{HOUSE}/{shard}.json"))
    if args.kind in ("daily","alert"):   # what else moved with the jump, for the headline, or nothing (media/reason.py, ROADMAP P30c)
        import reason,news
        forum=(lambda f:json.loads((args.fixtures/("forum-"+f.replace("/","_"))).read_text())) if args.fixtures else news.fetch
        reason.attach(ep,lambda item:(get(f"h64/{HOUSE}/{int(item)%64}.json").get("items",{}).get(str(item)) or {}).get("h",[]),
                      lambda:reason.recent_posts(now,forum,news.TRACKER,news))
    add_raid_bill(ep,lambda shard:get(f"h64/{HOUSE}/{shard}.json"))
    if args.kind!="alert":add_index_charts(ep,lambda:get(f"index/{HOUSE}.json"))
    add_item_info(ep,catalog,get)
    return finish(ep,args)
def ruleset_card(get,catalog,now):
    """The daily's ALL RULESETS scene from the four US Horde houses (media/rulesets.py), re-read from the hourly history."""
    import rulesets as rs
    def card(skip):
        snaps={k:get(f"latest/{h}.json") for k,_,h in rs.RULESETS};house={k:h for k,_,h in rs.RULESETS};shards={}
        def in_snapshot(k,item,row):
            at=(house[k],int(item)%64)
            if at not in shards:shards[at]=get(f"h64/{at[0]}/{at[1]}.json")
            hours=(shards[at].get("items",{}).get(str(item)) or {}).get("h",[])
            return bool(hours) and hours[-1][0]==int(snaps[k]["t"])//3600 and hours[-1][2]==row[1]
        return rs.scene(snaps,catalog,now,dict(name=name,gold=gold,speech_gold=speech_gold),in_snapshot=in_snapshot,skip=skip)
    return card
def hardcore_card(get,catalog,now):
    """The daily's HARDCORE WEEK scene (media/hardcore.py) from the US Hardcore house that meta.json lists, or None outside
    Hardcore's launch week (no extra files are read then)."""
    import hardcore as hc
    if not hc.day(now):return None
    def card(skip):
        found=hc.house(get("meta.json"))
        if not found:print("no Hardcore house in meta.json yet");return None
        hid,_=found;shards={}
        def history(item):
            at=int(item)%64
            if at not in shards:shards[at]=get(f"h64/{hid}/{at}.json")
            return (shards[at].get("items",{}).get(str(item)) or {}).get("h",[])
        return hc.scene(get(f"latest/{hid}.json"),history,catalog,now,dict(name=name,gold=gold,speech_gold=speech_gold),skip=skip)
    return card
def europe_card(get,now):
    """The daily's EUROPE scene (media/europe.py) from eu/latest/113.json, its EU item names and its hourly history."""
    import europe as eu
    def card(skip):
        cat=get(eu.PREFIX+"items.json");shards={}
        def history(item):
            at=int(item)%64
            if at not in shards:shards[at]=get(f"{eu.PREFIX}h64/{eu.HOUSE}/{at}.json")
            return (shards[at].get("items",{}).get(str(item)) or {}).get("h",[])
        return eu.scene(get(f"{eu.PREFIX}latest/{eu.HOUSE}.json"),history,cat,now,dict(name=name,gold=gold,speech_gold=speech_gold),skip=skip)
    return card
def new_card(get,catalog,now):
    """The daily's NEW THIS WEEK scene (media/new_items.py) from new/113.json and latest/113.json. A missing new/ file
    (before the collector writes it) makes no card."""
    import new_items as ni
    def card(skip):
        shards={}
        def history(item):
            at=int(item)%64
            if at not in shards:shards[at]=get(f"h64/{ni.HOUSE}/{at}.json")
            return (shards[at].get("items",{}).get(str(item)) or {}).get("h",[])
        return ni.scene(get(f"new/{ni.HOUSE}.json"),get(f"latest/{ni.HOUSE}.json"),history,catalog,now,dict(name=name,gold=gold,speech_gold=speech_gold),skip=skip)
    return card
def darkmoon_card(get,catalog,now):
    """The daily's DARKMOON CARDS scene (media/darkmoon.py) from latest/113.json, or None off the Faire's Blizzard-posted
    days (no extra files are read then)."""
    import darkmoon as dm
    event=dm.calendar()
    if not (dm.enabled() and dm.on(now,event)):return None
    def card(skip):
        shards={}
        def history(item):
            at=int(item)%64
            if at not in shards:shards[at]=get(f"h64/{dm.HOUSE}/{at}.json")
            return (shards[at].get("items",{}).get(str(item)) or {}).get("h",[])
        return dm.scene(get(f"latest/{dm.HOUSE}.json"),history,catalog,now,dict(name=name,gold=gold,speech_gold=speech_gold),event,skip=skip)
    return card
def after_patch_card(get,now,forum=None):
    """The daily's AFTER THE PATCH scene (media/after_patch.py) from the forum's blue tracker and index/113.json. The index
    file is read only when there is a post to look back on."""
    import after_patch as ap, news
    def card():
        tracker=(forum or news.fetch)(news.TRACKER)
        if not ap.post(tracker,now):return None
        return ap.scene(tracker,(get(f"index/{HOUSE}.json") or {}).get("indexes"),now,SECTORS,speech_pct,pct)
    return card
def gathering_card(get,now):
    """The daily's GATHERED MATS scene (media/gathering.py) from index/113.json; nothing is read when the switch is off."""
    import gathering as ga
    if not ga.on():return None
    return lambda:ga.scene((get(f"index/{HOUSE}.json") or {}).get("indexes"),now,speech_pct,pct)
def event_card(get,catalog,key,kind,now):
    """The IN-GAME EVENT scene (media/game_events.py) for the daily (its key's day) or the weekly (the week its reset day
    opens), or None when the switch is off or no event is near (then no price file is read)."""
    import game_events as ge
    if not ge.on():return None
    day=dt.date.fromisoformat(key[:10]);events=ge.calendar()
    if live_day.live(kind,key):day=dt.date.fromisoformat(live_day.today(now))   # "starts today" is said of the day it is made
    if kind=="weekly":return lambda skip:ge.weekly_scene(day,events)
    if not any(ge.moment(e,day) for e in events):return None
    shards={}
    def history(item):
        at=int(item)%64
        if at not in shards:shards[at]=get(f"h64/{ge.HOUSE}/{at}.json")
        return (shards[at].get("items",{}).get(str(item)) or {}).get("h",[])
    return lambda skip:ge.daily_scene(day,now,lambda:get(f"latest/{ge.HOUSE}.json"),history,catalog,dict(name=name,gold=gold,speech_gold=speech_gold),events,skip)
def add_item_info(ep,catalog,get):
    """Icon and one short line per item card (media/item_info.py). Any trouble leaves the cards as they were."""
    import item_info
    try:item_info.attach(ep,catalog,lambda shard:get(f"tip/{shard}.json"))
    except (OSError,ValueError,KeyError,TypeError) as e:print("no item info:",e)
    c=((ep or {}).get("yesterday") or {}).get("card")   # yesterday's card beside Grix: the icon only, its line of text would squeeze the chart
    if c:item_info.attach(dict(scenes=[c]),catalog,lambda shard:{});c.pop("about",None)
def add_candles(ep,load):
    """The real hourly price line for the price stories (market_chart.py). Any trouble leaves the card as it was."""
    import market_chart
    for s in (ep or {}).get("scenes",[]):
        if not s.get("item"):continue
        try:
            hours=(load(int(s["item"])%64).get("items",{}).get(str(s["item"])) or {}).get("h",[])
            print("price line",s["title"],market_chart.attach(s,ep["kind"],hours,ep["snapshot"]))
        except (OSError,ValueError,TypeError,KeyError,IndexError) as e:print("no price line for",s["title"],e);continue
        # a "daily high" the card's own line shows is not one never goes on air (market_chart.true_extreme)
        if market_chart.true_extreme(s,ep["kind"],speech_gold):print("not the period's extreme:",s["title"],"->",s["voice"])
        # the week behind a daily's jump (market_chart.add_week, ROADMAP P30a)
        if market_chart.add_week(s,hours,ep["snapshot"],speech_gold,gold,shape(ep["key"],"usual",2),say=s is ep["scenes"][0]):print("week line",s["title"],s["week"],"->",s["voice"])
def add_raid_bill(ep,load):
    """Raid prep's bill in gold in place of its index points (media/raid_bill.py, P30g). Any trouble leaves the index."""
    if not ep or ep.get("kind")!="raid":return
    import raid_bill
    try:print("raid bill",raid_bill.attach(ep,lambda item:(load(int(item)%64).get("items",{}).get(str(item)) or {}).get("h",[]),pct,tone,gold,short_gold,speech_gold,shape(ep["key"],"raidbill",2)))
    except (OSError,ValueError,TypeError,KeyError,IndexError,StopIteration) as e:print("no raid bill:",type(e).__name__,e)
def add_index_charts(ep,load):
    """The index's hourly line over the recap's period for each index card (index_chart.py), read once from the same file
    the recap took its two figures from. Any trouble, or a series that no longer gives those figures, leaves the card as it was."""
    import index_chart
    scenes=[s for s in (ep or {}).get("scenes",[]) if s.get("index_id")]
    if not scenes:return
    try:series=(load() or {}).get("indexes") or {}
    except (OSError,ValueError,TypeError,AttributeError) as e:print("no index charts:",e);return
    end=ep["snapshot"];start=end-(7 if ep["kind"]=="weekly" else 1)*86400
    for s in scenes:
        try:print("index chart",s["title"],index_chart.attach(s,ep["kind"],(series.get(s["index_id"]) or {}).get("hourly"),start,end))
        except (ValueError,TypeError,KeyError,IndexError,AttributeError) as e:print("no index chart for",s["title"],e)
def finish(ep,args,meta=None):
    if ep is None: print("No verified qualifying story");return
    args.out.mkdir(parents=True,exist_ok=True);md=(meta or metadata)(ep)
    if args.capture and args.capture.is_file():ep["capture"]=str(args.capture.resolve())
    (args.out/"episode.json").write_text(json.dumps(ep,indent=2,ensure_ascii=False))
    if not args.plan_only:
        video=args.out/(ep["filename"]+".mp4");md["render"]=render(ep,video)
        md["sha256"]=hashlib.sha256(video.read_bytes()).hexdigest()
    (args.out/"publication.json").write_text(json.dumps(md,indent=2,ensure_ascii=False))
    print(json.dumps(md,ensure_ascii=False))
if __name__=="__main__":main()
