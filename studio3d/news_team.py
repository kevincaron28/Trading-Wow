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
    "news": "fenwick",      # Blizzard news episodes (hotfixes, patch notes, blue posts; media/news.py)
    "gap": "zip",           # weekly faction gap (media/faction_gap.py)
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

    # v3 (Dec 18, Kevin: "change all three to look more like wow goblins"): long ears swept out, long
    # hooked noses, wide grins, amber eyes and goblin-green skin for all three; build, age, hair and outfit
    # still set each one apart. Original shapes from our MPFB base, no Blizzard assets.
    # v2 (Dec 18, Kevin: "the news team looks way too much alike"): each anchor now differs in body
    # (height, weight, shoulders, posture), skull shape, ears, nose, skin colour, hair and clothes,
    # not only suit colour. Ideas from goblin archetypes (eager young runner, sturdy matron, ancient
    # hunched clerk); no outside model is used, everything is still MPFB CC0 + original shaping.
    "zip": dict(
        name="Zip GoldCandle", role="Breaking market alerts desk",
        personality="Young, fast-talking and wired; on air the minute a price jumps, and always says what changed and since when.",
        look="Skinny young goblin, bright lime-green skin, big round head on a short wiry body, ears swept out and up, long pointed nose, wide toothy grin, amber eyes, spiky orange hair, leaning in eagerly, electric-blue jacket with a gold bow tie.",
        macro=dict(gender=.95, age=.30, muscle=.30, weight=.20, height=.55, proportions=.30),
        targets={"nose-scale-vert-incr": .25, "nose-hump-incr": .40, "nose-scale-depth-incr": .80, "nose-point-up": .3,
                 "chin-height-incr": 0.0, "head-invertedtriangle": 0.0, "head-round": 1.0,
                 "l-eye-scale-incr": 1.0, "r-eye-scale-incr": 1.0, "eyebrows-angle-down": 0.0, "eyebrows-angle-up": .8,
                 "mouth-scale-horiz-incr": 1.0, "cheek-bones-incr": .30, "neck-scale-vert-decr": .3},
        shape=dict(head=(.92, .95, .92), ear_angle=18, ear_length=1.0, ear_back=.25),
        pose=dict(spine02=-.06, spine01=-.10, neck=-.42, head_tilt=-.02, head_scale=1.42, shoulders=.90),
        hands=1.45,
        chin=dict(hook=.050, curl=.020), ears=1.7, nose=1.6, hair="short04", glasses=False, earrings=False, variant="a", suit_pattern="*toigo_suit_with_jacket_and_bowtie*.mhclo",
        skin=dict(hue=.565, sat=1.45, val=1.10),
        suit=dict(wool=(.018, .110, .560, 1), shirt=(.84, .84, .80, 1), tie=(.85, .55, .08, 1),
                  embroidery=(.84, .84, .80, 1), signature=(.92, .66, .16, 1), vest=(.84, .84, .80, 1),
                  trim=(.85, .55, .08, 1), sheen=(.60, .80, 1.0, 1)),  # review: jacket + bow tie; shirt kept plain white
        hair_color=(.70, .14, .010, 1), brow_color=(.30, .045, .008, 1), eye_color=(1.0, .86, .12, 1)),

    # Kevin, Dec 18: Mags is male (he/him); male body to match the head.
    "mags": dict(
        name="Mags GoldCandle", role="Raid prep correspondent",
        personality="Calm raid-leader energy: a checklist of flasks, food and mats to buy before raid night, and what they cost today.",
        look="Short, stocky goblin bruiser, he/him, deep forest-green skin, wide square jaw and round cheeks, ears swept out and back, hooked nose, wide grin, amber eyes, dark hair tied back, sits tall, crimson suit with a gold tie.",
        macro=dict(gender=1.0, age=.55, muscle=.90, weight=.70, height=.20, proportions=.80),
        targets={"nose-scale-vert-incr": .35, "nose-hump-incr": .70, "nose-scale-depth-incr": .75, "nose-point-up": 0.0,
                 "nose-scale-horiz-incr": .3, "chin-width-incr": .2, "head-invertedtriangle": .25,
                 "head-square": .5, "head-fat-incr": .5, "cheek-volume-incr": .6, "cheek-bones-incr": .2,
                 "l-ear-scale-incr": .4, "r-ear-scale-incr": .4, "eyebrows-trans-forward": .4, "eyebrows-angle-down": .1,
                 "mouth-scale-horiz-incr": 1.0, "l-eye-scale-incr": .8, "r-eye-scale-incr": .8},
        shape=dict(head=(1.12, 1.02, .92), ear_angle=10, ear_length=1.15, ear_back=.45),
        pose=dict(spine02=-.02, spine01=-.04, neck=-.10, head_tilt=.06, head_scale=1.42, shoulders=1.0),
        hands=1.50,
        chin=dict(hook=.042, curl=.016, jowl=.008), ears=1.9, nose=1.7, hair="ponytail01", glasses=False, earrings=True, variant="a",
        skin=dict(hue=.60, sat=1.20, val=.55),
        suit=dict(wool=(.230, .010, .018, 1), shirt=(.82, .76, .64, 1), tie=(.62, .38, .05, 1),
                  embroidery=(.78, .52, .10, 1), signature=(.88, .62, .16, 1), vest=(.015, .010, .012, 1),
                  trim=(.80, .52, .12, 1), sheen=(1.0, .60, .60, 1)),
        hair_color=(.035, .012, .006, 1), brow_color=(.03, .010, .005, 1), eye_color=(1.0, .70, .10, 1)),

    "fenwick": dict(
        name="Fenwick GoldCandle", role="Patch notes and blue posts analyst",
        personality="The old hand: reads every patch note and blue post so you don't have to, then says which prices it moves. Dry wit.",
        look="Ancient hunched goblin, muted olive-green skin, broad bald head, long ears swept up and back, very long hooked nose, white bushy brows, gold monocle and ear hoops, pot belly, dark teal suit with gold trim.",
        macro=dict(gender=.95, age=1.0, muscle=.05, weight=.85, height=.15, proportions=.10),  # Dec 22: weight .95 -> .85, belly kept him from the desk
        targets={"nose-scale-vert-incr": 1.0, "nose-hump-incr": 1.0, "nose-scale-depth-incr": 1.0, "nose-point-up": 0.0,
                 "chin-height-incr": .30, "chin-prominent-incr": .8, "head-invertedtriangle": 0.0, "head-oval": 1.0,
                 "eyebrows-trans-forward": 1.0, "eyebrows-angle-down": .9, "l-eye-scale-incr": .3, "r-eye-scale-incr": .3,
                 "l-ear-scale-vert-incr": 1.0, "r-ear-scale-vert-incr": 1.0, "mouth-scale-horiz-incr": .70, "cheek-volume-incr": 0.0},
        shape=dict(head=(1.06, 1.02, 1.00), ear_angle=28, ear_length=1.15, ear_back=.40),
        hands=1.40,
        pose=dict(spine02=-.30, spine01=-.45, neck=-.60, head_tilt=.22, head_scale=1.42, shoulders=.90,  # Dec 26 (P10): was 1.58 and .80, his head sat too wide on his shoulders
                  arm_fwd=.50),  # Dec 22 (Kevin: "Fix Fenwick"): his hands rested 15 cm behind his belly, never over the desk
        chin=dict(hook=.072, curl=.030), ears=2.2, nose=2.9, hair=None, glasses=False, monocle=True, earrings=False, variant="a",
        skin=dict(hue=.52, sat=.85, val=.78),
        suit=dict(wool=(.012, .090, .085, 1), shirt=(.85, .80, .70, 1), tie=(.62, .30, .05, 1),
                  embroidery=(.15, .35, .80, 1), signature=(.40, .60, 1.0, 1), vest=(.300, .180, .030, 1),
                  trim=(.80, .52, .12, 1), sheen=(1.0, .85, .60, 1)),
        hair_color=(.80, .80, .80, 1), brow_color=(.85, .85, .86, 1), eye_color=(1.0, .80, .22, 1)),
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
    elif sys.argv[1:2] == ["for"]:  # anchor id for an episode: news_team.py for <kind> | for <episode.json>
        arg = sys.argv[2] if len(sys.argv) > 2 else ""
        kind = json.load(open(arg)).get("kind", "") if arg.endswith(".json") else arg
        print(anchor_for(kind))
    else:
        for k, v in ANCHORS.items():
            print(f"{v['name']:22} {v['role']}")
