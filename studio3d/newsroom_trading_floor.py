"""GoldCandle trading floor: a Bloomberg-style market newsroom inside a goblin trading house (Dec 18).

Kevin: "polish the news room and make it look like a bloomberg or stock trading news room inside wow".
Called at the end of newsroom_grix.py, after grix_materials.apply() and before grix_hd.apply():
    import newsroom_trading_floor; newsroom_trading_floor.apply(head_world, cameras)

What it builds, all original procedural geometry (no game assets, no downloaded textures, no fonts but
the system's free DejaVu / Inter):
* palette: blue-black lacquer and graphite, brass and gold trim, amber terminal text, green/red ticks;
* an LED video wall of monitors behind the anchor: a large lead chart, side tiles, candlesticks drawn
  from the episode's real hourly price series, before/after bars, a movers board and a brand tile;
* two amber LED tickers that scroll the episode's real market wire (above the wall and behind the desk);
* goblin tech: a riveted brass frame, copper pipes with pressure gauges, big brass cogs, hanging
  industrial lamps with amber bulbs;
* the anchor desk keeps ChatGPT's exact counter footprint and height (counter centre z 1.14, height .17,
  centre y -1.02, depth 1.46), so Grix's hands rest where they always did; it gets a black lacquer top,
  a brighter gold edge, an amber light line and two small desk monitors outside the anchor's arms;
* lighting: warm key and amber rim on the anchor, cool blue spill from the wall, a polished floor.

Data rule (studio3d/README.md, gate 3): no invented charts or numbers. Every figure on the set comes
from the episode JSON that build_studio.py stored in the scene (scene['goldcandle_episode']). Without
one (look-dev previews), the bundled fixture studio3d/fixtures/sample-episode.json is used: the real
Dec 17 raid episode from data.kcaron.top, so the screens still show real data, with its own date.
"""
import bpy, math, json, pathlib
import painted_textures as PT
from mathutils import Vector

HERE = pathlib.Path(__file__).resolve().parent
TAG = "goldcandle_trading_floor"
WALL_Y = 2.60            # front face of ChatGPT's 'Market video wall' is at y 2.62
COUNTER_TOP = 1.14 + .17 / 2

AMBER = (1.0, .50, .08)
WHITE = (.86, .90, 1.0)
GREEN = (.12, .95, .42)
RED = (1.0, .16, .14)
CYAN = (.18, .62, 1.0)
GREY = (.42, .50, .62)
GOLD = (1.0, .66, .18)
BAR_BEFORE = (.16, .22, .28)    # the BEFORE bar: dim slate, so it never reads as a blank white panel (Dec 23 polish)
BAR_GLOW = (1.1, 1.6)           # emission strength of the BEFORE and NOW bars


# ------------------------------------------------------------------ episode data
def episode_data():
    raw = bpy.context.scene.get("goldcandle_episode")
    if raw:
        try: return json.loads(raw), False
        except Exception: pass
    fx = HERE / "fixtures" / "sample-episode.json"
    return json.loads(fx.read_text()), True


def tone_rgb(t):
    return GREEN if t == "up" else RED if t == "down" else AMBER


def ticker_items(ep):
    items = [(str(t), str(tone)) for t, tone in (ep.get("ticker") or [])]
    for s in ep.get("scenes", []):
        title, metric = str(s.get("title", "")).upper(), str(s.get("metric", ""))
        if title and metric: items.append((f"{title} {metric}", s.get("tone", "gold")))
    seen, out = set(), []
    for t in items:
        if t[0] not in seen: seen.add(t[0]); out.append(t)
    return out or [("GOLDCANDLE MARKET NEWS", "gold")]


# ------------------------------------------------------------------ materials
def _bsdf(name, c, metal=0.0, rough=.4, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if coat: b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = .03
    m.diffuse_color = (*c, 1)
    return m


def _emit(name, c, strength, clip=None):
    """Pure emission. clip=(cx, half_width) hides it outside a world-x window (scrolling tickers)."""
    key = f"{name}|{strength}|{clip}"
    if key in _EMIT: return _EMIT[key]
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; n, l = nt.nodes, nt.links
    for x in list(n): n.remove(x)
    out = n.new("ShaderNodeOutputMaterial"); em = n.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*c, 1); em.inputs["Strength"].default_value = strength
    if clip is None:
        l.new(em.outputs[0], out.inputs["Surface"])
    else:
        cx, hw = clip
        geo = n.new("ShaderNodeNewGeometry"); sep = n.new("ShaderNodeSeparateXYZ")
        sub = n.new("ShaderNodeMath"); sub.operation = "SUBTRACT"; sub.inputs[1].default_value = cx
        ab = n.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"
        lt = n.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = hw
        tr = n.new("ShaderNodeBsdfTransparent"); mix = n.new("ShaderNodeMixShader")
        l.new(geo.outputs["Position"], sep.inputs[0]); l.new(sep.outputs[0], sub.inputs[0]); l.new(sub.outputs[0], ab.inputs[0])
        l.new(ab.outputs[0], lt.inputs[0]); l.new(lt.outputs[0], mix.inputs[0])
        l.new(tr.outputs[0], mix.inputs[1]); l.new(em.outputs[0], mix.inputs[2]); l.new(mix.outputs[0], out.inputs["Surface"])
        if hasattr(m, "blend_method"): m.blend_method = "HASHED"
    m.diffuse_color = (*c, 1)
    try: m.cycles.emission_sampling = "NONE"  # small glyphs and chart marks: lit look, no light-sampling cost
    except Exception: pass
    _EMIT[key] = m
    return m


_EMIT = {}


def _screen_glow(name="Monitor panel glass"):
    """Dark blue CRT-style glass: faint scanlines and a soft vignette, so panels read as goblin monitors."""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; n, l = nt.nodes, nt.links
    for x in list(n): n.remove(x)
    out = n.new("ShaderNodeOutputMaterial"); em = n.new("ShaderNodeEmission")
    tc = n.new("ShaderNodeTexCoord"); it = n.new("ShaderNodeTexImage")
    it.image = PT.image("GC screen glass", PT.screen_glass()); it.extension = "EXTEND"
    sp = n.new("ShaderNodeSeparateXYZ"); cb = n.new("ShaderNodeCombineXYZ")  # the panel is flat in x/z
    l.new(tc.outputs["Generated"], sp.inputs[0]); l.new(sp.outputs[0], cb.inputs[0]); l.new(sp.outputs[2], cb.inputs[1])
    l.new(cb.outputs[0], it.inputs["Vector"]); l.new(it.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 1.0
    l.new(em.outputs[0], out.inputs["Surface"])
    return m


def _lacquer(name="Black lacquer desk top"):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; n, l = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (.002, .003, .006, 1); b.inputs["Metallic"].default_value = .0
    b.inputs["Specular IOR Level"].default_value = .35
    b.inputs["Roughness"].default_value = .2; b.inputs["Coat Weight"].default_value = .25
    b.inputs["Coat Roughness"].default_value = .08
    # very fine metallic flake so the top is not a flat mirror
    nz = n.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 900; nz.inputs["Detail"].default_value = 1
    r = n.new("ShaderNodeMapRange"); r.inputs["To Min"].default_value = .16; r.inputs["To Max"].default_value = .26
    l.new(nz.outputs["Fac"], r.inputs["Value"]); l.new(r.outputs["Result"], b.inputs["Roughness"])
    return m


# ------------------------------------------------------------------ geometry helpers
def _tag(o, name, m=None):
    o.name = name; o[TAG] = True
    if m is not None:
        o.data.materials.clear(); o.data.materials.append(m)
    return o


def _link(o):
    bpy.context.scene.collection.objects.link(o); return o


def empty(name, loc, rot=(0, 0, 0)):
    o = _link(bpy.data.objects.new(name, None)); o.location = loc; o.rotation_euler = rot; o[TAG] = True
    o.empty_display_size = .1
    return o


def cube(name, loc, dims, m, rot=(0, 0, 0), bev=.01, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0)); o = bpy.context.object
    o.dimensions = dims; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.location = loc; o.rotation_euler = rot
    if bev:
        md = o.modifiers.new("Bevel", "BEVEL"); md.width = bev; md.segments = 2; md.limit_method = "ANGLE"
    if parent: o.parent = parent
    return _tag(o, name, m)


def cyl(name, loc, r, depth, m, verts=32, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=(0, 0, 0)); o = bpy.context.object
    bpy.ops.object.shade_smooth(); o.location = loc; o.rotation_euler = rot
    if parent: o.parent = parent
    return _tag(o, name, m)


def sphere(name, loc, r, m, seg=16, scale=(1, 1, 1), parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=max(6, seg // 2), radius=r, location=(0, 0, 0))
    o = bpy.context.object; bpy.ops.object.shade_smooth(); o.location = loc; o.scale = scale
    if parent: o.parent = parent
    return _tag(o, name, m)


def quads(name, rects, m, depth=0.0, parent=None):
    """One flat mesh of rectangles (u0, v0, u1, v1) in a screen's local plane, facing -y, at y=-depth."""
    me = bpy.data.meshes.new(name); verts, faces = [], []
    for (u0, v0, u1, v1) in rects:
        if u1 - u0 <= 1e-5 or v1 - v0 <= 1e-5: continue
        k = len(verts)
        verts += [(u0, -depth, v0), (u1, -depth, v0), (u1, -depth, v1), (u0, -depth, v1)]
        faces.append((k, k + 1, k + 2, k + 3))
    me.from_pydata(verts, [], faces); me.update()
    o = _link(bpy.data.objects.new(name, me))
    if parent: o.parent = parent
    o.visible_shadow = False
    return _tag(o, name, m)


def polyline(name, pts, width, m, depth=0.0, parent=None):
    """A ribbon through (u, v) points, width in metres, facing -y."""
    me = bpy.data.meshes.new(name); verts, faces = [], []
    for i in range(len(pts) - 1):
        (u0, v0), (u1, v1) = pts[i], pts[i + 1]
        dx, dz = u1 - u0, v1 - v0; L = math.hypot(dx, dz) or 1e-6; nx, nz = -dz / L * width / 2, dx / L * width / 2
        k = len(verts)
        verts += [(u0 - nx, -depth, v0 - nz), (u1 - nx, -depth, v1 - nz), (u1 + nx, -depth, v1 + nz), (u0 + nx, -depth, v0 + nz)]
        faces.append((k, k + 1, k + 2, k + 3))
    me.from_pydata(verts, [], faces); me.update()
    o = _link(bpy.data.objects.new(name, me))
    if parent: o.parent = parent
    o.visible_shadow = False
    return _tag(o, name, m)


_FONTS = {}


def _font(kind):
    if kind in _FONTS: return _FONTS[kind]
    cands = {
        "sans": ("/usr/share/fonts/opentype/inter/Inter-Bold.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "C:/Windows/Fonts/arialbd.ttf"),
        "black": ("/usr/share/fonts/opentype/inter/Inter-Black.otf", "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
                  "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"),
        "mono": ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", "C:/Windows/Fonts/consolab.ttf"),
    }[kind]
    f = None
    for p in cands:
        if pathlib.Path(p).exists():
            f = bpy.data.fonts.load(p); break
    _FONTS[kind] = f
    return f


def text(name, body, loc, size, m, parent=None, align="LEFT", kind="sans", max_w=None, valign="CENTER"):
    """Flat text standing in a screen's local plane (facing -y). loc = (u, -depth, v)."""
    cu = bpy.data.curves.new(name, "FONT"); cu.body = body; cu.size = size; cu.align_x = align; cu.align_y = valign
    f = _font(kind)
    if f: cu.font = f
    o = _link(bpy.data.objects.new(name, cu)); o.location = loc; o.rotation_euler = (math.pi / 2, 0, 0)
    if parent: o.parent = parent
    o.visible_shadow = False
    _tag(o, name, m)
    if max_w:
        bpy.context.view_layer.update()
        if o.dimensions.x > max_w: o.scale = (max_w / o.dimensions.x,) * 3
    return o


def text_width(o):
    bpy.context.view_layer.update(); return o.dimensions.x


def fmt_gold(copper):
    copper = int(round(copper)); g, s = copper // 10000, (copper // 100) % 100
    return f"{g:,}g {s:02d}s" if g else f"{s}s {copper % 100}c"


# ------------------------------------------------------------------ the set: clean-up and palette
REMOVE = ("Subtle relief / wall contour", "Secondary candle", "Portrait side channel", "Portrait cyan practical",
          "Portrait brass cap", "Lower wall wing", "Wall wing brass strip", "Wall practical", "Exchange board")


def clean_up():
    gone = 0
    for o in list(bpy.data.objects):
        if o.name.startswith(REMOVE) or o.get("goldcandle_dressing"):
            bpy.data.objects.remove(o, do_unlink=True); gone += 1
    return gone


def palette():
    """Blue-black lacquer walls, graphite panels, brighter brass, a polished dark floor."""
    def recolor(name, rgb, rough=None, metal=None):
        m = bpy.data.materials.get(name)
        if not m or not m.use_nodes: return
        b = m.node_tree.nodes.get("Principled BSDF")
        if not b: return
        inp = b.inputs["Base Color"]
        if inp.is_linked:  # grix_materials put a texture in; multiply it towards the new tone
            src = inp.links[0].from_socket; nt = m.node_tree
            mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs[0].default_value = 1.0
            nt.links.new(src, mix.inputs[6]); mix.inputs[7].default_value = (*[c * 3.0 for c in rgb], 1); nt.links.new(mix.outputs[2], inp)
        else:
            inp.default_value = (*rgb, 1)
        if rough is not None and not b.inputs["Roughness"].is_linked: b.inputs["Roughness"].default_value = rough
        if metal is not None: b.inputs["Metallic"].default_value = metal
    recolor("Midnight navy", (.006, .012, .024))
    recolor("Embossed satin navy", (.008, .016, .03))
    recolor("Dark brushed panel", (.010, .016, .026))
    recolor("Studio acoustic panel", (.012, .020, .034))
    recolor("Panel shadow recess", (.002, .003, .006))
    recolor("Screen substrate", (.003, .006, .012))
    for n, s in (("Gold light strip", 3.2), ("Backlit cyan", 1.6)):
        m = bpy.data.materials.get(n)
        if m and m.use_nodes and m.node_tree.nodes.get("Principled BSDF"):
            b = m.node_tree.nodes["Principled BSDF"]; c = AMBER if n == "Gold light strip" else CYAN
            b.inputs["Emission Color"].default_value = (*c, 1); b.inputs["Emission Strength"].default_value = s
    floor = bpy.data.objects.get("Studio floor")
    if floor is not None:  # big painted flagstones, matte, like an Undermine street
        fm = PT.material("GC flagstone floor", "GC painted flagstones", .34, .88, 0, .35)
        floor.data.materials.clear(); floor.data.materials.append(fm)
    w = bpy.context.scene.world
    if w:
        w.use_nodes = True; bg = w.node_tree.nodes.get("Background")
        if bg: bg.inputs["Color"].default_value = (.006, .010, .018, 1); bg.inputs["Strength"].default_value = .5


# ------------------------------------------------------------------ monitors and their content
class Screen:
    """A monitor in the set: bezel, glowing panel and a content parent whose local plane is (u, v), facing -y."""

    def __init__(self, name, loc, w, h, rot_z=0.0, bezel=.035, frame=None, mats=None):
        self.w, self.h = w, h
        self.root = empty(name, loc, (0, 0, rot_z))
        W, H = w + 2 * bezel, h + 2 * bezel
        cube(name + " bezel", (0, .05, 0), (W, .09, H), mats["bezel"], bev=min(.025, bezel * .6), parent=self.root)
        r = max(.009, bezel * .28)  # chunky goblin bolts in the corners
        for su in (-1, 1):
            for sv in (-1, 1):
                sphere(name + " bolt", (su * (W / 2 - bezel / 2), -.004, sv * (H / 2 - bezel / 2)), r, mats["brass"], 10,
                       parent=self.root)
        if frame:  # thin brass edge around the bezel
            t = .012; W, H = w + 2 * bezel, h + 2 * bezel
            quads(name + " brass edge", [(-W / 2 - t, H / 2, W / 2 + t, H / 2 + t), (-W / 2 - t, -H / 2 - t, W / 2 + t, -H / 2),
                                         (-W / 2 - t, -H / 2, -W / 2, H / 2), (W / 2, -H / 2, W / 2 + t, H / 2)],
                  frame, depth=-.005, parent=self.root)
        quads(name + " panel", [(-w / 2, -h / 2, w / 2, h / 2)], _screen_glow(), depth=0.0, parent=self.root)
        self.d = .002  # content sits just in front of the panel

    def rects(self, name, rects, m, layer=1):
        return quads(name, rects, m, depth=self.d * layer, parent=self.root)

    def line(self, name, pts, width, m, layer=2):
        return polyline(name, pts, width, m, depth=self.d * layer, parent=self.root)

    def text(self, name, body, u, v, size, m, align="LEFT", kind="sans", max_w=None, layer=3):
        return text(name, body, (u, -self.d * layer, v), size, m, parent=self.root, align=align, kind=kind, max_w=max_w)


def header_bar(sc, label, right, mats, accent=AMBER):
    w, h = sc.w, sc.h; bh = h * .12
    sc.rects("Header bar", [(-w / 2, h / 2 - bh, w / 2, h / 2)], _emit("Header bar navy", (.02, .05, .11), 1.0))
    sc.rects("Header accent", [(-w / 2, h / 2 - bh - h * .008, w / 2, h / 2 - bh)], _emit("Accent", accent, 2.5), 2)
    sc.text("Header label", label, -w / 2 + w * .025, h / 2 - bh / 2, bh * .5, _emit("Amber text", AMBER, 3.0), kind="mono",
            max_w=w * .58)
    if right:
        sc.text("Header right", right, w / 2 - w * .025, h / 2 - bh / 2, bh * .42, _emit("Grey text", GREY, 2.2), align="RIGHT",
                kind="mono", max_w=w * .36)
    return h / 2 - bh - h * .008


def candles(sc, spark, box, mats):
    """Real hourly series as candlesticks: each candle opens at the previous point and closes at this one."""
    u0, v0, u1, v1 = box
    lo, hi = min(spark), max(spark); pad = (hi - lo) * .12 or max(1.0, abs(hi) * .02); lo -= pad; hi += pad
    def V(p): return v0 + (p - lo) / (hi - lo) * (v1 - v0)
    # grid: 4 horizontal lines, 6 vertical
    grid = [(u0, v0 + (v1 - v0) * k / 4 - .0012, u1, v0 + (v1 - v0) * k / 4 + .0012) for k in range(5)]
    grid += [(u0 + (u1 - u0) * k / 6 - .0012, v0, u0 + (u1 - u0) * k / 6 + .0012, v1) for k in range(7)]
    sc.rects("Chart grid", grid, _emit("Chart grid", (.08, .20, .40), .9), 1)
    n = len(spark) - 1; step = (u1 - u0) / max(n, 1); bw = step * .58
    ups, downs, flats = [], [], []
    for i in range(1, len(spark)):
        o, c = spark[i - 1], spark[i]; hi_, lo_ = max(o, c), min(o, c)
        uc = u0 + step * (i - .5)
        body = (uc - bw / 2, V(lo_), uc + bw / 2, max(V(hi_), V(lo_) + .006))
        wick = (uc - .0016, V(lo_) - .012, uc + .0016, V(hi_) + .012)
        (ups if c > o else downs if c < o else flats).extend([body, wick])
    sc.rects("Candles up", ups, _emit("Candle green", GREEN, 3.0), 2)
    sc.rects("Candles down", downs, _emit("Candle red", RED, 3.0), 2)
    sc.rects("Candles flat", flats, _emit("Candle flat", GREY, 1.8), 2)
    # a thin amber line through the closes (a "last price" trace), and a last-price marker on the right axis
    pts = [(u0 + step * (i - .5), V(spark[i])) for i in range(1, len(spark))]
    sc.line("Close trace", pts, .003, _emit("Trace amber", AMBER, 1.6), 3)
    lv = V(spark[-1])
    sc.rects("Last price line", [(u0, lv - .0011, u1, lv + .0011)], _emit("Last line", AMBER, 1.2), 2)
    return lo, hi


def chart_tile(sc, s, ep, mats, big=False):
    w, h = sc.w, sc.h
    # the French weekly (media/french.py) shows its own realm line and French axis words on the wall screens too
    fr = ep.get("lang") == "fr"
    house = ep.get("house_fr") if fr and ep.get("house_fr") else ep.get("house", "")
    top = header_bar(sc, str(s.get("label", "MARKET")), f"{house}  {ep.get('date', '')}", mats)
    tone = tone_rgb(s.get("tone"))
    tsize = h * (.085 if big else .095)
    sc.text("Item title", str(s.get("title", "")), -w / 2 + w * .03, top - tsize * 1.0, tsize, _emit("White text", WHITE, 2.4),
            max_w=w * .58)
    sc.text("Item metric", str(s.get("metric", "")), w / 2 - w * .03, top - tsize * 1.05, tsize * 1.25, _emit("Tone " + str(s.get("tone")), tone, 3.2),
            align="RIGHT", kind="black", max_w=w * .36)
    note = str(s.get("note", ""))
    if note:
        sc.text("Item note", note.upper(), -w / 2 + w * .03, top - tsize * 2.05, tsize * .42, _emit("Grey text", GREY, 2.2), kind="mono",
                max_w=w * .9)
    box = (-w / 2 + w * .04, -h / 2 + h * .09, w / 2 - w * .16, top - tsize * 2.6)
    spark = [float(x) for x in (s.get("spark") or [])]
    if len(spark) >= 3:
        lo, hi = candles(sc, spark, box, mats)
        g = _emit("Grey text", GREY, 2.2)
        for k, p in ((0, lo), (2, (lo + hi) / 2), (4, hi)):
            v = box[1] + (box[3] - box[1]) * k / 4
            sc.text("Axis label", fmt_gold(p), box[2] + w * .015, v, h * .032, g, kind="mono", max_w=w * .11)
        sc.text("Axis caption", "24 H  CHANDELLES D'UNE HEURE" if fr else "24H  1H CANDLES", box[0], -h / 2 + h * .045, h * .03, g, kind="mono")
    elif index_rows(s):
        lo, hi = index_line(sc, index_rows(s), box, tone)
        g = _emit("Grey text", GREY, 2.2)
        for k, p in ((0, lo), (2, (lo + hi) / 2), (4, hi)):
            v = box[1] + (box[3] - box[1]) * k / 4
            sc.text("Axis label", f"{p:.2f}", box[2] + w * .015, v, h * .032, g, kind="mono", max_w=w * .11)
        sc.text("Axis caption", "INDICE  PAR HEURE" if fr else "INDEX  HOURLY", box[0], -h / 2 + h * .045, h * .03, g, kind="mono")
    elif s.get("before") is not None and s.get("after") is not None:
        bars(sc, s, box, tone)
    else:
        sc.text("Big metric", str(s.get("metric", "")), 0, (box[1] + box[3]) / 2, h * .2, _emit("Tone " + str(s.get("tone")), tone, 3.2),
                align="CENTER", kind="black", max_w=w * .8)


def index_rows(s):
    """The index card's published hourly series ([[hour, value]], media/index_chart.attach: it starts on the card's BEFORE
    figure and ends on its NOW figure, or the scene has none), or None. The scene can carry it as a dict or, from an older
    plan, as its text."""
    c = s.get("index_chart")
    if isinstance(c, str):
        import ast
        try: c = ast.literal_eval(c)
        except Exception: return None
    rows = (c or {}).get("rows") if isinstance(c, dict) else None
    try: rows = [(float(r[0]), float(r[1])) for r in rows or [] if len(r) >= 2]
    except Exception: return None
    return rows if len(rows) >= 6 and rows[-1][0] > rows[0][0] else None


def index_line(sc, rows, box, tone, gap=3):
    """The index as a glowing line over the period with a faint dashed start level, broken where more than `gap` hours
    have no value (as index_chart.py draws it on the 2D card). Dec 23 polish: the raid and market index stories showed
    two flat bars, the BEFORE one a light slab that read as a blank panel behind the anchors."""
    u0, v0, u1, v1 = box
    vals = [v for _, v in rows]; lo, hi = min(vals), max(vals)
    pad = (hi - lo) * .15 or max(.05, abs(hi) * .01); lo -= pad; hi += pad
    h0, h1 = rows[0][0], rows[-1][0]
    def U(hr): return u0 + (hr - h0) / (h1 - h0) * (u1 - u0)
    def V(p): return v0 + (p - lo) / (hi - lo) * (v1 - v0)
    grid = [(u0, v0 + (v1 - v0) * k / 4 - .0012, u1, v0 + (v1 - v0) * k / 4 + .0012) for k in range(5)]
    grid += [(u0 + (u1 - u0) * k / 6 - .0012, v0, u0 + (u1 - u0) * k / 6 + .0012, v1) for k in range(7)]
    sc.rects("Chart grid", grid, _emit("Chart grid", (.08, .20, .40), .9), 1)
    sv = V(rows[0][1]); dash = (u1 - u0) / 40
    sc.rects("Start level", [(u0 + k * dash, sv - .0011, u0 + k * dash + dash * .55, sv + .0011) for k in range(40)],
             _emit("Grey text", GREY, 1.4), 2)
    seg = [rows[0]]
    for r in rows[1:]:
        if r[0] - seg[-1][0] > gap:
            if len(seg) > 1: sc.line("Index line", [(U(a), V(b)) for a, b in seg], .006, _emit("Index line " + str(tone), tone, 2.8), 3)
            seg = []
        seg.append(r)
    if len(seg) > 1: sc.line("Index line", [(U(a), V(b)) for a, b in seg], .006, _emit("Index line " + str(tone), tone, 2.8), 3)
    lv = V(rows[-1][1])
    sc.rects("Last dot", [(u1 - .007, lv - .007, u1 + .007, lv + .007)], _emit("Index line " + str(tone), tone, 2.8), 3)
    return lo, hi


def bars(sc, s, box, tone):
    u0, v0, u1, v1 = box; b, a = float(s["before"]), float(s["after"]); top = max(b, a) * 1.15 or 1.0
    bw = (u1 - u0) * .26
    for k, (val, lab, key, col) in enumerate(((b, s.get("before_label", ""), s.get("before_key", "BEFORE"), BAR_BEFORE),
                                              (a, s.get("after_label", ""), s.get("after_key", "NOW"), tone))):
        uc = u0 + (u1 - u0) * (.3 + .4 * k); vt = v0 + (v1 - v0) * val / top
        # Dec 23 polish: the BEFORE bar was a light grey slab that read as a blank white panel behind the anchors once the
        # emerald screen's glow boost landed (PR 383). It is now a dim slate bar with a lit top edge, the NOW bar a little
        # softer too, and studio_replica leaves bars out of its boost (BAR_GLOW).
        sc.rects("Bar", [(uc - bw / 2, v0, uc + bw / 2, vt)], _emit("Bar " + str(col), col, BAR_GLOW[k]), 2)
        sc.rects("Bar top", [(uc - bw / 2, vt - .004, uc + bw / 2, vt)], _emit("Bar top " + str(col), col, 2.4), 3)
        sc.text("Bar value", str(lab), uc, vt + (v1 - v0) * .07, (v1 - v0) * .085, _emit("White text", WHITE, 2.4), align="CENTER",
                kind="mono", max_w=bw * 1.6)
        sc.text("Bar key", str(key or ""), uc, v0 - (v1 - v0) * .07, (v1 - v0) * .06, _emit("Grey text", GREY, 2.2), align="CENTER",
                kind="mono", max_w=bw * 1.8)
    sc.rects("Baseline", [(u0, v0 - .0015, u1, v0 + .0015)], _emit("Chart grid", (.08, .20, .40), .9), 1)


def movers_tile(sc, ep, items, mats, title="MARKET WIRE"):
    w, h = sc.w, sc.h
    top = header_bar(sc, title, str(ep.get("type", "")), mats)
    rows = items[:8]; rh = (top - (-h / 2 + h * .04)) / max(len(rows), 1); size = min(rh * .42, h * .06)
    stripes = []
    for i, (txt, tone) in enumerate(rows):
        v = top - rh * (i + .5)
        if i % 2 == 0: stripes.append((-w / 2, v - rh / 2, w / 2, v + rh / 2))
        name, _, val = txt.rpartition(" ") if " " in txt else (txt, "", "")
        sc.text("Row name", name or txt, -w / 2 + w * .04, v, size, _emit("White text", WHITE, 2.4), kind="mono", max_w=w * .62)
        if val:
            sc.text("Row value", val, w / 2 - w * .04, v, size, _emit("Tone " + str(tone), tone_rgb(tone), 3.2), align="RIGHT",
                    kind="mono", max_w=w * .28)
    sc.rects("Row stripes", stripes, _emit("Row stripe", (.02, .045, .09), 1.0), 1)


def brand_tile(sc, ep, mats):
    w, h = sc.w, sc.h
    sc.rects("Brand wash", [(-w / 2, -h / 2, w / 2, h / 2)], _emit("Brand wash", (.03, .06, .13), 1.0), 1)
    gold = _emit("Brand gold", GOLD, 3.0)
    # the GoldCandle mark: a candle body, wick and flame
    cu, cv = -w * .30, 0
    sc.rects("Brand candle", [(cu - w * .035, cv - h * .22, cu + w * .035, cv + h * .12), (cu - w * .004, cv + h * .12, cu + w * .004, cv + h * .18)], gold, 2)
    sc.line("Brand flame", [(cu, cv + h * .19), (cu + w * .02, cv + h * .25), (cu, cv + h * .33), (cu - w * .02, cv + h * .25), (cu, cv + h * .19)],
            w * .012, _emit("Flame", (1.0, .55, .1), 4.0), 3)
    sc.text("Brand word", "GOLDCANDLE", -w * .2, h * .06, h * .15, _emit("White text", WHITE, 2.4), kind="black", max_w=w * .64)
    sc.text("Brand sub", "MARKET NEWS", -w * .2, -h * .12, h * .075, gold, kind="mono", max_w=w * .64)
    sc.text("Brand date", f"{ep.get('date', '')}  {ep.get('house', '')}", -w * .2, -h * .3, h * .055, _emit("Grey text", GREY, 2.2),
            kind="mono", max_w=w * .64)


def fill(sc, kind, ep, items, mats, scene_i=0, big=False):
    scenes = ep.get("scenes", [])
    if kind == "chart" and scenes:
        chart_tile(sc, scenes[scene_i % len(scenes)], ep, mats, big)
    elif kind == "movers":
        movers_tile(sc, ep, items, mats)
    else:
        brand_tile(sc, ep, mats)


# ------------------------------------------------------------------ tickers
def ticker(name, items, cx, z, y, width, height, mats, speed=.35, size=None, frames=None):
    """An LED band whose text scrolls left forever (keyframes + a cycles modifier), clipped to the band."""
    size = size or height * .52
    cube(name + " housing", (cx, y + .04, z), (width + .08, .08, height + .06), mats["bezel"], bev=.01)
    quads(name + " glass", [(cx - width / 2, z - height / 2, cx + width / 2, z + height / 2)],
          _emit("Ticker glass", (.018, .012, .006), 1.0), depth=-y)
    for zz in (z + height / 2 + .012, z - height / 2 - .012):
        cube(name + " brass rail", (cx, y - .005, zz), (width + .08, .02, .012), mats["brass"], bev=.003)
    rail = empty(name + " scroll", (0, y - .004, 0))
    clip = (cx, width / 2)
    x = 0.0; loop = None; k = 0
    dot = _emit("Ticker dot", AMBER, 2.0, clip)
    while True:
        for (txt, tone) in items:
            col = AMBER if tone in ("gold", None) else tone_rgb(tone)
            o = text(name + " item", txt, (cx - width / 2 + x, 0, z), size, _emit("Ticker " + str(tone), col, 3.4, clip),
                     parent=rail, kind="mono")
            o.location = (cx - width / 2 + x, 0, z)
            x += text_width(o) + size * 1.2
            d = quads(name + " sep", [(cx - width / 2 + x - size * .75, z - size * .12, cx - width / 2 + x - size * .51, z + size * .12)],
                      dot, parent=rail)
            x += size * .4
        k += 1
        if loop is None: loop = x
        if x > loop + width + 1.0 or k > 40: break
    fps = bpy.context.scene.render.fps or 30
    f1 = 1; f2 = 1 + max(2, round(loop / speed * fps))
    rail.location.x = 0; rail.keyframe_insert("location", index=0, frame=f1)
    rail.location.x = -loop; rail.keyframe_insert("location", index=0, frame=f2)
    act = rail.animation_data.action
    fcs = act.fcurves if hasattr(act, "fcurves") else [fc for lay in act.layers for st in lay.strips for cb in st.channelbags for fc in cb.fcurves]
    for fc in fcs:
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
        fc.modifiers.new("CYCLES")
    return rail


# ------------------------------------------------------------------ goblin tech
def cog(name, loc, r, teeth, m, rot=(math.pi / 2, 0, 0), thick=.06):
    hub = cyl(name, loc, r, thick, m, 48, rot)
    for k in range(teeth):
        a = 2 * math.pi * k / teeth
        t = cube(name + " tooth", (math.cos(a) * (r + r * .09), math.sin(a) * (r + r * .09), 0), (r * .22, r * .16, thick), m,
                 (0, 0, a), bev=.004, parent=hub)
    hole = _bsdf("Cog shadow", (.005, .007, .012), 0, .6)
    cyl(name + " hub", (0, 0, 0), r * .3, thick * 1.6, m, 32, parent=hub)
    for k in range(6):
        a = 2 * math.pi * k / 6
        cyl(name + " window", (math.cos(a) * r * .62, math.sin(a) * r * .62, 0), r * .16, thick * 1.05, hole, 24, parent=hub)
    return hub


def gauge(name, loc, r, mats, rot=(math.pi / 2, 0, 0)):
    g = cyl(name, loc, r, .035, mats["brass"], 40, rot)
    face = cyl(name + " face", (0, 0, .018), r * .86, .004, _emit("Gauge face", (1.0, .78, .45), 1.4), 40, parent=g)
    cube(name + " needle", (r * .25, 0, .024), (r * .6, r * .05, .003), _emit("Needle", (.6, .05, .02), 2.0), (0, 0, .5), bev=0, parent=g)
    return g


def pipe(name, p, q, r, m):
    p, q = Vector(p), Vector(q); v = q - p
    o = cyl(name, (p + q) / 2, r, v.length, m, 24)
    o.rotation_euler = v.to_track_quat("Z", "Y").to_euler()
    return o


def lamp(name, loc, mats, light=55.0, drop=.9):
    """Goblin industrial pendant: brass dome shade, amber bulb, chain."""
    x, y, z = loc
    cyl(name + " rod", (x, y, z + drop / 2 + .1), .008, drop, mats["brass"], 10)
    shade = sphere(name + " shade", (x, y, z + .06), .16, mats["brass"], 32, (1, 1, .55))
    sphere(name + " shade inner", (x, y, z + .055), .15, _emit("Lamp inner", (1.0, .55, .18), 2.0), 24, (1, 1, .5))
    sphere(name + " bulb", (x, y, z - .02), .055, _emit("Bulb amber", (1.0, .62, .22), 9.0), 20)
    cyl(name + " band", (x, y, z + .0), .162, .025, mats["iron"], 32)
    bpy.ops.object.light_add(type="SPOT", location=(x, y, z - .04)); o = bpy.context.object
    o.data.energy = light * 4; o.data.color = (1.0, .66, .32); o.data.spot_size = math.radians(95); o.data.spot_blend = .8
    o.data.shadow_soft_size = .06; _tag(o, name + " light")
    bpy.ops.object.light_add(type="POINT", location=(x, y, z - .03)); o2 = bpy.context.object
    o2.data.energy = light * .35; o2.data.color = (1.0, .6, .25); o2.data.shadow_soft_size = .05; _tag(o2, name + " glow")


def rivets(name, pts, r, m):
    for p in pts: sphere(name, p, r, m, 10)


# ------------------------------------------------------------------ the build
def video_wall(ep, items, mats):
    """LED wall behind the anchor. Centre: the lead chart (largest), framed by side tiles; outer tiles for the
    three-quarter camera. Seams are tight like a real LED wall; a riveted brass frame holds it."""
    scenes = ep.get("scenes", [])
    lead = next((i for i, s in enumerate(scenes) if s.get("spark")), 0)
    order = [i for i in range(len(scenes)) if i != lead] or [lead]
    zc = 2.42; W, H = 1.80, 1.0125; tw, th = .86, .47; gap = .085
    sc = Screen("Wall lead", (0, WALL_Y, zc), W, H, 0, .045, None, mats); fill(sc, "chart", ep, items, mats, lead, big=True)
    layout = [  # (x, z, kind, scene)
        (-(W / 2 + gap + tw / 2), zc + th / 2 + gap / 2, "chart", order[0]),
        (-(W / 2 + gap + tw / 2), zc - th / 2 - gap / 2, "movers", 0),
        ((W / 2 + gap + tw / 2), zc + th / 2 + gap / 2, "chart", order[1 % len(order)]),
        ((W / 2 + gap + tw / 2), zc - th / 2 - gap / 2, "brand", 0),
        (-(W / 2 + 2 * gap + 1.5 * tw), zc + th / 2 + gap / 2, "brand", 0),
        (-(W / 2 + 2 * gap + 1.5 * tw), zc - th / 2 - gap / 2, "chart", order[(1 if len(order) > 1 else 0)]),
        ((W / 2 + 2 * gap + 1.5 * tw), zc + th / 2 + gap / 2, "movers", 0),
        ((W / 2 + 2 * gap + 1.5 * tw), zc - th / 2 - gap / 2, "chart", lead),
    ]
    for i, (x, z, kind, si) in enumerate(layout):
        fill(Screen(f"Wall tile {i}", (x, WALL_Y, z), tw, th, 0, .035, None, mats), kind, ep, items, mats, si)
    # riveted brass frame around the whole wall
    X = W / 2 + 2 * gap + 2 * tw + .06; Z0, Z1 = zc - H / 2 - .07, zc + H / 2 + .07
    for (x0, z0, x1, z1) in ((-X - .05, Z1, X + .05, Z1 + .07), (-X - .05, Z0 - .07, X + .05, Z0), (-X - .07, Z0 - .07, -X, Z1 + .07),
                             (X, Z0 - .07, X + .07, Z1 + .07)):
        cube("Wall brass frame", ((x0 + x1) / 2, WALL_Y + .01, (z0 + z1) / 2), (x1 - x0, .06, z1 - z0), mats["brass"], bev=.008)
    pts = [(x, WALL_Y - .025, Z1 + .035) for x in [(-X + k * (2 * X) / 18) for k in range(19)]]
    pts += [(x, WALL_Y - .025, Z0 - .035) for x in [(-X + k * (2 * X) / 18) for k in range(19)]]
    rivets("Frame rivet", pts, .014, mats["brass"])
    return zc, H, X


def side_towers(ep, items, mats):
    """Portrait screens on the angled wings (seen by the three-quarter camera): watchlist and movers."""
    scenes = ep.get("scenes", [])
    for side in (-1, 1):
        x, y, z = side * 3.05, 2.05, 2.55
        rz = 0.0  # square to the cameras (Kevin: angled side monitors looked wrong)
        sc = Screen("Tower screen", (x, y, z), .78, 1.30, rz, .03, mats["brass"], mats)
        if side < 0: movers_tile(sc, ep, items, mats, "AH WATCHLIST")
        elif scenes: chart_tile(sc, next((s for s in scenes if s.get("spark")), scenes[0]), ep, mats)
        # iron-and-brass goblin stand, pipe up its spine, a cog on top
        root = sc.root
        cube("Tower iron spine", (0, .09, -.95), (.16, .1, .6), mats["iron"], bev=.01, parent=root)
        cube("Tower foot", (0, .05, -1.28), (.62, .38, .08), mats["iron"], bev=.015, parent=root)
        c = cog("Tower cog", (0, .07, .86), .17, 12, mats["brass"]); c.parent = root
        rivets("Tower rivet", [(sx * .43, -.03, sz * .69) for sx in (-1, 1) for sz in (-1, 1)], .016, mats["brass"])
        for o in [o for o in bpy.data.objects if o.name.startswith("Tower rivet") and o.parent is None]: o.parent = root


def goblin_tech(zc, H, X, mats):
    """Copper pipes along the top of the wall with gauges, cogs half behind the wall's corners."""
    ztop = zc + H / 2 + .22
    pipe("Copper pipe", (-X - .3, WALL_Y - .06, ztop), (X + .3, WALL_Y - .06, ztop), .035, mats["copper"])
    pipe("Copper pipe low", (-X - .3, WALL_Y - .02, ztop + .09), (X + .3, WALL_Y - .02, ztop + .09), .022, mats["copper"])
    for x in (-X - .15, X + .15):
        pipe("Copper riser", (x, WALL_Y - .06, .2), (x, WALL_Y - .06, ztop), .035, mats["copper"])
        sphere("Pipe elbow", (x, WALL_Y - .06, ztop), .05, mats["copper"], 16)
        for z in (.6, 1.3, 2.0, 2.7):
            cyl("Pipe clamp", (x, WALL_Y - .06, z), .05, .04, mats["brass"], 24)
    for x in (-1.25, -.42, .42, 1.25):
        cyl("Pipe clamp", (x, WALL_Y - .06, ztop), .05, .04, mats["brass"], 24, (0, math.pi / 2, 0))
    for x, r in ((-X - .15, .1), (X + .15, .1)):
        gauge("Pressure gauge", (x, WALL_Y - .12, 1.55), r, mats)
    for side in (-1, 1):
        cog("Wall cog", (side * (X + .25), WALL_Y + .05, zc + H / 2 + .05), .42, 16, mats["brass"])
        cog("Wall cog small", (side * (X + .05), WALL_Y + .02, zc - H / 2 - .02), .24, 11, mats["brass"])


def desk(ep, items, mats):
    """ChatGPT's counter keeps its footprint; it gets a black lacquer top, a gold edge, an amber light line
    and two small trading monitors outside the anchor's arms."""
    # The fascia inset was a glossy screen surface that mirrored the desk lettering as a grey double;
    # matte painted iron keeps the lettering clean.
    inset = bpy.data.objects.get("Desk fascia inset")
    if inset is not None and inset.type == "MESH":
        inset.data.materials.clear(); inset.data.materials.append(mats["plate"])
    top = bpy.data.objects.get("Desk counter")
    if top is not None and top.type == "MESH":
        top.data.materials.clear(); top.data.materials.append(PT.material("GC desk top wood", "GC painted wood", .8, .62, 0, .35, (.62, .50, .44)))
    trim = bpy.data.objects.get("Desk counter trim")
    if trim is not None and trim.type == "MESH":
        trim.data.materials.clear(); trim.data.materials.append(mats["brass"])
    # amber LED line under the gold edge and gold pinstripes on the facade
    cube("Desk amber line", (0, -1.775, 1.035), (4.0, .02, .018), _emit("Desk amber", AMBER, 4.0), bev=0)
    for x in (-1.2, -.4, .4, 1.2):
        cube("Desk pinstripe", (x, -1.615, .30), (.03, .03, .22), mats["brass"], bev=.006)
    rivets("Desk rivet", [(x, -1.61, .135) for x in [(-1.9 + k * .19) for k in range(21)]], .012, mats["brass"])
    # two desk monitors, facing the camera and turned a little inward
    scenes = ep.get("scenes", []); sparks = [s for s in scenes if s.get("spark")] or scenes
    for side in (-1, 1):
        x, y = side * .98, -.42; w, h = .44, .26
        z = COUNTER_TOP + .11 + h / 2
        sc = Screen("Desk monitor", (x, y, z), w, h, 0.0, .035, None, mats)  # square to the camera
        if sparks: chart_tile(sc, sparks[(0 if side < 0 else 1) % len(sparks)], ep, mats)
        cyl("Desk monitor neck", (0, .04, -h / 2 - .06), .012, .12, mats["iron"], 12, parent=sc.root)
        cyl("Desk monitor foot", (0, .02, -h / 2 - .115), .07, .012, mats["iron"], 24, parent=sc.root)


def lights(H, zc):
    hx, hy, hz = H
    for o in bpy.data.objects:
        if o.type != "LIGHT": continue
        if o.name == "Key": o.data.color = (1.0, .86, .70); o.data.energy *= 1.15
        elif o.name == "Fill": o.data.color = (.62, .78, 1.0); o.data.energy *= .55
        elif o.name == "Rim": o.data.color = (1.0, .70, .34); o.data.energy *= 1.35
        elif o.name in ("Wall wash left", "Wall wash right", "Low wall gradient", "Backdrop"):
            o.data.color = (.35, .55, 1.0); o.data.energy *= .45
        elif o.name.startswith("Lantern"):
            o.data.color = (1.0, .62, .28); o.data.energy *= .5
    # a cool blue kicker from the wall side (screen spill) and a warm top light on the desk
    for side in (-1, 1):
        bpy.ops.object.light_add(type="AREA", location=(side * 1.6, hy + 1.2, hz + .3)); o = bpy.context.object
        o.data.energy = 60; o.data.size = 1.2; o.data.color = (.35, .6, 1.0); _tag(o, "Screen spill")
        o.rotation_euler = (Vector((hx, hy, hz)) - o.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.light_add(type="AREA", location=(hx, hy - 1.0, hz + 1.9)); o = bpy.context.object
    o.data.energy = 45; o.data.size = 2.2; o.data.color = (1.0, .78, .5); _tag(o, "Desk top light")
    o.rotation_euler = (Vector((hx, hy - 1.0, COUNTER_TOP)) - o.location).to_track_quat("-Z", "Y").to_euler()


def paint_set(mats):
    """Swap ChatGPT's smooth set surfaces for the painted ones, per object, so no material Grix shares changes."""
    keep = ("Facts", "Header", "Network", "Desk logo", "Desk subtitle", "Studio floor", "Desk counter")
    done = 0
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.get("goldcandle_set_asset") or o.name.startswith(keep): continue
        names = {s.material.name.split(".")[0] for s in o.material_slots if s.material}
        new = None
        if names & {"Brushed brass", "Cog brass"}: new = mats["brass"]
        elif names & {"Midnight navy", "Dark brushed panel", "Studio acoustic panel", "Embossed satin navy",
                      "Panel shadow recess", "Screen substrate"}:
            new = mats["plate"] if o.name.startswith("Desk") else mats["wood"]
        if new is not None:
            o.data.materials.clear(); o.data.materials.append(new); done += 1
    return done


def apply(H, cams=None):
    H = Vector(H)
    ep, fixture = episode_data(); items = ticker_items(ep)
    removed = clean_up(); palette()
    # Hand-painted, mostly matte materials (WoW look): light lives in the texture, not in CG reflections.
    mats = dict(
        bezel=PT.material("GC monitor iron", "GC painted iron", 2.2, .62, .35, .3, (.55, .58, .66)),
        iron=PT.material("GC goblin iron", "GC painted iron", 1.4, .6, .4, .3),
        brass=PT.material("GC painted brass", "GC painted brass", 1.5, .42, .6, .15),
        gold=bpy.data.materials.get("Coin gold") or _bsdf("Trim gold", (.95, .62, .16), 1.0, .22),
        copper=PT.material("GC painted copper", "GC painted brass", 1.5, .45, .55, .15, (.78, .42, .30)),
        wood=PT.material("GC wall wood", "GC painted dark wood", .55, .78, 0, .3),
        plate=PT.material("GC desk iron", "GC painted iron", 1.1, .62, .3, .3, (1.0, 1.0, 1.08)),
    )
    paint_set(mats)
    zc, Hh, X = video_wall(ep, items, mats)
    side_towers(ep, items, mats)
    goblin_tech(zc, Hh, X, mats)
    # tickers: one under the GOLDCANDLE header, one low on the wall behind the desk (seen beside the anchor)
    ticker("Upper ticker", items, 0, 3.98, WALL_Y - .14, 7.0, .2, mats, speed=.32)
    ticker("Lower ticker", items, 0, 1.70, WALL_Y - .02, 2 * X, .16, mats, speed=.28)
    desk(ep, items, mats)
    hx, hy, hz = H
    # pendants hang above the wide shot's headline line, clear of the facts panel; the outer pair is for the 3/4 camera
    for (x, y, z) in ((-1.2, hy + 1.6, hz + 1.43), (1.2, hy + 1.6, hz + 1.43), (-2.5, hy + .6, hz + 1.45)):
        lamp("Pendant lamp", (x, y, z), mats, 40)
    lights(H, zc)
    bpy.context.scene["trading_floor_data"] = "fixture: real Dec 17 raid episode" if fixture else "episode"
    n = sum(1 for o in bpy.data.objects if o.get(TAG))
    print("TRADING FLOOR built:", n, "objects,", removed, "old pieces removed, data", "fixture" if fixture else "episode",
          ep.get("date"), ep.get("house"), flush=True)
    return n
