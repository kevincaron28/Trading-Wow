"""GoldCandle Live: set surfaces and close-up backgrounds (media/ROADMAP.md V7, Kevin Dec 22).

The Dec 22 stills showed the stone floor and the desk top as flat cartoon tiles next to the detailed goblins: the floor's
light was painted into its colour (painted_textures.flagstones, one image), the desk top was painted planks with hard
seams, and the floor was a bright khaki that the goblins' greens sat on. This pass, run once on the staged show
(show_stage.py, after wow_look.py and anchor_finish.py), rebuilds only those two surfaces as procedural shaders:

* floor ("Studio floor" and the stone disc of goblin_studio's inlay): irregular flagstones from a warped 2D Voronoi on the
  floor plane, a real grout groove and a bevelled, chipped stone edge (bump from the distance to the stone's edge, no
  displacement), dirt packed into the cracks, grime patches, roughness from 0.95 in the grout to worn, smoother patches
  on the stones, and a darker, nearly neutral stone so the goblins stand out;
* desk top ("Desk counter"): boards that follow the curved desk's arc (planks run along the arc, staggered end joints),
  wood grain and figure, a thin seam groove, varnish (a light coat layer with smudged roughness) and soft wear where the
  counter's rounded edge turns down (lighter, rougher, less varnish).

Every value is drawn from Blender's own noise nodes: original work, no image, no download, no game asset. No new light,
no displacement, no new geometry, so render time per frame stays about the same.

Close-up backgrounds: floor_hits() casts rays from a single's camera past the anchor's head and shoulders; where they land
on the floor (the floor showing above the desk behind the head), lower_until_wall() brings the camera down in 10 cm
steps, same aim and lens, until the rays land on the set behind instead (the screen wall). show_stage.py runs it on every
seated anchor's CLOSE, THREEQ and TIGHT camera before its own checks.

Switch: GOLDCANDLE_SET_SURFACES=off (or 0, classic) keeps today's painted floor, desk top and camera aims.
The pure-Python parts (switch, ray targets, the floor test) run without Blender for the unit tests.
"""
import math
import os

try:
    import bpy                              # Blender
except ImportError:                         # pragma: no cover - the unit tests
    bpy = None

TAG = "goldcandle_set_surfaces"
FLOOR_MAT = "GC set flagstones"
DESK_MAT = "GC set desk top"
OLD_FLOOR = ("GC flagstone floor",)            # newsroom_trading_floor.py's painted floor (goblin_studio's inlay stone too)
DESK_OBJECTS = ("Desk counter", "Desk counter curved")   # the top (show_stage bends a copy); goblin_decor beams keep theirs
STONE = (.040, .038, .035)                     # linear albedo: about half the painted floor's, nearly neutral
GROUT = (.012, .011, .010)
WOOD_DARK, WOOD_LIGHT, WOOD_WORN = (.050, .020, .009), (.150, .068, .030), (.215, .120, .060)
STONE_SCALE = 1.75                             # Voronoi cells per metre: stones about 0.57 m, like the painted ones
BOARD = .16                                    # desk boards (m across the arc)
BOARD_LEN = 1.8                                # board length along the arc before an end joint (m)
STEP, MAX_DROP, MIN_ABOVE_TOP = .10, .60, .20  # camera lowering: 10 cm steps, at most 60 cm, never closer than 20 cm to the counter top


def enabled(env=None):
    v = (env if env is not None else os.environ).get("GOLDCANDLE_SET_SURFACES", "on").strip().lower()
    return v not in ("off", "0", "classic", "no", "false")


# ------------------------------------------------------------------ close-up backgrounds (pure math)
def _sub(a, b): return tuple(x - y for x, y in zip(a, b))
def _add(a, b): return tuple(x + y for x, y in zip(a, b))
def _mul(a, k): return tuple(x * k for x in a)
def _dot(a, b): return sum(x * y for x, y in zip(a, b))
def _cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def _norm(a):
    n = math.sqrt(_dot(a, a)) or 1.0
    return _mul(a, 1 / n)


def targets(P, head):
    """Points around the anchor's head that the background shows through in a single: beside the head (left and right
    of it as the camera sees it) from just above the hair down to the shoulders. Rays from P through these points carry
    on into the set; what they land on is what sits behind the head."""
    f = _norm(_sub(head, P)); rt = _norm(_cross(f, (0.0, 0.0, 1.0)))
    out = []
    for dz in (.22, .05, -.15, -.32):
        for dx in (-.55, -.32, .32, .55):
            out.append(_add(_add(head, _mul(rt, dx)), (0.0, 0.0, dz)))
    return out


def is_floor(name, loc, normal):
    """A hit on the floor: the floor object (or the inlay in it), or any upward face at floor level."""
    nm = (name or "")
    if nm.startswith("Studio floor"): return True
    return loc is not None and normal is not None and loc[2] < .06 and normal[2] > .9


def floor_hits(P, head, cast):
    """How many rays past the head land on the floor. cast(origin, direction) -> (name, location, normal) of the first
    thing that is not an anchor (None, None, None for nothing)."""
    n = 0
    for Q in targets(P, head):
        name, loc, nrm = cast(P, _norm(_sub(Q, P)))
        if is_floor(name, loc, nrm): n += 1
    return n


def lower_until_wall(P, head, cast, top, step=STEP, max_drop=MAX_DROP, min_above=MIN_ABOVE_TOP):
    """The camera spot that keeps the floor out from behind the head: P itself when no ray lands on the floor, else P
    lowered in steps (same aim, so the framing stays) until none does, never closer than min_above to the counter top.
    Returns (spot, hits there, hits at P)."""
    h0 = floor_hits(P, head, cast)
    if not h0: return P, 0, 0
    best = (h0, P); k = 1
    while k * step <= max_drop + 1e-9:
        Pc = (P[0], P[1], P[2] - k * step)
        if Pc[2] < top + min_above: break
        h = floor_hits(Pc, head, cast)
        if h < best[0]: best = (h, Pc)
        if not h: break
        k += 1
    return best[1], best[0], h0


# ------------------------------------------------------------------ Blender: close-up backgrounds
def fix_close_ups(scene, aim, heads, seated, keeps, top, log=print, only=None, accept=None):
    """Lower any seated anchor's CLOSE/THREEQ/TIGHT camera whose background shows the floor behind the head. only: limit
    to these camera names; accept(cam, spot): False keeps the camera where it was (show_stage's own checks)."""
    from mathutils import Vector
    dg = bpy.context.evaluated_depsgraph_get(); bpy.context.view_layer.update()
    anchors = {o for ks in keeps.values() for o in ks}

    def cast(o, d):
        o = Vector(o); d = Vector(d)
        for _ in range(6):
            hit, loc, nrm, idx, ob, mx = scene.ray_cast(dg, o, d, distance=60.0)
            if not hit: return None, None, None
            ob = getattr(ob, "original", ob)
            if ob in anchors:
                o = loc + d * .01; continue
            return (ob.name if ob else ""), tuple(loc), tuple(nrm)
        return None, None, None

    moved = {}
    for gid in seated:
        if gid not in heads: continue
        h = tuple(heads[gid])
        for cam in (f"CLOSE_{gid}", f"THREEQ_{gid}", f"TIGHT_{gid}"):
            ob = bpy.data.objects.get(cam)
            if ob is None or ob.type != "CAMERA" or (only is not None and cam not in only): continue
            P0 = tuple(ob.location); fd = ob.data.dof.focus_distance or 3.0
            T = Vector(P0) + (ob.matrix_world.to_3x3() @ Vector((0, 0, -1))) * fd
            P, hits, h0 = lower_until_wall(P0, h, cast, top)
            if P != P0 and accept is not None and not accept(cam, Vector(P), T, ob.data.lens):
                log("SET SURFACES camera %s: floor behind the head on %d of 16 rays, lowering refused by the stage checks" % (cam, h0))
                continue
            if P != P0:
                aim(cam, Vector(P), T, ob.data.lens, ob.data.dof.aperture_fstop if ob.data.dof.use_dof else None)
                bpy.context.view_layer.update()
                moved[cam] = round(P0[2] - P[2], 2)
            log("SET SURFACES camera %s: floor behind the head on %d of 16 rays%s" % (
                cam, h0, ", lowered %.2f m, %d left" % (P0[2] - P[2], hits) if P != P0 else ""))
    return moved


# ------------------------------------------------------------------ Blender: node helpers
class _G:
    def __init__(self, m):
        self.nt = m.node_tree; self.n = self.nt.nodes; self.l = self.nt.links

    def node(self, kind, **inputs):
        nd = self.n.new(kind)
        for k, v in inputs.items(): self.put(nd.inputs[k], v)
        return nd

    def put(self, sock, v):
        if hasattr(v, "is_output"): self.l.new(v, sock)
        else: sock.default_value = v

    def math(self, op, a, b=0.0, clamp=False):
        q = self.node("ShaderNodeMath"); q.operation = op; q.use_clamp = clamp
        self.put(q.inputs[0], a); self.put(q.inputs[1], b)
        return q.outputs[0]

    def smooth(self, x, lo, hi, to_lo=0.0, to_hi=1.0):
        r = self.node("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"; r.clamp = True
        self.put(r.inputs["Value"], x); r.inputs["From Min"].default_value = lo; r.inputs["From Max"].default_value = hi
        r.inputs["To Min"].default_value = to_lo; r.inputs["To Max"].default_value = to_hi
        return r.outputs["Result"]

    def noise(self, vec, scale, detail=3.0, rough=.55, dims="3D"):
        nz = self.node("ShaderNodeTexNoise"); nz.noise_dimensions = dims
        self.put(nz.inputs["Vector"], vec); nz.inputs["Scale"].default_value = scale
        nz.inputs["Detail"].default_value = detail; nz.inputs["Roughness"].default_value = rough
        return nz

    def mix(self, fac, a, b):
        mx = self.node("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MIX"
        self.put(mx.inputs[0], fac); self.put(mx.inputs[6], (*a, 1) if isinstance(a, tuple) else a)
        self.put(mx.inputs[7], (*b, 1) if isinstance(b, tuple) else b)
        return mx.outputs[2]

    def scale_rgb(self, col, k):
        mx = self.node("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1.0
        self.put(mx.inputs[6], col); cv = self.node("ShaderNodeCombineXYZ")
        for i in range(3): self.put(cv.inputs[i], k)
        self.l.new(cv.outputs[0], mx.inputs[7])
        return mx.outputs[2]

    def vec(self, x, y, z=0.0):
        cv = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)): self.put(cv.inputs[i], v)
        return cv.outputs[0]


def _fresh(name):
    m = bpy.data.materials.get(name)
    if m is not None: return m, False
    m = bpy.data.materials.new(name); m.use_nodes = True; m[TAG] = True
    return m, True


# ------------------------------------------------------------------ Blender: the floor
def floor_material():
    m, new = _fresh(FLOOR_MAT)
    if not new: return m
    g = _G(m); b = g.n["Principled BSDF"]
    pos = g.node("ShaderNodeNewGeometry").outputs["Position"]
    sx = g.node("ShaderNodeSeparateXYZ"); g.put(sx.inputs[0], pos)
    # warped floor-plane coordinates: stones with uneven, not honeycomb, edges
    warp = g.noise(pos, .55, 2.0, .5)
    wx = g.math("ADD", g.math("MULTIPLY", sx.outputs[0], STONE_SCALE), g.math("MULTIPLY", g.math("SUBTRACT", warp.outputs["Fac"], .5), .35))
    wy = g.math("ADD", g.math("MULTIPLY", sx.outputs[1], STONE_SCALE),
                g.math("MULTIPLY", g.math("SUBTRACT", warp.outputs["Color"], .5), .35))
    uv = g.vec(wx, wy)
    ve = g.node("ShaderNodeTexVoronoi"); ve.voronoi_dimensions = "2D"; ve.feature = "DISTANCE_TO_EDGE"
    g.put(ve.inputs["Vector"], uv); ve.inputs["Scale"].default_value = 1.0; ve.inputs["Randomness"].default_value = .9
    vc = g.node("ShaderNodeTexVoronoi"); vc.voronoi_dimensions = "2D"; vc.feature = "F1"
    g.put(vc.inputs["Vector"], uv); vc.inputs["Scale"].default_value = 1.0; vc.inputs["Randomness"].default_value = .9
    # chipped edges: the edge distance broken by fine noise
    chip = g.noise(pos, 14.0, 3.0, .6)
    edge = g.math("ADD", ve.outputs["Distance"], g.math("MULTIPLY", g.math("SUBTRACT", chip.outputs["Fac"], .5), .03))
    bevel = g.smooth(edge, .022, .07)                      # 0 in the grout, up the bevel, 1 on the stone's face
    grout = g.smooth(edge, .026, .012)                     # 1 in the grout groove
    grime = g.noise(pos, .9, 4.0, .6)
    dirt = g.math("MULTIPLY", g.smooth(edge, .11, .02),    # packed into the cracks, patchy
                  g.smooth(grime.outputs["Fac"], .30, .70, .30, 1.0))
    # stone colour: one value per stone (Voronoi cell colour), mottled, darker in big grime patches
    cell = g.node("ShaderNodeSeparateColor"); g.put(cell.inputs[0], vc.outputs["Color"])
    per = g.math("ADD", .72, g.math("MULTIPLY", cell.outputs[0], .50))
    mott = g.math("ADD", .85, g.math("MULTIPLY", g.noise(pos, 6.0, 4.0, .6).outputs["Fac"], .25))
    patch = g.smooth(grime.outputs["Fac"], .25, .75, .78, 1.0)
    val = g.math("MULTIPLY", g.math("MULTIPLY", per, mott), patch)
    tint = g.mix(g.math("MULTIPLY", cell.outputs[1], .5), STONE, (STONE[0] * .96, STONE[1], STONE[2] * 1.05))  # a little hue per stone
    col = g.scale_rgb(tint, val)
    col = g.scale_rgb(col, g.math("SUBTRACT", 1.0, g.math("MULTIPLY", dirt, .55)))
    col = g.mix(grout, col, GROUT)
    g.l.new(col, b.inputs["Base Color"])
    # roughness: grout 0.95, stone 0.70 to 0.88, worn smoother patches where feet go (0.52)
    wear = g.smooth(g.noise(pos, .35, 2.0, .5).outputs["Fac"], .58, .72)
    r_st = g.math("ADD", .70, g.math("MULTIPLY", g.noise(pos, 3.0, 3.0, .6).outputs["Fac"], .18))
    r_st = g.math("ADD", g.math("MULTIPLY", r_st, g.math("SUBTRACT", 1.0, wear)), g.math("MULTIPLY", wear, .52))
    r = g.math("ADD", g.math("MULTIPLY", r_st, g.math("SUBTRACT", 1.0, grout)), g.math("MULTIPLY", grout, .95))
    g.l.new(g.math("ADD", r, g.math("MULTIPLY", dirt, .12), clamp=True), b.inputs["Roughness"])
    b.inputs["Metallic"].default_value = 0.0; b.inputs["Specular IOR Level"].default_value = .35
    # groove and bevel depth (about 1.2 cm) plus a fine stone surface, by bump only
    surf = g.noise(pos, 22.0, 3.0, .6)
    height = g.math("ADD", bevel, g.math("MULTIPLY", surf.outputs["Fac"], .10))
    bp = g.node("ShaderNodeBump"); bp.inputs["Strength"].default_value = .9; bp.inputs["Distance"].default_value = .012
    g.put(bp.inputs["Height"], height); g.l.new(bp.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*STONE, 1)
    return m


# ------------------------------------------------------------------ Blender: the desk top
def desk_material(arc=None):
    m, new = _fresh(DESK_MAT)
    if not new: return m
    g = _G(m); b = g.n["Principled BSDF"]
    geo = g.node("ShaderNodeNewGeometry"); pos = geo.outputs["Position"]
    sx = g.node("ShaderNodeSeparateXYZ"); g.put(sx.inputs[0], pos)
    if arc:   # along the curved desk (show_stage.py's arc): u along the arc, r across it
        dx = g.math("SUBTRACT", sx.outputs[0], float(arc["cx"])); dy = g.math("SUBTRACT", sx.outputs[1], float(arc["cy"]))
        u = g.math("MULTIPLY", g.math("ARCTAN2", dx, dy), float(arc["rb"]))
        r = g.math("SQRT", g.math("ADD", g.math("MULTIPLY", dx, dx), g.math("MULTIPLY", dy, dy)))
    else:     # the straight counter
        u, r = sx.outputs[0], sx.outputs[1]
    z = sx.outputs[2]
    # boards across r, staggered end joints along u, each piece its own tone and grain offset
    board = g.math("FLOOR", g.math("DIVIDE", r, BOARD))
    wb = g.node("ShaderNodeTexWhiteNoise"); wb.noise_dimensions = "1D"; g.put(wb.inputs["W"], board)
    seg = g.math("FLOOR", g.math("DIVIDE", g.math("ADD", u, g.math("MULTIPLY", wb.outputs["Value"], BOARD_LEN)), BOARD_LEN))
    wp = g.node("ShaderNodeTexWhiteNoise"); wp.noise_dimensions = "2D"; g.put(wp.inputs["Vector"], g.vec(board, seg))
    piece = wp.outputs["Value"]
    off = g.math("MULTIPLY", piece, 37.0)
    grain = g.noise(g.vec(g.math("ADD", g.math("MULTIPLY", u, 1.4), off), g.math("MULTIPLY", r, 60.0), g.math("MULTIPLY", z, 60.0)), 1.0, 3.0, .6)
    wave = g.node("ShaderNodeTexWave"); wave.wave_type = "BANDS"; wave.bands_direction = "Y"
    g.put(wave.inputs["Vector"], g.vec(g.math("ADD", g.math("MULTIPLY", u, .5), off), g.math("MULTIPLY", r, 7.0), z))
    wave.inputs["Scale"].default_value = 1.0; wave.inputs["Distortion"].default_value = 7.0; wave.inputs["Detail"].default_value = 3.0
    wave.inputs["Detail Scale"].default_value = 1.5
    fig = g.math("ADD", g.math("MULTIPLY", wave.outputs["Fac"], .55), g.math("MULTIPLY", grain.outputs["Fac"], .45))
    tone = g.mix(g.smooth(fig, .25, .85), WOOD_DARK, WOOD_LIGHT)
    tone = g.scale_rgb(tone, g.math("ADD", .84, g.math("MULTIPLY", piece, .28)))
    # thin seam between boards and at end joints: dark line, small groove
    fr = g.math("FRACT", g.math("DIVIDE", r, BOARD))
    e_r = g.math("MULTIPLY", g.math("MINIMUM", fr, g.math("SUBTRACT", 1.0, fr)), BOARD)
    fu = g.math("FRACT", g.math("DIVIDE", g.math("ADD", u, g.math("MULTIPLY", wb.outputs["Value"], BOARD_LEN)), BOARD_LEN))
    e_u = g.math("MULTIPLY", g.math("MINIMUM", fu, g.math("SUBTRACT", 1.0, fu)), BOARD_LEN)
    seam = g.smooth(g.math("MINIMUM", e_r, e_u), .0018, .0004)
    # soft wear where the rounded edge turns down (the counter's bevel), patchy
    nz = g.node("ShaderNodeSeparateXYZ"); g.put(nz.inputs[0], geo.outputs["Normal"])
    on_edge = g.math("MULTIPLY", g.smooth(nz.outputs[2], .985, .86), g.smooth(nz.outputs[2], .05, .30))
    worn = g.math("MULTIPLY", on_edge, g.smooth(g.noise(pos, 11.0, 3.0, .6).outputs["Fac"], .38, .62, .25, 1.0))
    col = g.mix(worn, tone, WOOD_WORN)
    col = g.scale_rgb(col, g.math("SUBTRACT", 1.0, g.math("MULTIPLY", seam, .65)))
    g.l.new(col, b.inputs["Base Color"])
    # varnish: smudged roughness, a light coat that wears off on the edge
    smudge = g.noise(pos, 2.6, 4.0, .6).outputs["Fac"]
    rough = g.math("ADD", g.math("ADD", .30, g.math("MULTIPLY", smudge, .20)), g.math("MULTIPLY", worn, .28))
    g.l.new(g.math("ADD", rough, g.math("MULTIPLY", seam, .3), clamp=True), b.inputs["Roughness"])
    b.inputs["Specular IOR Level"].default_value = .45; b.inputs["Metallic"].default_value = 0.0
    g.l.new(g.math("MULTIPLY", g.math("SUBTRACT", 1.0, worn), .25), b.inputs["Coat Weight"])
    g.l.new(g.math("ADD", .06, g.math("MULTIPLY", smudge, .16)), b.inputs["Coat Roughness"])
    height = g.math("ADD", g.math("MULTIPLY", g.math("SUBTRACT", 1.0, seam), 1.0), g.math("MULTIPLY", grain.outputs["Fac"], .15))
    bp = g.node("ShaderNodeBump"); bp.inputs["Strength"].default_value = .5; bp.inputs["Distance"].default_value = .0015
    g.put(bp.inputs["Height"], height); g.l.new(bp.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*WOOD_LIGHT, 1)
    return m


def apply(scene=None, log=print):
    """Swap the floor and desk-top materials in the staged scene. Returns what changed; never raises past the caller's
    try (show_stage.py)."""
    if not enabled():
        log("SET SURFACES off (GOLDCANDLE_SET_SURFACES): painted floor and desk top kept"); return {}
    scene = scene or bpy.context.scene
    arc = scene.get("gc_desk_arc")
    arc = {k: float(arc[k]) for k in ("cx", "cy", "rb")} if arc is not None else None
    fm, dm = floor_material(), desk_material(arc)
    done = {"floor": [], "desk": []}
    for o in bpy.data.objects:
        if o.type != "MESH": continue
        slots = o.material_slots
        for s in slots:
            if s.material is None: continue
            if s.material.name.split(".")[0] in OLD_FLOOR or (o.name.startswith("Studio floor") and not o.name.startswith("Studio floor inlay")):
                if s.link == "OBJECT": s.material = fm
                else: o.data.materials[s.slot_index] = fm
                done["floor"].append(o.name)
            elif o.name.split(".")[0] in DESK_OBJECTS:
                if s.link == "OBJECT": s.material = dm
                else: o.data.materials[s.slot_index] = dm
                done["desk"].append(o.name)
    log("SET SURFACES floor on %s, desk top on %s (desk grain %s)" % (
        sorted(set(done["floor"])), sorted(set(done["desk"])), "along the arc" if arc else "straight"))
    return done
