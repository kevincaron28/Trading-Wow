"""The GoldCandle Weekly podcast RSS feed (media/ROADMAP.md item 28, hosting B: our own feed, posts by itself).

Writes feed.xml from episodes.json (one entry per published episode: key, title, notes, file, bytes, seconds) with the tags
Apple Podcasts requires (title, description, itunes:image, language, itunes:category, itunes:explicit; per episode title,
enclosure with length and type, guid), the atom self link validators ask for, descriptions cut to Apple's and Spotify's
4,000 characters (fit), and the email Spotify, Amazon and YouTube send their one-time ownership code to.
This module only builds the file; uploading it next to the MP3s waits for Kevin's yes (a switch file, like
GOLDCANDLE_YT_AUTOPOST). No email is written unless one is passed in, because the feed is public.
"""
from __future__ import annotations
import datetime as dt, email.utils, json, pathlib, sys
from xml.sax.saxutils import escape, quoteattr

SHOW = "GoldCandle Weekly"
SITE = "https://kcaron.top/goldcandle/"
DESCRIPTION = ("The week on the World of Warcraft Forever auction house in under ten minutes: the biggest risers and fallers, "
               "record highs, the best flips and crafts, and raid supplies, from GoldCandle's verified weekly market recap. "
               "Hosted by Grix with Zip, Fenwick and Mags, AI anchors with AI voices. Game gold prices, never advice.")


DESCRIPTION_MAX = 4000     # Apple and Spotify show at most 4,000 characters of an episode or show description
FEED_URL = "https://data.kcaron.top/podcast/feed.xml"

# The two shows (Kevin, Dec 24: "we create podcast in french and english two shows"), each with its own feed, folder on
# R2, switch file and guids. "en" is GoldCandle Weekly exactly as before.
SHOWS = {
    "en": dict(show=SHOW, description=DESCRIPTION, language="en-us", folder="podcast/", feed_url=FEED_URL, guid="goldcandle-weekly-",
               stem="goldcandle-weekly", switch="GOLDCANDLE_PODCAST_AUTOPOST"),
    "fr": dict(show="Semaine en Or", language="fr-ca", folder="podcast-fr/", feed_url="https://data.kcaron.top/podcast-fr/feed.xml",
               guid="goldcandle-semaine-en-or-", stem="goldcandle-semaine-en-or", switch="GOLDCANDLE_PODCAST_FR_AUTOPOST",
               description=("Le tour de la semaine à l'hôtel des ventes de World of Warcraft Forever, en français du Québec : ce qui a "
                            "monté, ce qui a baissé, les records, les meilleures reventes et les consommables de raid, d'après le récap "
                            "hebdomadaire vérifié de GoldCandle. Avec Grix et Mags, des animateurs IA avec des voix IA. Des prix en or "
                            "du jeu, jamais des conseils. Projet de fans indépendant.")),
}
MORE = {"en": "- and {n} more figures in the episode.", "fr": "- et {n} autres chiffres dans l'épisode."}


def fit(notes, limit=DESCRIPTION_MAX, lang="en"):
    """The episode notes cut to fit `limit` characters: figure lines ("- ...") are dropped from the end of the list first,
    with one line saying how many were left out, so the data time, source, advice and AI-voices lines always stay."""
    if len(notes) <= limit: return notes
    lines = notes.split("\n"); figs = [i for i, l in enumerate(lines) if l.startswith("- ")]
    cut = 0
    while figs and len("\n".join(lines)) > limit - 40:
        lines.pop(figs.pop()); cut += 1
    if cut:
        at = figs[-1] + 1 if figs else next((i for i, l in enumerate(lines) if l.endswith(("figures:", "la semaine :"))), 0) + 1
        lines.insert(at, MORE[lang].format(n=cut))
    text = "\n".join(lines)
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "\u2026"


def plain(text):
    """No < or > in a title or description: YouTube's RSS import refuses them, even escaped."""
    return str(text).replace("<", "(").replace(">", ")")


def rfc822(ts): return email.utils.format_datetime(dt.datetime.fromtimestamp(ts, dt.timezone.utc))


def hms(s): s = int(round(s)); return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def feed(episodes, base_url, cover_url, email=None, owner="GoldCandle", self_url=None, now=None, lang="en"):
    """RSS 2.0 with the iTunes and podcast namespaces. base_url: where the MP3s live (ends with /). lang: which of SHOWS."""
    S = SHOWS[lang]; self_url = self_url or S["feed_url"]; items = []
    eps = sorted(episodes, key=lambda e: e["published"], reverse=True)
    for e in eps:
        items.append(f"""    <item>
      <title>{escape(plain(e['title']))}</title>
      <itunes:title>{escape(plain(e['title']))}</itunes:title>
      <description>{escape(fit(plain(e['notes']), lang=lang))}</description>
      <enclosure url={quoteattr(base_url + e['file'])} length="{int(e['bytes'])}" type="audio/mpeg"/>
      <guid isPermaLink="false">{S["guid"]}{escape(e['key'])}</guid>
      <pubDate>{rfc822(e['published'])}</pubDate>
      <itunes:duration>{hms(e['seconds'])}</itunes:duration>
      <itunes:episodeType>full</itunes:episodeType>
      <itunes:explicit>false</itunes:explicit>
    </item>""")
    who = f"\n    <itunes:owner><itunes:name>{escape(owner)}</itunes:name><itunes:email>{escape(email)}</itunes:email></itunes:owner>" if email else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:podcast="https://podcastindex.org/namespace/1.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{S["show"]}</title>
    <link>{SITE}</link>
    <atom:link href={quoteattr(self_url)} rel="self" type="application/rss+xml"/>
    <description>{escape(S["description"])}</description>
    <language>{S["language"]}</language>
    <copyright>GoldCandle</copyright>
    <lastBuildDate>{rfc822(now if now is not None else (eps[0]["published"] if eps else 0))}</lastBuildDate>
    <itunes:author>GoldCandle</itunes:author>{who}
    <itunes:image href={quoteattr(cover_url)}/>
    <itunes:category text="Leisure"><itunes:category text="Video Games"/></itunes:category>
    <itunes:explicit>false</itunes:explicit>
    <itunes:type>episodic</itunes:type>
{chr(10).join(items)}
  </channel>
</rss>
"""


if __name__ == "__main__":
    eps = json.loads(pathlib.Path(sys.argv[1]).read_text())
    sys.stdout.write(feed(eps, sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None))
