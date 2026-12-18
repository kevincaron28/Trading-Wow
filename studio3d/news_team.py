"""GoldCandle news team: the anchors beside Grix (Claude, Dec 18 2026; Kevin asked for several
anchors, each covering a different kind of news). Private R&D: nothing here is published, and the
episode pipeline does not read this file yet. Grix stays the lead anchor.

Every anchor is built the same free way as Grix: MPFB 2.0.18 with the official MakeHuman CC0
packs, the same goblin stage (grix_goblin.py), rig, wardrobe, look and materials passes, then a
small per-anchor style pass (anchor_style.py) for skin tone, suit, hair and brow colours.
Pure data, no bpy, so tests and the planner can import it.

Colours are linear RGB (Blender's), as in grix_materials.py.
"""

# Episode kind -> anchor id. Kinds the 2D/3D shows already make: daily, weekly, raid, alert.
# "patch" (patch notes) and "bluepost" (Blizzard blue posts) are the new kinds the publishing
# thread is adding. Not wired into episode3d.py until Kevin approves the lineup.
DESK = {
    "daily": "grix",
    "weekly": "grix",
    "alert": "zip",
    "raid": "mags",
    "patch": "fenwick",
    "bluepost": "fenwick",
}

ANCHORS = {
    # Built by create_grix_mpfb.py; listed here so the lineup is complete. Not rebuilt by the team workflow.
    "grix": dict(
        name="Grix GoldCandle", role="Lead anchor: daily market report and weekly recap",
        personality="Smug, warm and money-wise; opens every show with the one number that matters.",
        look="Chartreuse goblin, round gold glasses, slicked-back black hair, purple velvet suit, gold tie and coin earrings.",
        build=False),

    "zip": dict(
        name="Zip GoldCandle", role="Breaking market alerts desk",
        personality="Young, fast-talking and wired; on air the minute a price jumps, and always says what changed and since when.",
        look="Teal-green skin, short flame-orange hair, no glasses, electric-blue suit with a hot-orange tie, charcoal vest.",
        macro=dict(gender=.95, age=.45, muscle=.25, weight=.38),
        # Overrides on top of Grix's final target weights (create_grix_mpfb.py v11): bigger eyes and ears,
        # shorter nose, rounder younger face. Names missing from the installed packs are skipped and logged.
        targets={"nose-scale-vert-incr": 0.0, "nose-hump-incr": .15, "chin-height-incr": 0.0,
                 "l-ear-scale-vert-incr": 1.0, "r-ear-scale-vert-incr": 1.0, "eyebrows-angle-down": 0.0,
                 "eyebrows-angle-up": .45, "mouth-scale-horiz-incr": .85},
        ears=2.05, nose=1.45, hair="short02", glasses=False, earrings=True, variant="a",
        skin=dict(hue=.565, sat=1.05, val=1.0),
        suit=dict(wool=(.012, .040, .220, 1), shirt=(.80, .80, .78, 1), tie=(.85, .22, .02, 1),
                  embroidery=(.95, .45, .05, 1), signature=(.98, .62, .16, 1), vest=(.020, .020, .030, 1),
                  trim=(.80, .52, .12, 1), sheen=(.60, .80, 1.0, 1)),
        hair_color=(.62, .09, .010, 1), brow_color=(.30, .045, .008, 1)),

    "mags": dict(
        name="Mags GoldCandle", role="Raid prep correspondent",
        personality="Calm raid-leader energy: a checklist of flasks, food and mats to buy before raid night, and what they cost today.",
        look="Jade-green skin, auburn ponytail, crimson suit with a gold tie and black vest, coin earrings.",
        macro=dict(gender=.10, age=.50, muscle=.35, weight=.45),
        targets={"nose-scale-vert-incr": .10, "nose-hump-incr": .35, "chin-height-incr": .05,
                 "eyebrows-trans-forward": .55, "eyebrows-angle-down": .20, "mouth-scale-horiz-incr": .80},
        ears=1.65, nose=1.55, hair="ponytail01", glasses=False, earrings=True, variant="a",
        skin=dict(hue=.54, sat=.95, val=.85),
        suit=dict(wool=(.200, .010, .018, 1), shirt=(.82, .76, .64, 1), tie=(.62, .38, .05, 1),
                  embroidery=(.78, .52, .10, 1), signature=(.88, .62, .16, 1), vest=(.015, .010, .012, 1),
                  trim=(.80, .52, .12, 1), sheen=(1.0, .60, .60, 1)),
        hair_color=(.24, .040, .014, 1), brow_color=(.10, .020, .008, 1)),

    "fenwick": dict(
        name="Fenwick GoldCandle", role="Patch notes and blue posts analyst",
        personality="The old hand: reads every patch note and blue post so you don't have to, then says which prices it moves. Dry wit.",
        look="Pale sage skin, silver hair and brows, small round gold glasses, tweed-brown suit, mustard vest and a blue tie (for blue posts).",
        macro=dict(gender=.90, age=1.0, muscle=.20, weight=.58),
        targets={"nose-scale-vert-incr": .45, "nose-hump-incr": .95, "chin-height-incr": .20,
                 "eyebrows-trans-forward": 1.0, "eyebrows-angle-down": .65, "l-ear-scale-vert-incr": .90,
                 "r-ear-scale-vert-incr": .90, "mouth-scale-horiz-incr": .75},
        ears=1.95, nose=2.35, hair="short01", glasses=True, earrings=False, variant="g2",
        skin=dict(hue=.52, sat=.55, val=1.05),
        suit=dict(wool=(.075, .040, .018, 1), shirt=(.85, .80, .70, 1), tie=(.020, .080, .400, 1),
                  embroidery=(.15, .35, .80, 1), signature=(.40, .60, 1.0, 1), vest=(.300, .180, .030, 1),
                  trim=(.80, .52, .12, 1), sheen=(1.0, .85, .60, 1)),
        hair_color=(.55, .55, .56, 1), brow_color=(.62, .62, .64, 1)),
}


def built():
    """Anchor ids the team workflow builds (everyone but Grix)."""
    return [k for k, v in ANCHORS.items() if v.get("build", True)]


def anchor_for(kind):
    """Which anchor presents an episode kind; Grix for anything unknown."""
    return DESK.get(kind, "grix")


if __name__ == "__main__":
    import json, sys
    if sys.argv[1:] == ["ids"]:
        print(json.dumps(built()))
    else:
        for k, v in ANCHORS.items():
            print(f"{v['name']:22} {v['role']}")
