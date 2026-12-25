"""The daily as it aired and the same daily opening on Blizzard's news (media/daily_news.py), script and timing, no video.

    python3 studio3d/news_lead_preview.py OUT_DIR

A real day, Dec 23, 2026: the daily's own episode as it was planned that day (media/fixtures/news-lead-2026-12-23/daily.json),
the three WoW Forever stories of the day before with their saved articles, and GoldCandle's own published hourly history up
to that morning, so the figures are what the show would have said. Writes news-lead.json (the opening scene), report.md and
report.json (both scripts with each line's start time and the posted length). No render, no publishing.
"""
from __future__ import annotations
import datetime as dt, json, os, pathlib, shutil, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent; MEDIA = HERE.parent / "media"
sys.path[:0] = [str(HERE), str(MEDIA)]
FIX = MEDIA / "fixtures" / "news-lead-2026-12-23"
NOW = dt.datetime(2026, 12, 23, 15, 7, tzinfo=dt.timezone.utc)   # when that day's daily was made


def past(fetch, now):
    """The published files as they stood at `now`: hourly rows after it are cut, and each item's price is that hour's."""
    end = int(now.timestamp()) // 3600

    def get(f):
        data = fetch(f)
        if f.startswith("h64/"):
            for row in (data.get("items") or {}).values(): row["h"] = [h for h in row.get("h") or [] if h[0] <= end]
        if f.startswith("index/"):
            for row in (data.get("indexes") or {}).values(): row["hourly"] = [h for h in row.get("hourly") or [] if h[0] <= end]
        return data
    return get


def main(out: pathlib.Path):
    import daily_news, produce, show3d
    out.mkdir(parents=True, exist_ok=True); os.environ[daily_news.SWITCH] = "on"; os.environ["GOLDCANDLE_LENGTH"] = "short"
    fix = pathlib.Path(tempfile.mkdtemp())
    for f in list(FIX.iterdir()) + list((MEDIA / "fixtures").glob("wowhead-article-2026-12-22-*.html")): shutil.copy(f, fix / f.name)
    get = past(produce.fetch, NOW)
    daily = json.loads((FIX / "daily.json").read_text())
    lead = produce.news_lead(get, get("items.json"), NOW, None, fix, daily["snapshot"])
    if not lead: raise SystemExit("no news lead for the sample day")
    (out / "news-lead.json").write_text(json.dumps(lead, indent=1, ensure_ascii=False))
    report, text = {}, ["# The daily, before and after", "", "Dec 23, 2026, real figures. Kokoro voices, title frame counted.", ""]
    for side, ep in (("before", daily), ("after", {**daily, "news_lead": lead})):
        eps = out / "work" / side / "eps" / "daily"; eps.mkdir(parents=True, exist_ok=True)
        (eps / "episode.json").write_text(json.dumps(ep, ensure_ascii=False))
        meta = show3d.plan(eps.parent, out / "work" / side / "plan"); title = produce.metadata(ep)["youtube"]
        report[side] = dict(title=title["title"], description=title["description"], video=meta["video"],
                            lines=[dict(start=round(b["start"] + meta["title"], 1), speaker=b["speaker"], role=b["role"], voice=b["voice"]) for b in meta["timeline"]])
        text += [f"## {side.title()}: {meta['video']:.1f} s", "", title["title"], "", "| at | who | line |", "|---|---|---|"]
        text += [f"| {l['start']:.1f} s | {l['speaker'].title()} | {l['voice']} |" for l in report[side]["lines"]] + [""]
    (out / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    (out / "report.md").write_text("\n".join(text)); print("\n".join(text))


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
