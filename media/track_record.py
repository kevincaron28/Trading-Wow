"""Grix's track record: the daily opens on the last daily's call and what the price did since (Kevin, Dec 25: "All five";
script research idea 5, media/ROADMAP.md G1). Right, wrong and flat calls are all told, by one rule, so it is a record and
not a highlight reel.

  "Yesterday I said sell Blue Sapphire. It's down 12 percent since. Good call."
  "Yesterday I said buy Black Lotus. It's down 9 percent since. That one's on me."

Where each part comes from (rule 1 of media/AI_HANDOFF.md, nothing is estimated or remembered):
  * the call: the first sell, buy or hold call ("verdict" beat) in the timeline.json of yesterday's daily, from the show's own
    artifact, only when a scheduled run on main made it and it is up on YouTube (publish.py's "posted" label). A sample or a
    show nobody saw is never quoted;
  * the price then: that story's own price, and only when the item's hourly rows still give exactly that price for that hour;
  * the card beside Grix while he says it (ROADMAP P30e; card below, GOLDCANDLE_CALL_CARD=off): those two prices and the hourly rows
    between them;
  * the price now: the same measure (middle price of 7 hours, collector/weekly.ts smoothAt) at the end of today's 24 hours.

It can never hold a show up: any trouble, a slow download, no call or a price that doesn't trace means `attach` leaves the
episode as it was and the usual daily goes out. GOLDCANDLE_TRACK_RECORD=off turns it off.

His running score (Jan 2, 2027, Kevin: "do the show"; ROADMAP P30f): "LAST 7 CALLS JUDGED  4 RIGHT  2 WRONG  1 FLAT" on the
follow-up's strap, misses included. Each daily keeps the calls judged on air so far in its own plan (show["calls"] of
timeline.json), and the next daily takes them from there with the call itself: one download, nothing stored anywhere else.
See judged, earlier_calls and tally below. GOLDCANDLE_SCORE=off turns only the score off.
"""
from __future__ import annotations
import datetime as dt, json, math, os, pathlib, subprocess, tempfile

import market_chart

KIND = "daily"
FLAT = 3             # percent: a smaller move is "barely moved"
SCORED = {"sell": "down", "buy": "up", "wait": "up"}   # the direction that makes each call a good one (wait: hold what you have)
SAID = {"sell": "sell", "buy": "buy", "wait": "hold"}
# Prices read as the recap's middle price, so they compare like with like. Flips, crafts and side-by-side cards don't.
LABELS = ("TOP GAINER", "TOP FALLER", "BIG MONEY", "RECORD HIGH")
WAIT_S = 90          # seconds for the download; slower than this and the daily goes out without it
SCORE_MIN, SCORE_LAST = 3, 7   # no score before this many judged calls; the score is of the last this many
LOOK_BACK = 4        # days back to the last posted daily when yesterday's didn't go out; further than that the count starts over


def on(env=None):
    return (env if env is not None else os.environ).get("GOLDCANDLE_TRACK_RECORD", "on").strip().lower() not in ("off", "0", "no", "false")


def score_on(env=None):
    return (env if env is not None else os.environ).get("GOLDCANDLE_SCORE", "on").strip().lower() not in ("off", "0", "no", "false")


def gh(*args):
    r = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=WAIT_S)
    if r.returncode: raise RuntimeError(r.stderr[-300:])
    return r.stdout


def day_before(key, n=1): return (dt.date.fromisoformat(key[:10]) - dt.timedelta(days=n)).isoformat()


def last_show(key, ask=gh):
    """The timeline (show plan) of the day before's daily as it was posted, or None."""
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo: return None
    day = day_before(key); name = f"goldcandle-live-{KIND}-{day}"
    try: ask("api", f"repos/{repo}/labels/posted%20youtube%20goldcandle-113-{KIND}-{day}")
    except RuntimeError: print("track record: yesterday's daily isn't on YouTube, so there is no call to follow up"); return None
    runs = ask("api", f"/repos/{repo}/actions/artifacts?name={name}&per_page=100", "--jq",
               '.artifacts[]|select(.expired==false and .workflow_run.head_branch=="main")|.workflow_run.id').split()
    for run in runs:
        if ask("api", f"/repos/{repo}/actions/runs/{run}", "--jq", ".event").strip() == "workflow_dispatch": continue
        with tempfile.TemporaryDirectory() as tmp:
            ask("run", "download", run, "-R", repo, "-n", name, "-D", tmp)
            for f in pathlib.Path(tmp).rglob("timeline.json"): return json.loads(f.read_text(encoding="utf-8"))
    return None


def number(x): return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def call(timeline):
    """dict(action, item, title, price, end) of the show's first call that can be scored, or None."""
    end = ((timeline or {}).get("show") or {}).get("snapshot")
    if not number(end): return None
    for b in timeline.get("timeline") or []:
        s = b.get("scene") or {}
        if b.get("role") != "verdict" or b.get("verdict") not in SCORED or s.get("label") not in LABELS: continue
        if s.get("item") is None or not number(s.get("after")) or s["after"] <= 0 or not s.get("title"): continue
        return dict(action=b["verdict"], item=str(s["item"]), title=str(s["title"]), price=float(s["after"]), end=int(end))
    return None


def cooldowns(timeline):
    """Items the show picked as a cooldown, so the next day's daily picks another (produce.cooldown_pick, ROADMAP P30-6)."""
    scenes = [b.get("scene") or {} for b in (timeline or {}).get("timeline") or []]
    return {str(s["icon_item"]) for s in scenes if s.get("icon_item") is not None and (s.get("label") == "COOLDOWN PICK" or "cooldown" in str(s.get("voice", "")).lower())}


def price_at(hours, end):
    """The item's middle price over the 7 hours up to `end` (unix seconds), as the recaps say it, or None."""
    H = end // 3600; pts = [(h, v) for h, v in market_chart.series(hours, end) if h > H - market_chart.SMOOTH]
    return market_chart.middle([v for _, v in pts]) if len(pts) >= 3 and pts[-1][0] >= H - 2 else None


def score(action, then, now):
    """(whole percent since, "right" | "wrong" | "flat")."""
    p = round((now / then - 1) * 100)
    if abs(p) < FLAT: return p, "flat"
    return p, "right" if ("up" if p > 0 else "down") == SCORED[action] else "wrong"


def card_on(env=None):
    return (env if env is not None else os.environ).get("GOLDCANDLE_CALL_CARD", "on").strip().lower() not in ("off", "0", "no", "false")


def card(s, hours, then, end):
    """The follow-up as a card beside Grix while he says it (ROADMAP P30e, Jan 2, 2027; studio3d/show3d.py call_card): the same
    figures as the strap it stands in for, the call itself, and the item's real hourly line from the call to now when its rows
    have most of those hours (market_chart.py); else the two prices as bars."""
    c = {k: s[k] for k in ("label", "title", "metric", "tone", "before", "after", "before_label", "after_label", "item")}
    c.update(before_key="YESTERDAY", after_key="NOW", note=f"His call: {s['said']}")
    first, last = then // 3600, end // 3600; rows = [r for r in market_chart.series(hours, end) if r[0] >= first]
    if len(rows) >= (last - first) / 2 and rows[-1][0] >= last - 2:
        c["price_line"] = dict(kind="call", end=end, span=[first, last], rows=rows, spoken=s["after"], start=s["before"],
                               start_name="YESTERDAY'S PRICE", end_hours=[last - market_chart.SMOOTH + 1, last], end_name=market_chart.DAY_END)
    return c


def with_card(s, hours, then, end):
    """The follow-up's scene with its card, unless it is switched off; any trouble leaves the strap, never costs the follow-up."""
    if not card_on(): return s
    try: return dict(s, card=card(s, hours, then, end))
    except Exception as e: print(f"track record: no card ({type(e).__name__}: {str(e)[:200]})"); return s


def scene(last, hours, end, gold):
    """The follow-up's scene (its strap and its facts; studio3d/show_script.py writes the line), or None with the reason."""
    if not 12 * 3600 <= end - last["end"] <= 40 * 3600: return None, "yesterday's prices aren't about a day old"
    then, now = price_at(hours, last["end"]), price_at(hours, end)
    if then is None or now is None: return None, "no hourly prices for it"
    if abs(then - last["price"]) > last["price"] * .001: return None, f"its rows say {gold(then)}, the show said {gold(last['price'])}"
    p, how = score(last["action"], then, now)
    metric = "FLAT" if how == "flat" else f"{'+' if p > 0 else '−'}{abs(p)}%"
    return with_card(dict(label="YESTERDAY'S CALL", title=last["title"], metric=metric, tone="gold" if how == "flat" else "up" if p > 0 else "down",
                before=then, after=now, before_label=gold(then), after_label=gold(now), strap_title=f"{last['title']}, {gold(then)} to {gold(now)}",
                item=last["item"], call=last["action"], said=SAID[last["action"]], percent=abs(p), way="up" if p > 0 else "down", how=how,
                voice="", note=f"Prices at {dt.datetime.fromtimestamp(last['end'], dt.timezone.utc):%Y-%m-%d %H:%MZ} and {dt.datetime.fromtimestamp(end, dt.timezone.utc):%Y-%m-%d %H:%MZ}"), hours, last["end"], end), ""


# ---------------------------------------------------------------- the running score (ROADMAP P30f)
# A judged call is kept as what it was and the two traced prices, never as a verdict: score() judges it again each time it is
# counted, so one rule holds for the whole count and a damaged entry drops out. A call counts once it was followed up in a
# daily that was posted: the list comes only from such a show's own plan. Each is filed under the day it was made, so the same
# day twice (a re-run) is one call. A call that couldn't be followed up was never judged, which is why the strap says JUDGED.

def entry(c, before):
    """A carried call as it should be, or None. before: the day of the show being made; only earlier calls count."""
    try: day = dt.date.fromisoformat(c["day"]).isoformat()
    except (KeyError, TypeError, ValueError): return None
    if day >= before[:10] or c.get("call") not in SCORED or not c.get("title"): return None
    if not all(number(c.get(k)) and c[k] > 0 for k in ("before", "after")): return None
    return dict(day=day, item=str(c.get("item")), title=str(c["title"]), call=c["call"], before=c["before"], after=c["after"])


def last_calls(calls, before):
    """The newest SCORE_LAST good entries, oldest first, one a day (the later one wins)."""
    days = {e["day"]: e for e in (entry(c, before) for c in calls if isinstance(c, dict)) if e}
    return [days[d] for d in sorted(days)][-SCORE_LAST:]


def judged(timeline, before):
    """The calls judged on air up to and including this posted daily. One made before the score existed (or with it off) has no
    list: the count starts with the call it followed up itself, if it did."""
    show = (timeline or {}).get("show") or {}
    if isinstance(show.get("calls"), list): return last_calls(show["calls"], before)
    s = next((b.get("scene") or {} for b in (timeline or {}).get("timeline") or [] if b.get("role") == "callback"), None)
    return last_calls([dict(s, day=day_before(show["key"]))], before) if s and show.get("key") else []


def earlier_calls(key, ask=gh):
    """The calls of the newest posted daily before yesterday's, for a day after one without a daily. A daily that was posted but
    can't be read may have told a miss, and so may one GitHub won't answer for: there the count starts over, it never skips."""
    repo = os.environ.get("GITHUB_REPOSITORY")
    for n in range(1, LOOK_BACK + 1) if repo else ():
        try: ask("api", f"repos/{repo}/labels/posted%20youtube%20goldcandle-113-{KIND}-{day_before(key, n)}")
        except RuntimeError as e:
            if "404" in str(e) or "not found" in str(e).lower(): continue   # no daily that day
            break
        return judged(last_show(day_before(key, n - 1), ask), key)
    return []


def tally(calls):
    """dict(n, right, wrong, flat, text) of the judged calls, or None before SCORE_MIN of them."""
    if len(calls) < SCORE_MIN: return None
    how = [score(c["call"], c["before"], c["after"])[1] for c in calls]; t = dict(n=len(calls), **{k: how.count(k) for k in ("right", "wrong", "flat")})
    t["text"] = f"Last {t['n']} calls judged: {t['right']} right, {t['wrong']} wrong, {t['flat']} flat"
    return t


def keep_score(ep, key, timeline, earlier=None):
    """Adds ep["calls"] (the judged calls, today's follow-up included, for tomorrow's daily) and, from SCORE_MIN on, the
    follow-up's ep["yesterday"]["score"]. Never raises: without it the follow-up goes out as it always did."""
    if not score_on(): return
    try:
        calls = judged(timeline, key) if timeline else earlier() if earlier else []
        s = ep.get("yesterday")
        if s: calls = last_calls(calls + [dict(s, day=day_before(key))], key)
        if calls: ep["calls"] = calls
        t = tally(calls) if s else None
        if t: s["score"] = t
        print("track record: score,", t["text"] if t else f"{len(calls)} judged so far")
    except Exception as e:
        print(f"track record: no score ({type(e).__name__}: {str(e)[:200]})")


def attach(ep, key, history, gold, last=None, earlier=None):
    """Adds ep["yesterday"] (scene above) to a daily. history(item) -> its hourly rows; last() -> yesterday's timeline;
    earlier() -> the judged calls of an older daily, for the score when yesterday had none.
    Never raises and never changes anything else: with no follow-up the usual daily goes out."""
    if not ep or ep.get("kind") != KIND or not on(): return ep
    timeline = None
    try:
        timeline = (last or (lambda: last_show(key)))(); found = call(timeline)
        if not found: print("track record: no call to follow up")
        s, why = scene(found, history(found["item"]), ep["snapshot"], gold) if found else (None, "")
        if s: ep["yesterday"] = s; print("track record:", found["action"], found["title"], s["metric"], s["how"])
        elif found: print("track record: left out,", found["title"] + ",", why)
    except Exception as e:   # whatever it is, the daily goes out without it
        print(f"track record: left out ({type(e).__name__}: {str(e)[:200]})")
    keep_score(ep, key, timeline, earlier)
    return ep
