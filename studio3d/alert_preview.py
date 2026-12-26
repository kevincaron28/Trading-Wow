"""Before/after script of one real price alert, text and timing only, no video, nothing posted (Kevin, Dec 23: "review the
latest alert video that went live the script seems very basic").

    python3 studio3d/alert_preview.py BEFORE_TREE AFTER_TREE "ITEM NAME" HOUR OUT_DIR
      HOUR: the alert's snapshot hour, ISO UTC (2026-12-23T20:00:00Z)

Fetches items.json and the item's h64 shard from the public GoldCandle data (media/produce.py fetch), rebuilds the
latest/113.json row the alert read at that hour from the item's own hourly rows (market, listed, 7-day average, 24 h
sales), then plans the short show with each tree's own produce.alert_episode and show_script.build. Writes report.md and
report.json in OUT_DIR. The rebuilt row's figures are printed beside each script so they can be compared with the post.
"""
from __future__ import annotations
import datetime as dt, json, pathlib, subprocess as sp, sys

RUN = r'''
import json, os, sys, pathlib, datetime as dt
tree, fix = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
sys.path[:0] = [str(tree / "studio3d"), str(tree / "media")]
os.environ["GOLDCANDLE_LENGTH"] = "short"
import produce, show_script as S
f = json.loads((fix / "fix.json").read_text())
now = dt.datetime.fromtimestamp(f["now"], dt.timezone.utc)
ep = produce.alert_episode(f["latest"], f["catalog"], f["key"], now, lambda k: f["shards"].get(str(k), {}))
if not ep: print(json.dumps(dict(error="no alert")))
else:
    show = S.build({"alert": ep}, mode="short"); S.check(show, {"alert": ep})
    print(json.dumps(dict(scenes=[dict(label=s["label"], voice=s["voice"], note=s.get("note")) for s in ep["scenes"]],
                          beats=[dict(who=S.NAMES[b["speaker"]], role=b["role"], voice=b["voice"]) for b in show["beats"]],
                          estimate=show["estimate"], words=sum(S.words(b["voice"]) for b in show["beats"]))))
'''


def main(before, after, item_name, hour_iso, out):
    sys.path.insert(0, str(after / "media")); import produce
    catalog = produce.fetch("items.json")
    item = next((k for k, v in catalog.items() if isinstance(v, list) and v and v[0] == item_name), None)
    if not item: raise SystemExit(f"no item named {item_name!r}")
    hour = int(dt.datetime.fromisoformat(hour_iso.replace("Z", "+00:00")).timestamp()) // 3600
    shard = produce.fetch(f"h64/{produce.HOUSE}/{int(item) % 64}.json")
    hours = [r for r in (shard.get("items", {}).get(str(item)) or {}).get("h", []) if r[0] <= hour]
    rows = {r[0]: r for r in hours}
    if hour not in rows: raise SystemExit("the shard has no row for that hour")
    week = [rows[h] for h in range(hour - 167, hour + 1) if h in rows]
    market, listed = rows[hour][2], rows[hour][3]
    avg = sum(r[2] for r in week) / len(week); sold = sum(rows[h][5] or 0 for h in range(hour - 23, hour + 1) if h in rows)
    latest = {"t": hour * 3600, "items": {str(item): [0, market, listed, 0, 0, avg, sold]}}
    # what shares its recipes (media/alert_context.py), rebuilt the same way from each one's own hours, and its daily closes up to then
    shards = {}; day = [r for r in (shard["items"][str(item)].get("d") or []) if r[0] < hour // 24]
    def keep(i, h, d=()): shards.setdefault(int(i) % 64, {"items": {}})["items"][str(i)] = {"h": h, "d": list(d)}
    keep(item, hours, day + [[hour // 24, market, market, market, market, listed, 0]])
    import alert_context
    near = {i for side in alert_context.neighbours(item, json.loads(alert_context.RECIPES.read_text())) for i in side}
    for k in {int(i) % 64 for i in near}:
        more = produce.fetch(f"h64/{produce.HOUSE}/{k}.json").get("items", {})
        for i in (i for i in near if int(i) % 64 == k and i in more):
            h = [r for r in more[i].get("h", []) if r[0] <= hour]; at = {r[0]: r for r in h}
            if hour not in at or hour - 24 not in at: continue
            keep(i, h); latest["items"][i] = [0, at[hour][2], at[hour][3], 0, at[hour - 24][2], at[hour][2], sum(at[x][5] or 0 for x in range(hour - 23, hour + 1) if x in at and len(at[x]) > 5)]
    fix = dict(now=hour * 3600 + 600, key=dt.datetime.fromtimestamp(hour * 3600, produce.ET).date().isoformat(), latest=latest,
               catalog={i: catalog[i] for i in latest["items"] if i in catalog}, shards=shards)
    out.mkdir(parents=True, exist_ok=True); (out / "fix.json").write_text(json.dumps(fix))
    rep = dict(item=item_name, hour=hour_iso, rebuilt=dict(market=market, listed=listed, avg=round(avg), sold=sold))
    for side, tree in (("before", before), ("after", after)):
        p = sp.run([sys.executable, "-c", RUN, str(tree), str(out)], capture_output=True, text=True, cwd=str(tree))
        rep[side] = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 and p.stdout.strip() else dict(error=(p.stdout + p.stderr)[-1500:])
    (out / "report.json").write_text(json.dumps(rep, indent=1))
    md = [f"# {item_name} price alert, {hour_iso}: before and after", "",
          f"Rebuilt from the item's hourly rows: market {produce.gold(market)}, 7-day average {produce.gold(avg)}, "
          f"{sold:,} sold in 24 h, {listed:,} listed. Times are the planner's word estimate; real voices run a little longer.", ""]
    for side in ("before", "after"):
        r = rep[side]
        md += [f"## {side.title()}" + (f": about {r['estimate']} s, {r['words']} words" if "estimate" in r else ""), ""]
        md += [f"- **{b['who']}** ({b['role']}): {b['voice']}" for b in r.get("beats", [])] or [f"error: {r.get('error')}"]
        md += [""]
    (out / "report.md").write_text("\n".join(md)); print("\n".join(md))


if __name__ == "__main__":
    a = sys.argv[1:]
    main(pathlib.Path(a[0]).resolve(), pathlib.Path(a[1]).resolve(), a[2], a[3], pathlib.Path(a[4]))
