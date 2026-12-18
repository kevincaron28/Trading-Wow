# Grix design notes (Dec 18 2026, Claude)

Kevin asked for Grix to be "the best, most accurate and fun" goblin, one that stands out. This is the
short study behind goblin v8 (`studio3d/create_grix_mpfb.py`, `studio3d/grix_goblin.py`,
`studio3d/grix_materials.py`). Grix stays an original character: no game assets, no copied designs.

## What the best-loved goblins share
- **Big head, small body.** The head carries the personality; WoW goblins and most stylized goblins
  have a head close to a third of their height.
- **Huge pointed ears that sweep up and back.** The ear is the silhouette. Ears that stick straight
  out sideways and droop read as a different, very famous green character, so avoid that.
- **A long, slim, pointed nose.** A wide nose tip reads as a snout from the front.
- **A wide, crafty grin and big bright eyes.** Large eyes are the main source of appeal; yellow, amber
  or gold irises read as "goblin".
- **Bright yellow-green skin** with warmer tones on the ears and nose, not a flat dark olive.
- **Props that tell the job.** Trade and banker goblins wear gold: earrings, rings, monocles, gold
  teeth, sharp suits. For a gold-market news anchor that is on-brand.
- **Simple big shapes, detail in a few places** (face and props), calm elsewhere.

## What Grix lacked at v7
- Ears stuck out sideways and slightly down, which read close to that other green character.
- The nose tip was broad from the front (looked like a snout).
- Eyes were small and human, and the smile was human-width.
- Skin was a dark, flat olive.
- Nothing said "gold market": no props.

## What v8 changes
- Ears: same length, now swept up and back toward a spike.
- Nose: longer, with narrow nostrils and a slim pointed tip.
- Eyes: larger (eye targets at full and a stronger goblin eye key); mouth target at full width for a
  wider grin.
- Skin: brighter, warmer yellow-green ramp and base pigment.
- Gold props, skinned to the head bone so they follow every head turn: two gold hoops in his left ear,
  one in his right, and a gold monocle over his right eye.

Sources looked at: Blender Studio's Sprite Fright notes on stylized sculpting
(https://studio.blender.org/blog/sprite-fright-the-illusion-of-simplicity), 80.lv on shape language and
readability (https://80.lv/articles/character-design-shape-language-and-readability/), Wowhead's
goblin model comparison (https://www.wowhead.com/news=294239/updated-goblin-models-in-patch-8-2-5-comparison-with-old-models)
and public stylized goblin models on Sketchfab and CGTrader, used only as general reference.

## v9 (second pass the same morning)
After the v8 stills: the ears, monocle and hoops worked, but the mouth read flat and the eyes still small,
and the long chin made the face look stern. v9 bakes a sly grin into the goblin shape (his left mouth corner
a touch higher), enlarges the eyes further, shortens the chin and lifts the cheeks, and makes the gold
hoops and monocle thicker so they read at phone size.


## v10 (Dec 18): proportions first
Kevin said Grix still looked sloppy: a green mask on a human head and body. We checked free routes (CC0/CC-BY goblins on OpenGameArt and itch.io): all are low-poly game models without facial blendshapes, so adopting one would cost the lip sync. We kept the MPFB rig and its 52 ARKit + 15 viseme keys and changed proportions instead: a 1.48x head on a smaller, hunched body, eyes about a third bigger (lids included), a fuller hooked nose, parted lips, hoops through the ear rims and fleshier skin. Open items: visible teeth, finer skin detail, a goblin-cut suit.

## v11 (Dec 18): match ChatGPT's character sheet

Final picks (Kevin, Dec 18): slicked-back hair (`short04`), matte detailed skin, deep purple velvet suit, rich metallic gold everywhere (one shared gold), small hoop-and-coin earrings. Chin: hooked goblin chin pushed forward (Kevin, Dec 18). Glasses: bigger gold rims.

Kevin preferred ChatGPT's pictures (swept-back black hair with grey sides, round gold glasses, long droopy nose, huge ears with pink-orange insides, big toothy grin with one gold tooth, GoldCandle coin earrings, purple three-piece suit with gold trim). We kept the rigged MPFB Grix (lip sync needs its face keys) and borrowed free CC0 MakeHuman parts for the hard bits (hair, glasses, brows, shoes) instead of modelling them. See `studio3d/grix_look.py`, `studio3d/look_sheet.py` and `studio3d/CREDITS.md`.

