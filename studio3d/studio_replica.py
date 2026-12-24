"""The studio rebuilt as a close copy of Kevin's reference picture (Dec 23, "GoldCandle News, the Goblin Trading Floor"):
Kevin on the earlier take: "it looks AI made with unclear background, shapes that don't really represent anything ...
we need to create a replica of the image I sent you". So this set is clean and symmetric, every piece reads at a glance:

  * one big curved emerald chart screen in a thick bolted brass frame, an emerald crystal in a brass cage on top, green
    lamp tubes either side of it, copper pipes arching over with a pressure gauge (left) and a gear (right), small
    chimney stacks at the top corners;
  * a square brass-framed goods panel either side, each a 2 x 2 grid on black: gold ore, potions, cloth bolts and gold bars
    on the left; emerald crystals, silver bars, a leather hide and a coin sack on the right; a green lantern under each;
  * tall arched multi-pane windows onto the harbour town at dusk on both side walls, green banners with gold trim;
  * the anchor desk's front in dark wood between brass posts, a gold candlestick emblem in a brass cartouche at its
    centre, a candle and papers on the counter;
  * a polished dark round platform with brass rings;
  * and nothing else: the old screen wall with its many small tiles, the crates, barrels, coins, ticker machine, ropes,
    palms, lanterns, notices, cogs, side towers, desk monitors, coin press, balance and the overhead rig leave the render.

Our own models in code. Nothing is taken from the picture or from any game: shapes are boxes, cylinders and lathes.
"""
import math

import bpy
from mathutils import Matrix, Vector

import goblin_studio as G
from goblin_studio import Piece, T, FACE, side_wall_frame

SCREEN_Y, SCREEN_HALF, SCREEN_Z0, SCREEN_Z1, SCREEN_SAG = 2.40, 2.90, 1.45, 4.25, 0.0
PANEL = (.82, .95, 2.475, 3.525)    # local units, shown PANEL_SCALE times bigger (so the goods grow with the frame)
PANEL_SCALE = 1.6        # along the angled wall from its inner end, width, bottom z, top z
WINDOW = (2.75, 2.10, .85, 3.55)       # along, width, sill z, straight height (the arch adds width / 2)

# what leaves the render (by name prefix; the anchors, cameras and our own pieces stay)
OUT_PREFIX = (
    "Goblin barrel", "Goblin crate", "Goblin coin sack", "Goblin ticker", "Goblin beam", "Goblin brace", "Goblin knee",
    "Goblin palm", "Goblin post", "Goblin rope", "Goblin notice", "WOW lantern", "WOW ember", "WOW steam", "Lantern",
    "Pendant lamp", "Tower ", "Wall cog", "Pipe clamp", "Pipe elbow", "Pressure gauge", "Copper pipe", "Copper riser",
    "Goblin valve", "Brass cog", "Studio cargo", "Studio wall lamps", "Studio on air", "Studio floor inlay",
    "Studio lighting rig", "Studio header beam", "Studio keystone gear", "Studio palm", "Balance ", "Coin press",
    "Desk life coin", "Desk monitor", "Gold coin", "Gauge ", "Sconce ", "Desk logo", "Desk subtitle", "Desk fascia light",
    "Desk pinstripe", "Desk amber line", "Desk corner inlay", "Desk light curved", "Screen spill",
    "Vertical architectural strip", "Architectural brass edge", "Inlaid brass jamb", "Wall brass frame", "Frame rivet",
    "Upper display frame", "Upper dark panel", "Gold top trim", "Header face inset", "Header underline",
    "Network ", "Rear wall inset", "Desk light",
)
KEEP_WORDS = ("grix", "mags", "fenwick", "zip", "camera", "cam_", "armature", "rig", "hair", "eye", "candle glow",
              "goldcandle candle", "candle flame")


HIDE_Y = 2.72                    # behind the big screen's backdrop and its iron surround: out of every camera's sight
LIVE_ROOT = "Wall lead"          # newsroom_trading_floor.video_wall's lead screen: the episode's own chart and numbers


def _in_live_screen(o):
    p = o
    while p is not None:
        if p.name == LIVE_ROOT or p.name.startswith(LIVE_ROOT + "."): return True
        p = p.parent
    return False


def _is_anchor(o):
    n = o.name.lower(); p = o
    while p is not None:
        if any(w in p.name.lower() for w in ("grix", "mags", "fenwick", "zip")): return True
        p = p.parent
    return o.type in ("CAMERA", "ARMATURE") or n.startswith(("goldcandle candle", "candle flame", "candle glow"))


def clear_out():
    """Takes everything that isn't in the picture out of the scene (unlinked, so no keyed visibility can bring it back).
    The old screen wall's content goes by place: whatever stands on the wall's face behind the new screen."""
    gone = 0
    for o in list(bpy.context.scene.objects):
        if _is_anchor(o) or o.name.startswith("Replica"): continue
        if _in_live_screen(o) and not o.name.startswith(("Wall lead bezel", "Wall lead bolt", "Wall lead panel")): continue
        out = o.name.startswith(OUT_PREFIX)
        if not out and not o.get(G.TAG) and o.type in ("MESH", "FONT", "CURVE", "LIGHT"):
            try:
                bb = [o.matrix_world @ Vector(c) for c in o.bound_box]; c = sum(bb, Vector()) / 8
            except Exception:
                c = o.matrix_world.translation
            out = abs(c.x) < 3.85 and 2.20 <= c.y <= 3.0 and 1.35 < c.z < 5.45 and not o.name.startswith(
                ("Market video wall", "Central wall", "Wall wash", "Low wall gradient", "Backdrop", "Rim", "GC kicker"))
        if out:
            for col in list(o.users_collection): col.objects.unlink(o)
            gone += 1
    return gone


def _steam_material():
    mt = bpy.data.materials.get("Replica steam")
    if mt: return mt
    mt = bpy.data.materials.new("Replica steam"); mt.use_nodes = True; b = mt.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (.9, .9, .92, 1); b.inputs["Roughness"].default_value = 1.0
    b.inputs["Alpha"].default_value = .16
    try: mt.blend_method = "BLEND"
    except Exception: pass
    return mt


def replica_materials(m):
    m = G.floor_materials(m)
    m = dict(m, brass=G._mat("Replica bright brass", (.80, .50, .15), 1, .30))
    return dict(m,
        screen_iron=G._painted("Replica dark iron", (.035, .032, .03), (.08, .065, .055), 3, rough=.45, metal=.8, bump=.2),
        mahogany=G._painted("Replica desk mahogany", (.09, .025, .015), (.17, .05, .025), 3, rough=.42, stretch=(1, 1, 4)),
        panel_black=G._mat("Replica goods panel black", (.008, .008, .010), 0, .35, (.004, .012, .008), .5),
        parchment=G._mat("Replica parchment", (.80, .66, .42), 0, .8),
        steel=G._mat("Replica silver", (.82, .84, .86), 1, .22, (.85, .88, .95), .35),
        steam=_steam_material(),
        leather_red=G._painted("Replica chair leather", (.18, .035, .03), (.30, .07, .05), 6, rough=.45, bump=.2),
        bright_gold=G._mat("Replica bright gold", (1.0, .70, .22), 1, .22),
        emblem_gold=G._mat("Replica emblem gold", (1.0, .72, .25), 1, .25, (1.0, .62, .18), 1.2),
        wall_iron=G._painted("Replica wall iron", (.022, .019, .019), (.045, .036, .031), .6, rough=.45, metal=.6, bump=.08),
        green_tube=G._mat("Replica green lamp tube", (.15, .9, .35), 0, .15, (.20, 1.0, .40), 9.0),
        platform_ring=G._mat("Replica platform brass", (.75, .50, .16), 1, .25),
        floor_dark=G._mat("Replica polished floor", (.035, .03, .032), .3, .26),
    )


# ------------------------------------------------------------------ the big screen
def _curve_point(u):
    """A point on the curved screen at u in [-1, 1] (x across), the ends coming forward by SCREEN_SAG."""
    x = u * SCREEN_HALF
    return Vector((x, SCREEN_Y - SCREEN_SAG * u * u, 0))


def big_screen(m):
    import studio_pictures as SP
    live = live_screen()
    if bpy.data.objects.get("Replica emerald screen") is None:      # story_screens may have made it already
        _backdrop(SP.emerald_backdrop(1024, 512) if live else SP.emerald_chart(2048, 880), live)
    _frame(m)


def _backdrop(pic, live=True):
    mat = G._picture_material("Replica emerald backdrop" if live else "Replica emerald chart", pic, 3.0 if live else 2.6)
    me = bpy.data.meshes.new("Replica emerald screen"); vs, fs, uvs = [], [], []
    n = 32
    for i in range(n + 1):
        u = -1 + 2 * i / n; p = _curve_point(u)
        vs += [(p.x, p.y, SCREEN_Z0), (p.x, p.y, SCREEN_Z1)]
    for i in range(n): fs.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    me.from_pydata(vs, [], fs); uv = me.uv_layers.new()
    for f in me.polygons:
        for li, vi in zip(f.loop_indices, f.vertices):
            i, top = vi // 2, vi % 2; uv.data[li].uv = (i / n, top)
    me.materials.append(mat)
    o = bpy.data.objects.new("Replica emerald screen", me); bpy.context.scene.collection.objects.link(o); o[G.TAG] = True
    try: o.visible_shadow = False
    except Exception: pass
    G._made.append(o)
    return o


def _frame(m):
    # the frame: thick bars following the curve top and bottom, posts at the ends, cut corners, rivets
    p = Piece("Replica screen frame", m); n = 16
    for i in range(n):
        u0, u1 = -1 + 2 * i / n, -1 + 2 * (i + 1) / n; a, b = _curve_point(u0), _curve_point(u1)
        mid = (a + b) / 2; d = b - a; rz = math.atan2(d.y, d.x); L = d.length + .02
        for z, hh in ((SCREEN_Z1 + .25, .50), (SCREEN_Z0 - .22, .44)):
            p.box("brass", T(mid.x, mid.y - .06, z, rz), (L, .24, hh))
            p.box("brass", T(mid.x, mid.y - .19, z + (.17 if z > 3 else -.15), rz), (L, .04, .06))
            p.box("screen_iron", T(mid.x, mid.y - .005, z - (.10 if z > 3 else -.10), rz), (L, .08, .05))
        p.ball("brass", T(mid.x, mid.y - .19, SCREEN_Z1 + .25), .055, 8); p.ball("brass", T(mid.x, mid.y - .19, SCREEN_Z0 - .22), .055, 8)
    for s in (-1, 1):
        e = _curve_point(s); rz = -s * math.atan(2 * SCREEN_SAG / SCREEN_HALF)
        p.box("brass", T(e.x + s * .22, e.y - .06, (SCREEN_Z0 + SCREEN_Z1) / 2, rz), (.48, .26, SCREEN_Z1 - SCREEN_Z0 + .94))
        p.rivets("brass", (e.x + s * .22, e.y - .20, SCREEN_Z0 - .1), (e.x + s * .22, e.y - .20, SCREEN_Z1 + .1), 10, .05)
        for z, sz in ((SCREEN_Z1 + .2, 1), (SCREEN_Z0 - .2, -1)):          # the cut corners, bolted plates
            p.box("brass", T(e.x - s * .12, e.y - .08, z - sz * .14, rz) @ Matrix.Rotation(s * sz * math.pi / 4, 4, "Y"), (.50, .10, .20))
            p.cyl("brass", T(e.x + s * .14, e.y - .14, z, 0, FACE), .09, .06, 16)
    # a dark iron surround behind it all, so the frame reads against the wall
    p.box("screen_iron", T(0, SCREEN_Y + .12, (SCREEN_Z0 + SCREEN_Z1) / 2 + .2), (2 * SCREEN_HALF + 1.2, .06, SCREEN_Z1 - SCREEN_Z0 + 1.6))
    p.done()


def live_screen():
    """Moves the episode's own lead screen (its story's real candles, title, move, note and price axis, built from the
    episode data by newsroom_trading_floor.py) onto the big emerald screen, scaled to fill it, and returns whether it was
    there. Without it (an older newsroom file) the screen shows a fixed chart picture instead."""
    root = bpy.data.objects.get(LIVE_ROOT)
    if root is None: return False
    if bpy.context.scene.get("gc_story_screens"):          # the screen follows the stories: the lead screen waits behind
        root.matrix_world = Matrix.Translation((0, HIDE_Y, (SCREEN_Z0 + SCREEN_Z1) / 2))
        return True
    w0, h0 = 1.80, 1.0125                                  # video_wall's lead screen size
    k = min(2 * SCREEN_HALF * .92 / w0, (SCREEN_Z1 - SCREEN_Z0) * .90 / h0)
    root.matrix_world = Matrix.Translation((0, SCREEN_Y - .025, (SCREEN_Z0 + SCREEN_Z1) / 2)) @ Matrix.Diagonal((k, k, k, 1))
    root[G.TAG + "_live"] = True
    # the lead screen was keyed by the wall dimmer before the studio was built, so it is recoloured, not re-lit
    _emeraldize([o for o in bpy.context.scene.objects if _in_live_screen(o)], boost=1.0)
    return True


# ------------------------------------------------------------------ the big screen follows the stories (Dec 23)
EMERALD = {"Header bar navy": (.010, .16, .07), "Chart grid": (.10, .55, .25), "Accent": (1.0, .72, .20)}


def _emeraldize(objs, boost=1.6):
    """Turns the story screens' navy and blue to the picture's emerald and makes them glow brighter (done before the wall
    dimmer keys the wall's light, so the boost holds)."""
    seen = set()
    for o in objs:
        for sl in getattr(o, "material_slots", []):
            mt = sl.material
            if not mt or mt.name in seen or not mt.use_nodes: continue
            seen.add(mt.name)
            col = next((c for k, c in EMERALD.items() if mt.name.startswith(k)), None)
            if mt.name.startswith("Bar "): continue   # bars keep their own strength (Dec 23 polish: the BEFORE bar went white)
            for nd in mt.node_tree.nodes:
                if nd.type == "EMISSION":
                    nd.inputs["Strength"].default_value *= boost
                    if col: nd.inputs["Color"].default_value = (*col, 1)
                elif nd.type == "BSDF_PRINCIPLED" and nd.inputs["Emission Strength"].default_value > 0:
                    nd.inputs["Emission Strength"].default_value *= boost
                    if col: nd.inputs["Emission Color"].default_value = (*col, 1)
    return len(seen)


def story_scenes(beats):
    """The show's stories in the order they come up: [(scene, [start seconds of its beats])], one entry per distinct story
    (by its label, title and metric). A beat without a scene keeps the story before it on screen."""
    out, idx = [], {}
    for b in beats:
        sc = b.get("scene")
        if not isinstance(sc, dict) or not (sc.get("title") or sc.get("metric")): continue
        key = (str(sc.get("label", "")), str(sc.get("title", "")), str(sc.get("metric", "")))
        if key not in idx: idx[key] = len(out); out.append((sc, []))
        out[idx[key]][1].append(float(b.get("start", 0.0)))
    return out


def screen_plan(beats):
    """[(start seconds, story index)] each time the story on the big screen changes."""
    keys = {}
    for k, (sc, _) in enumerate(story_scenes(beats)):
        keys[(str(sc.get("label", "")), str(sc.get("title", "")), str(sc.get("metric", "")))] = k
    plan, cur = [], None
    for b in beats:
        sc = b.get("scene")
        if not isinstance(sc, dict): continue
        k = keys.get((str(sc.get("label", "")), str(sc.get("title", "")), str(sc.get("metric", ""))))
        if k is None or k == cur: continue
        plan.append((float(b.get("start", 0.0)), k)); cur = k
    if plan: plan[0] = (0.0, plan[0][1])
    return plan


def story_screens(beats, fr):
    """One full-size chart screen per story (its real candles, name, price, move and note, drawn by the newsroom's own
    chart builder), all on the big screen; only the story being talked about stands in front, the rest wait behind the
    backdrop, switched at the beats (constant keys). Returns how many screens it made (0: none, the lead screen stays).
    Call it before the wall dimmer, so the screen dims with the wall on close shots."""
    import json, os
    if G.set_style() != "replica" or os.environ.get("GOLDCANDLE_STORY_SCREENS", "1") == "0": return 0
    stories = story_scenes(beats); plan = screen_plan(beats)
    if not stories: return 0
    import newsroom_trading_floor as NT
    import studio_pictures as SP
    get = bpy.data.materials.get
    mats = dict(bezel=get("GC monitor iron") or G._mat("Replica bezel", (.05, .05, .05), .5, .5),
                brass=get("GC painted brass") or G._mat("Replica brass", (.8, .5, .15), 1, .3))
    try: ep = json.loads(bpy.context.scene.get("goldcandle_episode") or "{}")
    except Exception: ep = {}
    ep = dict(house=ep.get("house", ""), date=ep.get("date", ""), lang=ep.get("lang"), house_fr=ep.get("house_fr"))
    w0, h0 = 1.80, 1.0125
    k_ = min(2 * SCREEN_HALF * .92 / w0, (SCREEN_Z1 - SCREEN_Z0) * .90 / h0); zc = (SCREEN_Z0 + SCREEN_Z1) / 2
    roots, made = [], []
    for i, (sc_, _) in enumerate(stories):
        before = set(bpy.data.objects)
        scr = NT.Screen(f"Replica story {i}", (0, HIDE_Y, zc), w0, h0, 0, .045, None, mats)
        NT.chart_tile(scr, sc_, ep, mats, big=True)
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            if o.name.startswith((f"Replica story {i} bezel", f"Replica story {i} bolt", f"Replica story {i} panel")):
                for col in list(o.users_collection): col.objects.unlink(o)
            else:
                o[G.TAG] = True; made.append(o)
        r = scr.root; r.scale = (k_, k_, k_); roots.append(r)
    _emeraldize(made)
    _backdrop(SP.emerald_backdrop(1024, 512), True)
    for i, r in enumerate(roots):
        for t, k in plan:
            r.location = (0, SCREEN_Y - .025 if k == i else HIDE_Y, zc); r.keyframe_insert("location", index=1, frame=fr(t))
        ad = r.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points: kp.interpolation = "CONSTANT"
    bpy.context.scene["gc_story_screens"] = len(roots)
    return dict(stories=len(roots), switches=len(plan), titles=[str(s.get("title", ""))[:40] for s, _ in stories])


def top_works(m):
    """Above the screen: the emerald crystal in a brass cage, a green lamp tube either side, copper pipes arching over,
    a pressure gauge top left, a gear top right, two chimney stacks at the corners."""
    p = Piece("Replica top works", m); y = SCREEN_Y - .02; zt = SCREEN_Z1 + .50
    # crystal cage
    p.box("brass", T(0, y - .05, zt + .10), (.80, .30, .20))
    for sx in (-1, 1):
        p.box("brass", T(sx * .30, y - .05, zt + .55) @ Matrix.Rotation(sx * .12, 4, "Y"), (.08, .22, .80))
    p.box("brass", T(0, y - .05, zt + .98), (.70, .26, .12))
    p.cyl("brass", T(0, y - .05, zt + 1.10), .16, .14, 16, r2=.06)
    p.done()
    c = Piece("Replica emerald crystal", m)
    c.cyl("emerald", T(0, y - .05, zt + .70) @ Matrix.Diagonal((.8, .8, 1, 1)), .26, .44, 8, r2=.05, smooth=False)
    c.cyl("emerald", T(0, y - .05, zt + .36) @ Matrix.Rotation(math.pi, 4, "X") @ Matrix.Diagonal((.8, .8, 1, 1)), .26, .26, 8, r2=.03, smooth=False)
    c.done(shadows=False)
    q = Piece("Replica pipes and dials", m)
    for sx in (-1, 1):                                                   # green lamp tubes
        x = sx * 1.25
        q.cyl("brass", T(x, y - .02, zt + .08), .13, .14, 20); q.cyl("green_tube", T(x, y - .02, zt + .42), .085, .56, 20)
        q.cyl("brass", T(x, y - .02, zt + .76), .12, .12, 20); q.cyl("brass", T(x, y - .02, zt + .85), .05, .10, 12)
        for k in range(4):
            a = k * math.pi / 2
            q.rod("brass", (x + .10 * math.cos(a), y - .02 + .10 * math.sin(a), zt + .14), (x + .10 * math.cos(a), y - .02 + .10 * math.sin(a), zt + .70), .012, 6)
    # copper pipes: up from behind the frame's ends, over in an arch toward the crystal, into the cage
    for sx in (-1, 1):
        pts = [(sx * 2.55, y + .05, zt), (sx * 2.55, y + .05, zt + .55), (sx * 2.35, y + .05, zt + .85), (sx * 1.85, y + .05, zt + .98), (sx * .45, y + .05, zt + .98)]
        for a, b in zip(pts, pts[1:]): q.rod("copper", a, b, .075, 14)
        for a in pts[1:-1]: q.ball("copper", Matrix.Translation(a), .085, 12)
        q.cyl("brass", T(pts[0][0], y + .05, zt + .3), .10, .08, 16)
        q.box("brass", T(sx * .50, y + .05, zt + .98) @ Matrix.Rotation(math.pi / 2, 4, "Y"), (.10, .2, .2))
    # pressure gauge, top left
    Gm = T(-1.95, y - .10, zt + .45, 0, FACE)
    q.cyl("brass", Gm, .30, .08, 32); q.cyl("parchment", Gm @ Matrix.Translation((0, 0, .045)), .24, .01, 32)
    for j in range(9):
        a = math.radians(225 - j * 34)
        q.box("screen_iron", Gm @ Matrix.Translation((.19 * math.cos(a), .19 * math.sin(a), .052)) @ Matrix.Rotation(a, 4, "Z"), (.05, .012, .006))
    q.box("onair", Gm @ Matrix.Translation((.04, .05, .058)) @ Matrix.Rotation(.9, 4, "Z"), (.18, .016, .006))
    q.cyl("brass", Gm @ Matrix.Translation((0, 0, .06)), .025, .02, 10)
    # gear, top right
    Gg = T(1.95, y - .06, zt + .50, 0, FACE); r = .36
    q.cyl("brass", Gg, r, .07, 40); q.cyl("screen_iron", Gg @ Matrix.Translation((0, 0, .04)), r * .32, .06, 20)
    for j in range(16):
        a = 2 * math.pi * j / 16
        q.box("brass", Gg @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((r + .045, 0, 0)), (.09, .08, .07))
    for j in range(5):
        a = 2 * math.pi * j / 5
        q.box("screen_iron", Gg @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((r * .62, 0, .04)), (.16, .07, .02))
    # chimney stacks at the corners
    for sx in (-1, 1):
        q.cyl("screen_iron", T(sx * 3.05, y + .02, zt + .55), .13, .95, 18); q.cyl("brass", T(sx * 3.05, y + .02, zt + 1.04), .17, .08, 18)
        q.cyl("brass", T(sx * 3.05, y + .02, zt + .12), .16, .08, 18)
    q.done()


# ------------------------------------------------------------------ goods panels and lanterns
def goods_panels(m):
    along, w, z0, z1 = PANEL; h = z1 - z0; out = []
    for k, s in enumerate((-1, 1)):
        c, rz, inw = side_wall_frame(s, along)
        W = Matrix.Translation((c.x, c.y, (z0 + z1) / 2)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Diagonal((PANEL_SCALE,) * 3 + (1,))
        L = lambda x, y, z: W @ Matrix.Translation((x, y, z))
        p = Piece(f"Replica goods panel {'L' if s < 0 else 'R'}", m)
        p.box("panel_black", L(0, -.06, 0), (w, .06, h))
        for sx in (-1, 1): p.box("brass", L(sx * (w / 2 + .05), -.10, 0), (.12, .14, h + .22))
        for sz in (-1, 1): p.box("brass", L(0, -.10, sz * (h / 2 + .05)), (w + .22, .14, .12))
        p.box("brass", L(0, -.11, 0), (.06, .08, h)); p.box("brass", L(0, -.11, 0), (w, .08, .06))
        for sx in (-1, 1):
            for sz in (-1, 1): p.cyl("brass", L(sx * (w / 2 + .05), -.18, sz * (h / 2 + .05)) @ Matrix.Rotation(FACE, 4, "X"), .07, .04, 14)
        q = w / 4; zq = h / 4; y = -.20; lo = lambda sz: sz * zq - zq * .55          # cell centres and their floors
        if s < 0:
            # top left: gold ore nuggets; top right: potion bottles; bottom left: cloth bolts; bottom right: gold bars
            for i, (dx, dz, r) in enumerate(((-.12, 0, .10), (.05, 0, .09), (.15, 0, .07), (-.03, .11, .08), (.10, .09, .06))):
                p.ball("emblem_gold" if i % 2 else "ore", L(-q + dx, y, lo(1) + .07 + dz) @ Matrix.Diagonal((1, .8, .85, 1)), r, 7)
            for i, (dx, key, hh) in enumerate(((-.12, "potion_red", .16), (.02, "potion_violet", .20), (.15, "potion_red", .14))):
                x = q + dx; zb = lo(1)
                p.lathe(key, L(x, y, zb), [(.0, 0), (.06, 0), (.07, .05), (.065, hh * .55), (.03, hh * .75), (.022, hh), (.0, hh)], 16)
                p.cyl("timber", L(x, y, zb + hh + .02), .024, .05, 8)
            for i, (dz, key) in enumerate(((.06, "cloth_red"), (.06, "cloth_blue"), (.17, "cloth_red"))):
                x = -q - .10 + i * .14 if i < 2 else -q + .0
                p.cyl(key, L(x, y, lo(-1) + dz + (.05 if i == 2 else 0)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Rotation(.0, 4, "Y"), .065, .24, 20)
            for row, cnt in enumerate((3, 2, 1)):
                for i in range(cnt):
                    x = q - (cnt - 1) * .075 + i * .15
                    p.box("emblem_gold", L(x, y, lo(-1) + .035 + row * .07), (.13, .17, .06))
        else:
            # top left: emerald crystals; top right: silver bars; bottom left: a leather hide; bottom right: a coin sack
            for dx, hh, tilt in ((-.10, .26, -.25), (.02, .34, 0), (.13, .22, .3), (-.02, .16, .5)):
                M = L(-q + dx, y, lo(1)) @ Matrix.Rotation(tilt, 4, "Y")
                p.cyl("emerald", M @ Matrix.Translation((0, 0, hh * .4)), .055, hh * .8, 6, r2=.04, smooth=False)
                p.cyl("emerald", M @ Matrix.Translation((0, 0, hh * .9)), .04, hh * .2, 6, r2=0, smooth=False)
            for row, cnt in enumerate((3, 2)):
                for i in range(cnt):
                    x = q - (cnt - 1) * .08 + i * .16
                    p.box("steel", L(x, y, lo(1) + .035 + row * .07), (.14, .18, .06))
            hide = [(-.20, -.10), (-.14, -.17), (0, -.15), (.14, -.18), (.21, -.08), (.17, .08), (.20, .16), (.04, .14),
                    (-.10, .17), (-.19, .10)]
            me_pts = [L(-q + x * .9, y + .045, lo(-1) + .19 + z * .9) @ Vector((0, 0, 0)) for x, z in hide]
            cx = sum(me_pts, Vector()) / len(me_pts)
            bm = p.bm; vs = [bm.verts.new(v) for v in me_pts]; vc = bm.verts.new(cx + Vector((0, 0, 0)))
            idx = p._slot("leather")
            for i in range(len(vs)):
                f = bm.faces.new((vc, vs[i], vs[(i + 1) % len(vs)])); f.material_index = idx; f.smooth = True
            p.ball("leather", L(q, y, lo(-1) + .13) @ Matrix.Diagonal((1, .85, 1.0, 1)), .14, 14)
            p.cyl("leather", L(q, y, lo(-1) + .28), .06, .06, 12, r2=.09)
            p.torus("rope", L(q, y, lo(-1) + .245), .065, .012, 20, 6)
            for i in range(5):
                p.cyl("emblem_gold", L(q - .16 + i * .04, y - .08, lo(-1) + .012 + (i % 2) * .015), .035, .012, 14)
        # the green lantern under the panel, on a brass bracket
        p.box("brass", L(0, -.20, -h / 2 - .14), (.12, .30, .05))
        p.cyl("brass", L(0, -.32, -h / 2 - .22), .085, .05, 16)
        p.lathe("green_glass", L(0, -.32, -h / 2 - .48), [(0, 0), (.06, .01), (.09, .08), (.085, .22), (.06, .26), (0, .26)], 16)
        p.cyl("brass", L(0, -.32, -h / 2 - .52), .09, .06, 16)
        p.done()
        out.append(tuple(round(v, 2) for v in c))
        # a soft light in front so the goods read (no shadows of the anchors on the panel)
        Lt = bpy.data.lights.new(f"Replica panel light {'L' if s < 0 else 'R'}", "AREA"); Lt.size = 1.0; Lt.energy = 140
        Lt.color = (1.0, .85, .62)
        try: Lt.use_shadow = False
        except Exception: pass
        lo_ = bpy.data.objects.new(Lt.name, Lt); bpy.context.scene.collection.objects.link(lo_)
        P = W @ Vector((0, -1.1, .3)); lo_.location = P
        lo_.rotation_euler = ((W @ Vector((0, 0, 0))) - P).to_track_quat("-Z", "Y").to_euler(); lo_[G.TAG] = True
    return out


# ------------------------------------------------------------------ windows and banners
def arched_windows(m):
    import studio_pictures as SP
    along, w, zs, hs = WINDOW; r = w / 2; out = []
    for s in (-1, 1):
        c, rz, inw = side_wall_frame(s, along); zc = zs + hs / 2
        W = Matrix.Translation((c.x, c.y, zc)) @ Matrix.Rotation(rz, 4, "Z")
        mat = G._picture_material(f"Replica harbour {'L' if s < 0 else 'R'}", SP.harbour_dusk(1024, 1100, seed=7 + (s > 0)), 1.35)
        G._arched_picture(f"Replica harbour {'L' if s < 0 else 'R'}", mat, W @ Matrix.Translation((0, -.04, 0)), w, hs)
        p = Piece(f"Replica window {'L' if s < 0 else 'R'}", m)
        L = lambda x, y, z: W @ Matrix.Translation((x, y, z))
        for sx in (-1, 1): p.box("screen_iron", L(sx * (r + .09), -.08, 0), (.18, .16, hs))
        n = 18
        for i in range(n):
            a0, a1 = math.pi * i / n, math.pi * (i + 1) / n; am = (a0 + a1) / 2; rr = r + .09
            P = Vector((rr * math.cos(am), 0, hs / 2 + rr * math.sin(am))); seg = 2 * rr * math.sin((a1 - a0) / 2) + .03
            p.box("screen_iron", W @ Matrix.Translation((P.x, -.08, P.z)) @ Matrix.Rotation(-(am - math.pi / 2), 4, "Y"), (seg, .16, .18))
        for x in (-r / 2, 0, r / 2): p.box("screen_iron", L(x, -.06, 0), (.04, .05, hs))
        for z in (-hs / 2 + hs / 4, 0, hs / 4): p.box("screen_iron", L(0, -.06, z), (w, .05, .035))
        p.box("screen_iron", L(0, -.06, hs / 2), (w, .05, .05))
        for k in range(1, 6):                                     # spokes in the arch
            a = math.pi * k / 6
            p.rod("screen_iron", L(0, -.06, hs / 2) @ Vector((0, 0, 0)), L(r * math.cos(a), -.06, hs / 2 + r * math.sin(a)) @ Vector((0, 0, 0)), .018, 6)
        p.torus("screen_iron", L(0, -.06, hs / 2) @ Matrix.Rotation(math.pi / 2, 4, "X"), r * .42, .02, 24, 6)
        p.box("timber", L(0, -.24, -hs / 2 - .07), (w + .5, .40, .12))
        p.box("brass", L(0, -.44, -hs / 2 - .07), (w + .5, .02, .04))
        p.done()
        # banner hung in front of the window's outer edge, green with gold trim and a gold candle
        b = Piece(f"Replica banner {'L' if s < 0 else 'R'}", m)
        cb, rzb, inwb = side_wall_frame(s, min(G.SIDE_LEN - .25, along + r + .05))
        B = Matrix.Translation((cb.x + inwb.x * .25, cb.y + inwb.y * .25, 4.75)) @ Matrix.Rotation(rzb, 4, "Z")
        LB = lambda x, y, z: B @ Matrix.Translation((x, y, z))
        b.rod("brass", B @ Vector((-.36, 0, .92)), B @ Vector((.36, 0, .92)), .025)
        for sx in (-1, 1): b.ball("brass", LB(sx * .38, 0, .92), .04, 8)
        b.box("banner", LB(0, 0, .15), (.60, .02, 1.5))
        for sx in (-1, 1):
            b.box("banner", LB(sx * .15, 0, -.72) @ Matrix.Rotation(sx * .9, 4, "Y"), (.42, .02, .36))
        for sx in (-1, 1): b.box("bright_gold", LB(sx * .27, -.015, .15), (.035, .01, 1.5))
        b.box("bright_gold", LB(0, -.015, .86), (.60, .01, .04))
        b.box("bright_gold", LB(0, -.02, .25), (.09, .01, .46)); b.box("bright_gold", LB(0, -.02, .55), (.02, .01, .16))
        b.box("bright_gold", LB(0, -.02, .02), (.20, .01, .03))
        b.done()
        out.append(tuple(round(v, 2) for v in c))
    return out


# ------------------------------------------------------------------ the desk
def desk_front(m, arc):
    cx, cy = (arc["cx"], arc["cy"]) if isinstance(arc, dict) else (0.0, -4.29)
    rf = (arc.get("rf") if isinstance(arc, dict) else None) or 2.54
    top = (arc.get("top") if isinstance(arc, dict) else None) or 1.225
    p = Piece("Replica desk front", m)
    pt = lambda a, rr: Vector((cx + rr * math.sin(a), cy + rr * math.cos(a)))
    for a in (-.98, -.70, -.42, .42, .70, .98):                       # brass posts between the wood panels
        P = pt(a, rf + .035); rz = -a
        p.box("brass", T(P.x, P.y, (top - .12) / 2 + .04, rz), (.16, .07, top - .16))
        p.box("brass", T(P.x, P.y - .0, .58, rz) @ Matrix.Rotation(math.pi / 4, 4, "Y"), (.12, .06, .12))
        p.ball("brass", T(*(pt(a, rf + .06)), .58), .025, 6)
    for a0 in range(-48, 48, 3):                                      # a gold rail along the bottom and the top of the front
        a = math.radians(a0); b_ = math.radians(a0 + 3); P0, P1 = pt(a, rf + .03), pt(b_, rf + .03)
        mid = (P0 + P1) / 2; d = P1 - P0; rz = math.atan2(d.y, d.x)
        p.box("brass", T(mid.x, mid.y, .10, rz), (d.length + .01, .05, .05))
        p.box("brass", T(mid.x, mid.y, top - .17, rz), (d.length + .01, .05, .04))
    # the cartouche: a brass hexagon plate, a dark inset, seven gold candles rising, small brass wings
    yb = cy + rf + .045; zc = .60
    poly = [(-.80, 0), (-.60, .30), (.60, .30), (.80, 0), (.60, -.30), (-.60, -.30)]
    for (x0, z0), (x1, z1) in zip(poly, poly[1:] + poly[:1]):
        mx, mz = (x0 + x1) / 2, (z0 + z1) / 2; L = math.hypot(x1 - x0, z1 - z0); a = math.atan2(z1 - z0, x1 - x0)
        p.box("bright_gold", Matrix.Translation((mx, yb - .01, zc + mz)) @ Matrix.Rotation(-a, 4, "Y"), (L + .06, .06, .07))
    p.box("screen_iron", Matrix.Translation((0, yb + .005, zc)), (1.32, .03, .54))
    for i, hgt in enumerate((.12, .17, .14, .22, .19, .27, .33, .38)):
        x = -.42 + i * .12; zb = zc - .20
        p.box("emblem_gold", Matrix.Translation((x, yb - .03, zb + hgt / 2)), (.07, .02, hgt))
        p.box("emblem_gold", Matrix.Translation((x, yb - .03, zb + hgt / 2 + .01)), (.012, .022, hgt + .08))
    p.done()
    # papers on the counter, right of centre (the picture's documents)
    q = Piece("Replica desk papers", m)
    for i, (x, y, r) in enumerate(((.55, -1.30, .15), (.72, -1.36, -.1))):
        q.box("parchment", T(x, y, top + .004 + i * .003, r), (.32, .22, .004))
    q.done(shadows=False)
    # the desk facade itself in dark wood (its own material slots; the object stays as it is)
    return _swap(("Desk facade", "Desk fascia inset", "Desk pedestal"), m["mahogany"])


def _swap(prefixes, mat):
    """Gives every object whose name starts with one of prefixes the material mat (object-level slots, so shared meshes
    and materials elsewhere are untouched)."""
    n = 0
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or not o.name.startswith(prefixes): continue
        for sl in o.material_slots: sl.link = "OBJECT"; sl.material = mat
        n += 1
    return n


def dark_room(m):
    """The picture's room is dark riveted iron and glass, not brown wood: the walls behind and beside the screen turn to
    dark iron, the stone floor to dark polished stone."""
    return dict(walls=_swap(("Central wall", "Angled side wall", "Market video wall"), m["wall_iron"]),
                floor=_swap(("Studio floor",), m["floor_dark"]))


def platform(m, arc):
    cy = (arc["cy"] if isinstance(arc, dict) else -4.29) + 2.9
    p = Piece("Replica round platform", m)
    p.cyl("floor_dark", T(0, cy, .015), 6.3, .03, 160)
    p.torus("platform_ring", T(0, cy, .03), 4.6, .04, 160, 8)
    for rr in (4.25, 4.10, 2.9, 5.6):
        p.torus("platform_ring", T(0, cy, .031), rr, .014, 128, 4)
    p.done()


def back_window(m):
    """The picture's room opens to the sky behind the screen: a tall arched window in the back wall above the screen and
    its pipes, dusk sky and the harbour's far hills seen through dark iron tracery. Fills the bare wall above the set."""
    import studio_pictures as SP
    w, hs, zb, y = 4.4, .45, 4.95, 2.56; r = w / 2
    W = Matrix.Translation((0, y, zb + hs / 2))
    mat = G._picture_material("Replica back sky", SP.harbour_dusk(1400, 900, seed=21), .9)
    G._arched_picture("Replica back sky", mat, W, w, hs, segs=24)
    p = Piece("Replica back window", m); L = lambda x, yy, z: W @ Matrix.Translation((x, yy, z))
    for sx in (-1, 1): p.box("screen_iron", L(sx * (r + .1), -.05, 0), (.2, .12, hs))
    n = 24
    for i in range(n):
        a0, a1 = math.pi * i / n, math.pi * (i + 1) / n; am = (a0 + a1) / 2; rr = r + .1
        P = Vector((rr * math.cos(am), 0, hs / 2 + rr * math.sin(am))); seg = 2 * rr * math.sin((a1 - a0) / 2) + .03
        p.box("screen_iron", W @ Matrix.Translation((P.x, -.05, P.z)) @ Matrix.Rotation(-(am - math.pi / 2), 4, "Y"), (seg, .12, .2))
    for x in (-r * .66, -r * .33, 0, r * .33, r * .66): p.box("screen_iron", L(x, -.04, 0), (.05, .05, hs))
    for k in range(1, 8):
        a = math.pi * k / 8
        p.rod("screen_iron", L(0, -.04, hs / 2) @ Vector((0, 0, 0)), L(r * math.cos(a), -.04, hs / 2 + r * math.sin(a)) @ Vector((0, 0, 0)), .025, 6)
    for rr in (r * .45, r * .78):
        n2 = 20
        for i in range(n2):
            a0, a1 = math.pi * i / n2, math.pi * (i + 1) / n2; am = (a0 + a1) / 2
            P = Vector((rr * math.cos(am), 0, hs / 2 + rr * math.sin(am))); seg = 2 * rr * math.sin((a1 - a0) / 2) + .02
            p.box("screen_iron", W @ Matrix.Translation((P.x, -.04, P.z)) @ Matrix.Rotation(-(am - math.pi / 2), 4, "Y"), (seg, .05, .05))
    p.box("screen_iron", L(0, -.04, -hs / 2 + .02), (w + .2, .08, .08))
    p.done()


def warm_lamps(m):
    """A brass hanging lamp over each goods panel, as in the picture, lit warm, and a soft warm fill over the desk."""
    along, w, z0, z1 = PANEL; n = 0
    z1 = (z0 + z1) / 2 + (z1 - z0) / 2 * PANEL_SCALE
    p = Piece("Replica panel lamps", m)
    for s in (-1, 1):
        c, rz, inw = side_wall_frame(s, along); P = Vector((c.x, c.y, z1 + .45)) + Vector((inw.x, inw.y, 0)) * .55
        p.rod("brass", Vector((c.x, c.y, z1 + .75)) + Vector((inw.x, inw.y, 0)) * .05, P + Vector((0, 0, .30)), .02, 8)
        p.lathe("brass", Matrix.Translation(P), [(.0, .30), (.05, .28), (.10, .14), (.22, .0), (.20, -.02), (.0, .02)], 20)
        p.ball("lamp", Matrix.Translation(P - Vector((0, 0, .03))), .07, 10)
        L = bpy.data.lights.new(f"Replica panel lamp {'L' if s < 0 else 'R'}", "POINT"); L.energy = 90; L.color = (1.0, .70, .38)
        L.shadow_soft_size = .15
        o = bpy.data.objects.new(L.name, L); bpy.context.scene.collection.objects.link(o); o.location = P - Vector((0, 0, .12)); o[G.TAG] = True
        n += 1
    p.done()
    return n


def desk_details(m, arc):
    """The picture's desk: brass studs along the counter's edge and the foot of the front, and a tall buttoned leather chair
    behind the lead anchor (its back ends below his shoulders, so it frames him and never covers his face)."""
    cx, cy = (arc["cx"], arc["cy"]) if isinstance(arc, dict) else (0.0, -4.29)
    rf = (arc.get("rf") if isinstance(arc, dict) else None) or 2.54
    top = (arc.get("top") if isinstance(arc, dict) else None) or 1.225
    p = Piece("Replica desk studs", m); pt = lambda a, rr: Vector((cx + rr * math.sin(a), cy + rr * math.cos(a)))
    for a0 in range(-50, 51, 4):
        a = math.radians(a0)
        for z, rr in ((top - .05, rf + .07), (.20, rf + .06)):
            P = pt(a, rr); p.ball("brass", Matrix.Translation((P.x, P.y, z)), .022, 6)
    p.done()
    g = bpy.data.objects.get("grix body") or bpy.data.objects.get("Grix body")
    gx = g.matrix_world.translation.x if g else 0.0
    c = Piece("Replica anchor chair", m); y = .42
    c.box("leather_red", T(gx, y, 1.62), (.82, .16, .86))
    c.cyl("leather_red", T(gx, y, 2.05) @ Matrix.Rotation(math.pi / 2, 4, "Y"), .09, .82, 16)
    for sx in (-1, 1):
        c.box("brass", T(gx + sx * .43, y, 1.62), (.05, .18, .92))
    c.box("brass", T(gx, y, 1.17), (.90, .18, .05))
    for i in range(4):
        for j in range(3):
            c.ball("brass", Matrix.Translation((gx - .27 + i * .18, y - .085, 1.35 + j * .22)), .018, 6)
    c.cyl("screen_iron", T(gx, y + .05, .60), .05, 1.1, 12)
    c.done()


def steam(m):
    """Soft wisps of steam over the two chimney stacks (see-through, a few puffs, no extra lights)."""
    p = Piece("Replica steam", m); zt = SCREEN_Z1 + .50
    for sx in (-1, 1):
        for k, (dz, r, dx) in enumerate(((1.25, .16, 0), (1.45, .22, .06), (1.70, .28, .02), (1.98, .30, -.08))):
            p.ball("steam", Matrix.Translation((sx * 3.05 + sx * dx, SCREEN_Y - .02, zt + dz)) @ Matrix.Diagonal((1, .8, .9, 1)), r, 12)
    p.done(shadows=False)


def platform_lanterns(m, arc):
    """Short brass lantern posts on the platform's rim either side of the desk, warm glass, a small warm light each."""
    cy = (arc["cy"] if isinstance(arc, dict) else -4.29) + 2.9; n = 0
    p = Piece("Replica platform lanterns", m)
    for sx in (-1, 1):
        for a in (math.radians(70), math.radians(98)):
            x, y = sx * 4.35 * math.sin(a), cy + 4.35 * math.cos(a)
            p.cyl("brass", T(x, y, .08), .16, .12, 16); p.cyl("brass", T(x, y, .62), .05, 1.0, 12)
            p.cyl("brass", T(x, y, 1.14), .13, .05, 16)
            p.lathe("lamp", T(x, y, 1.16), [(0, 0), (.08, .02), (.10, .12), (.09, .26), (.06, .30), (0, .30)], 16)
            p.lathe("brass", T(x, y, 1.46), [(.13, 0), (.07, .08), (.02, .14), (0, .15)], 16)
            L = bpy.data.lights.new(f"Replica platform lantern {n}", "POINT"); L.energy = 35; L.color = (1.0, .62, .30)
            L.shadow_soft_size = .1
            o = bpy.data.objects.new(L.name, L); bpy.context.scene.collection.objects.link(o); o.location = (x, y, 1.30); o[G.TAG] = True
            n += 1
    p.done()
    return n


def build(m, arc):
    """The whole replica set; returns a short report for goblin_studio's log."""
    m = replica_materials(m); rep = {"cleared": clear_out(), "dark room": dark_room(m)}
    big_screen(m); rep["live screen"] = bool(bpy.data.objects.get(LIVE_ROOT)); top_works(m); back_window(m); rep["lamps"] = warm_lamps(m)
    rep["goods panels"] = goods_panels(m)
    rep["windows"] = arched_windows(m)
    rep["desk wood"] = desk_front(m, arc)
    platform(m, arc); desk_details(m, arc); steam(m)
    rep["platform lanterns"] = platform_lanterns(m, arc)
    return rep
