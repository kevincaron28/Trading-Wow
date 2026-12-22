"""The GoldCandle Weekly podcast RSS feed (media/ROADMAP.md item 28, hosting B: our own feed, posts by itself).

Writes feed.xml from episodes.json (one entry per published episode: key, title, notes, file, bytes, seconds) with the tags
Apple Podcasts requires (title, description, itunes:image, language, itunes:category, itunes:explicit; per episode title,
enclosure with length and type, guid) and the email Spotify, Amazon and YouTube send their one-time ownership code to.
This module only builds the file; uploading it next to the MP3s waits for Kevin's yes (a switch file, like
GOLDCANDLE_YT_AUTOPOST). No email is written unless one is passed in, because the feed is public.
"""
from __future__ import annotations
import datetime as dt, email.utils, json, pathlib, sys
from xml.sax.saxutils import escape

SHOW = "GoldCandle Weekly"
SITE = "https://kcaron.top/goldcandle/"
DESCRIPTION = ("The week on the World of Warcraft Forever auction house in about ten minutes: the biggest risers and fallers, "
               "record highs, the best flips and crafts, and raid supplies, from GoldCandle's verified weekly market recap. "
               "Hosted by Grix with Zip, Fenwick and Mags, AI anchors with AI voices. Game gold prices, never advice.")


def rfc822(ts): return email.utils.format_datetime(dt.datetime.fromtimestamp(ts, dt.timezone.utc))


def hms(s): s = int(round(s)); return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def feed(episodes, base_url, cover_url, email=None, owner="GoldCandle"):
    """RSS 2.0 with the iTunes and podcast namespaces. base_url: where the MP3s live (ends with /)."""
    items = []
    for e in sorted(episodes, key=lambda e: e["published"], reverse=True):
        items.append(f"""    <item>
      <title>{escape(e['title'])}</title>
      <description>{escape(e['notes'])}</description>
      <enclosure url="{escape(base_url + e['file'])}" length="{int(e['bytes'])}" type="audio/mpeg"/>
      <guid isPermaLink="false">goldcandle-weekly-{escape(e['key'])}</guid>
      <pubDate>{rfc822(e['published'])}</pubDate>
      <itunes:duration>{hms(e['seconds'])}</itunes:duration>
      <itunes:episodeType>full</itunes:episodeType>
      <itunes:explicit>false</itunes:explicit>
    </item>""")
    who = f"\n    <itunes:owner><itunes:name>{escape(owner)}</itunes:name><itunes:email>{escape(email)}</itunes:email></itunes:owner>" if email else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:podcast="https://podcastindex.org/namespace/1.0">
  <channel>
    <title>{SHOW}</title>
    <link>{SITE}</link>
    <description>{escape(DESCRIPTION)}</description>
    <language>en-us</language>
    <itunes:author>GoldCandle</itunes:author>{who}
    <itunes:image href="{escape(cover_url)}"/>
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
