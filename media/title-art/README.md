# Title-card art for the first second of each Short

`studio3d/title_frame.py` opens every GoldCandle Live Short on a still title frame (1 s, frame 0 included), because the
YouTube Shorts feed shows a frame of the video and a Short takes no custom cover. The picture behind the words comes from
this folder.

## Where Kevin's cards go

Copy the cards into this folder (`media/title-art/`), one per show, named after the show:

| Show (kind)            | File name                          |
|------------------------|------------------------------------|
| Gold News (daily)      | `gold-news.png`                    |
| Week in Gold (weekly)  | `week-in-gold.png`                 |
| Raid Prep (raid)       | `raid-prep.png`                    |
| Price Alert (alert)    | `price-alert.png`                  |
| Blizzard News (news)   | `blizzard-news.png`                |
| Faction Gap (gap)      | `faction-gap.png`                  |

`.jpg`, `.jpeg` and `.webp` work too, and case, spaces, dashes and underscores don't matter. A file whose name holds the
show's name also works as it is ("GoldCandle Gold News title card v2.png"), so the cards can keep their own names if those
say the show. Other names that work are listed in `ART_NAMES` in `studio3d/title_frame.py`.

A show with no card of its own uses the card of the show on the same desk (`SHARE`): Week in Gold and Gold News share,
Faction Gap and Price Alert share. Raid Prep and Blizzard News have no partner. Without any card, a show uses Grix's
painted portrait from `media/thumb-art/`, and without that a navy and gold gradient.

## Size and safe areas

- Best: 1080x1920 (9:16). Any other size is scaled to fill and cut from the middle (ChatGPT's 1024x1536 loses about 12%
  on each side).
- The frame writes the show's name, the story, the figure and the day in x 64..880, y 230..1390, over a soft dark veil.
  Keep faces and important art out of that box, or expect words over them.
- The bottom 530 px (y 1390..1920) carry YouTube's title and channel name, and the right 200 px its buttons: nothing
  important there.
- If a card already says the show's name in its lettering, add its kind to `LETTERED` in `studio3d/title_frame.py` so
  the name isn't written twice, and set its `SHARE` entry to `None` so the partner show doesn't borrow a card with the
  wrong name on it.

## The two cards made here

`price-alert.png` and `faction-gap.png` (Dec 26, Kevin's "All five") use the Gold News card's own Grix and room, relit, with an
alarm bell and a pair of coin scales modelled from plain shapes in Blender (`studio3d/cover_props.py`, put together by
`studio3d/cover_cards.py`). No game art, no emblems, no paid tools. The frame drops every card 480 px, so what matters in them
sits above y 1440.
