"""GoldCandle Live: the newsroom as a goblin broadcast studio (Kevin, Dec 22).

Kevin asked for an actual goblin broadcasting studio in the game world, props placed properly, professionally made.
The Dec 21 pass (goblin_decor.py) hung goblin harbour pieces on the old room; this pass builds the studio itself and
places every piece by the camera that sees it:

* a closed room. The establishing and wide shots used to look past the walls and over them into black: the angled side
  walls now reach the ceiling, side walls run forward to the cameras, and a timber ceiling with iron beams closes the top.
  A broadcast lighting rig hangs from it: two riveted girders with brass studio lamps aimed at the desk (lenses glow;
  the real light still comes from the set's key, fill and rim);
* a proscenium. Two riveted iron columns and a bolted iron arch frame the screen wall, a big brass gear as the
  keystone with the GoldCandle candle in it. In the room shots it gives the eye one frame instead of loose pieces;
* a designed background behind each seat. Behind Fenwick (screen left) a round goblin vault door; behind Mags (screen
  right) a big harbour window on a warm sunset sea; Grix keeps the lead chart; Zip keeps the screen wall;
* an ON AIR box over the arch, lit red, the way every studio marks a live set;
* a brass compass-and-coin inlay in the floor in front of the desk, where the wide shots used to show loose sacks;
* cargo (crates, barrels, an open coin chest) only in the back corners, beside the desk's wings, below the counter top;
  desk_life's coin press works beside the crates and its balance weighs coins by the open chest;
* tidy: nothing hangs or stands between a camera and a face. The Dec 21 floor sacks, crates and rope in front of the desk
  go; the portholes and ship's wheel on the upper back wall go (the arch replaces them); the valves move off the middle
  of the pipe (they sat right above Grix's head in his close-up); palm fronds hang in from the ceiling corners.

* light like a studio: warm spots from the rig graze the arch columns, and the harbour window lights the right-hand seat's
  edge (GOLDCANDLE_STUDIO_LIGHTS=0 leaves them out).
Every piece is original procedural geometry and shading in a chunky hand-painted goblin style: riveted iron, brass,
painted timber. No game assets, logos, insignia or names; the only words on the set are ON AIR and the Dec 21 notices.
Built with bmesh (one object per piece, not one per bolt), so it adds seconds, not minutes, to a show build.
Runs from wow_look.apply() after desk_life.py and goblin_decor.py. GOLDCANDLE_GOBLIN_STUDIO=0 turns it off (the
Dec 21 dressing then stays as it was).
"""
import math, os, random
import bpy, bmesh
from mathutils import Matrix, Vector

TAG = "goldcandle_goblin_studio"
WALL_Y = 2.60                 # newsroom_trading_floor.WALL_Y: front of the LED wall
CEIL_Z = 7.90                 # top of build_studio.py's Central wall
# proscenium columns on the angled side walls' inner ends (x +-2.71, y 1.31), where the seam between side wall and screen
# wall showed in every three-quarter shot; anything further out stands behind the angled walls and is never seen
COL_X, COL_Y = 2.88, 1.20
SPRING_Z, RISE = 5.30, 0.95   # where the arch leaves the columns, and how much higher its crown is
# build_studio.py's angled side walls: centre (+-4.55, 1.94), 3.9 m long, turned +-0.33 rad, 5.4 m high
SIDE_C, SIDE_ANG, SIDE_LEN, SIDE_TOP = Vector((4.55, 1.94)), 0.33, 3.9, 5.37
# the side seats' close-ups look past the head at the angled walls about 0.4 m from their inner ends (ray casts, Dec 22
# set lab): the vault door and the harbour window are centred 1.0 m in, so the head sits against their inner half
BACKDROP_AT = 1.0
_made = []


def backdrop_at():
    """Where the vault door and the harbour window sit along the angled walls: 1.0 m from the screen wall in the arch set,
    2.45 m in the clear set (the tall side screens take the first metre)."""
    return BACKDROP_AT if set_style() == "arch" else (2.2 if set_style() == "floor" else 2.45)


def set_style():
    """GOLDCANDLE_STUDIO_SET: "clear" (default since Dec 23) or "arch" (the Dec 22 proscenium). Kevin, Dec 23: "I dont
    understand the arch and background ... that hides the screens": the iron columns stood right in front of the two
    tower screens, the arch across the header, and lanterns, steam and notices hung over the screen wall."""
    # "floor" (default since Dec 23, late): the clear set built toward Kevin's inspiration picture, "GoldCandle News, the
    # Goblin Trading Floor": a heavy brass frame and an emerald crystal on the screen wall, display cases of auction goods,
    # arched harbour windows on both sides with green banners, pipes and gauges overhead, a desk emblem, a round platform
    # "replica" (default since Dec 23, morning): Kevin didn't like "floor" ("looks AI made ... shapes that don't really
    # represent anything"); studio_replica.py builds a clean, close copy of his reference picture instead
    return os.environ.get("GOLDCANDLE_STUDIO_SET", "replica").strip().lower()


# ------------------------------------------------------------------ materials
def _mat(name, base, metal=0.0, rough=.6, emit=None, strength=0.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1); b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough; m.diffuse_color = (*base, 1)
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    return m


def _painted(name, a, b_, scale, rough=.62, metal=0.0, bump=.25, stretch=(1, 1, 1)):
    """Hand-painted look: two tones broken by world-space noise, a soft bump. Works without UVs."""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes.new, nt.links.new
    b = nt.nodes["Principled BSDF"]; geo = N("ShaderNodeNewGeometry"); mp = N("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = tuple(scale * s for s in stretch)
    nz = N("ShaderNodeTexNoise"); nz.inputs["Detail"].default_value = 5; nz.inputs["Roughness"].default_value = .55
    ramp = N("ShaderNodeValToRGB"); e0, e1 = ramp.color_ramp.elements
    e0.color, e1.color, e0.position, e1.position = (*a, 1), (*b_, 1), .32, .70
    L(geo.outputs["Position"], mp.inputs["Vector"]); L(mp.outputs["Vector"], nz.inputs["Vector"])
    L(nz.outputs["Fac"], ramp.inputs["Fac"]); L(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if bump:
        bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = .01
        L(nz.outputs["Fac"], bp.inputs["Height"]); L(bp.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*a, 1)
    return m


def materials():
    get = bpy.data.materials.get
    return dict(
        brass=get("GC painted brass") or _mat("Studio brass", (.55, .33, .10), 1, .40),
        iron=_painted("Studio riveted iron", (.055, .050, .048), (.13, .10, .085), 3, rough=.55, metal=.75, bump=.3),
        rust=_painted("Studio iron edge", (.16, .07, .03), (.30, .15, .06), 6, rough=.7, metal=.4, bump=.2),
        copper=get("GC painted copper") or _mat("Studio copper", (.55, .25, .12), 1, .40),
        timber=_painted("Studio painted timber", (.14, .065, .03), (.24, .12, .055), 2.5, rough=.75, stretch=(5, 1, 1)),
        plank=_painted("Studio ceiling plank", (.06, .032, .018), (.12, .065, .035), 2.0, rough=.85, stretch=(1, 7, 1)),
        wall=get("GC wall wood") or _painted("Studio wall wood", (.10, .05, .025), (.18, .09, .045), 2, rough=.8),
        stave=_painted("Studio barrel wood", (.12, .06, .028), (.20, .10, .045), 4, rough=.8, stretch=(1, 1, 9)),
        crate=_painted("Studio crate wood", (.17, .10, .05), (.27, .16, .075), 4, rough=.85, stretch=(1, 1, 7)),
        gold=get("Coin gold") or _mat("Studio coin gold", (.95, .62, .16), 1, .28),
        lens=_mat("Studio lamp lens", (1.0, .85, .6), 0, .2, (1.0, .78, .45), 6.0),
        lamp=_mat("Studio wall lamp glass", (1.0, .6, .25), 0, .3, (1.0, .52, .18), 7.0),
        onair=_mat("Studio on air red", (.9, .05, .03), 0, .4, (1.0, .06, .03), 9.0),
        onair_off=_mat("Studio on air box", (.05, .02, .02), .2, .5),
        glass=_mat("Studio dark glass", (.02, .03, .03), 0, .08),
        vault=_painted("Studio vault steel", (.16, .15, .14), (.30, .27, .24), 4, rough=.42, metal=.9, bump=.15),
        candle=get("Candle gold wax") or _mat("Studio candle wax", (.85, .55, .12), .2, .3),
        flame=_mat("Studio candle flame", (1.0, .6, .15), 0, .5, (1.0, .58, .16), 16.0),
        inlay=_mat("Studio floor brass", (.62, .40, .12), 1, .32),
        stone=get("GC flagstone floor") or _mat("Studio floor stone", (.2, .18, .15), 0, .8),
        rope=_painted("Studio rope", (.20, .14, .07), (.32, .23, .12), 30, rough=.9, bump=.5),
    )


# ------------------------------------------------------------------ mesh building (bmesh, one object per piece)
class Piece:
    """Collects geometry for one object; each add_* takes a world-space matrix. Material slots by name."""

    def __init__(self, name, mats):
        self.name, self.bm, self.slots = name, bmesh.new(), []
        self.mats = mats

    def _slot(self, key):
        if key not in self.slots: self.slots.append(key)
        return self.slots.index(key)

    def _tag(self, geom, key):
        i = self._slot(key)
        for f in {f for v in geom for f in v.link_faces}: f.material_index = i

    def box(self, key, M, dims):
        v = bmesh.ops.create_cube(self.bm, size=1, matrix=M @ Matrix.Diagonal((*dims, 1)))["verts"]
        self._tag(v, key); return v

    def cyl(self, key, M, r, h, seg=24, r2=None, smooth=True):
        v = bmesh.ops.create_cone(self.bm, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h, cap_ends=True,
                                  matrix=M)["verts"]
        self._tag(v, key)
        if smooth:
            for f in {f for x in v for f in x.link_faces}: f.smooth = len(f.verts) == 4
        return v

    def ball(self, key, M, r, seg=8):
        v = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=max(4, seg // 2), radius=r, matrix=M)["verts"]
        self._tag(v, key)
        for f in {f for x in v for f in x.link_faces}: f.smooth = True
        return v

    def torus(self, key, M, R, r, seg=40, rseg=8):
        bm = self.bm; rings = []
        for i in range(seg):
            a = 2 * math.pi * i / seg; c = Vector((R * math.cos(a), R * math.sin(a), 0)); d = Vector((math.cos(a), math.sin(a), 0))
            rings.append([bm.verts.new(M @ (c + d * r * math.cos(2 * math.pi * j / rseg) + Vector((0, 0, r * math.sin(2 * math.pi * j / rseg)))))
                          for j in range(rseg)])
        fs = []
        for i in range(seg):
            a, b = rings[i], rings[(i + 1) % seg]
            for j in range(rseg):
                f = bm.faces.new((a[j], b[j], b[(j + 1) % rseg], a[(j + 1) % rseg])); f.smooth = True; fs.append(f)
        idx = self._slot(key)
        for f in fs: f.material_index = idx

    def rod(self, key, p, q, r, seg=10):
        p, q = Vector(p), Vector(q); d = q - p
        M = Matrix.Translation((p + q) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        return self.cyl(key, M, r, d.length, seg)

    def rivets(self, key, p, q, n, r=.022, normal=(0, -1, 0)):
        p, q = Vector(p), Vector(q); nn = Vector(normal) * r * .3
        for i in range(n):
            self.ball(key, Matrix.Translation(p.lerp(q, (i + .5) / n) + nn), r, 6)

    def lathe(self, key, M, profile, seg=24):
        bm = self.bm; rings = []
        for (r, z) in profile:
            rings.append([bm.verts.new(M @ Vector((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z))) for k in range(seg)])
        fs = []
        for a, b in zip(rings, rings[1:]):
            for k in range(seg):
                f = bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k])); f.smooth = True; fs.append(f)
        if profile[-1][0] > 1e-4: fs.append(bm.faces.new(rings[-1]))
        if profile[0][0] > 1e-4: fs.append(bm.faces.new(rings[0][::-1]))
        idx = self._slot(key)
        for f in fs: f.material_index = idx

    def done(self, parent=None, shadows=True):
        me = bpy.data.meshes.new(self.name); self.bm.normal_update(); self.bm.to_mesh(me); self.bm.free()
        for k in self.slots: me.materials.append(self.mats[k])
        o = bpy.data.objects.new(self.name, me); bpy.context.scene.collection.objects.link(o); o[TAG] = True
        if parent is not None: o.parent = parent
        if not shadows: o.visible_shadow = False
        _made.append(o)
        return o


def T(x, y, z, rz=0.0, rx=0.0):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(rx, 4, "X")


FACE = math.pi / 2           # rx that stands a z-axis disc up to face -y (toward the cameras)


def side_wall_frame(s, from_inner=None):
    """An angled side wall (s = +1 screen right, -1 left): a point on its room-side face (its middle, or from_inner metres
    from the end next to the screen wall), its turn about z (local x along the wall, local -y into the room), inward."""
    th = s * SIDE_ANG; c = Vector((s * SIDE_C.x, SIDE_C.y))
    along = Vector((math.cos(th), math.sin(th))); inward = Vector((math.sin(th), -math.cos(th)))
    if from_inner is not None: c = c - s * along * (SIDE_LEN / 2 - from_inner)
    return c + inward * .125, th, inward


# ------------------------------------------------------------------ the room shell
def shell(m):
    """Walls to the ceiling, side walls toward the cameras, the ceiling with its beams and the lighting girders."""
    p = Piece("Studio shell", m)
    # angled side walls up to the ceiling (same plane, same wood), with an iron cap rail where old meets new
    for s in (-1, 1):
        c = Vector((s * SIDE_C.x, SIDE_C.y)); h = CEIL_Z - SIDE_TOP + .05
        p.box("wall", T(c.x, c.y, SIDE_TOP + h / 2 - .02, s * SIDE_ANG), (SIDE_LEN, .25, h))
        o, th, inw = side_wall_frame(s)
        p.box("iron", T(o.x + inw.x * .04, o.y + inw.y * .04, SIDE_TOP, th), (SIDE_LEN, .10, .14))
        # the side wall runs from the angled wall's outer end forward, past the front cameras
        ox = s * (SIDE_C.x + SIDE_LEN / 2 * math.cos(SIDE_ANG)); oy = SIDE_C.y + SIDE_LEN / 2 * math.sin(SIDE_ANG)
        p.box("wall", T(ox + s * .12, (oy - 11.5) / 2, CEIL_Z / 2), (.25, oy + 11.5, CEIL_Z + .1))
        for y in (-1.5, -5.0, -8.5):      # timber posts on the side walls, so they read as goblin timber framing
            p.box("timber", T(ox - s * .02, y, CEIL_Z / 2), (.30, .34, CEIL_Z))
    # the ceiling: dark planks, painted timber beams front to back, an iron plate at each crossing
    p.box("plank", T(0, -4.2, CEIL_Z + .08), (14.0, 15.0, .16))
    for x in (-5.4, -3.6, -1.8, 0, 1.8, 3.6, 5.4):
        p.box("timber", T(x, -4.2, CEIL_Z - .16), (.30, 15.0, .34))
    for y in (2.4, -1.2, -4.6, -8.0):
        p.box("timber", T(0, y, CEIL_Z - .38), (13.8, .34, .30))
        for x in (-5.4, -3.6, -1.8, 0, 1.8, 3.6, 5.4):
            p.box("iron", T(x, y, CEIL_Z - .38), (.38, .40, .34))
    p.done()
    # broadcast lighting: two riveted girders on iron hangers, brass studio lamps aimed at the desk
    g = Piece("Studio lighting rig", m); target = Vector((0, -.2, 2.2))
    for y, z, xs in ((-1.9, 6.55, (-3.0, -1.5, 1.5, 3.0)), (-5.2, 6.75, (-3.6, -1.8, 0.0, 1.8, 3.6))):
        g.box("iron", T(0, y, z), (9.0, .16, .26)); g.box("iron", T(0, y, z - .34), (9.0, .12, .08))
        for x in (-4.0, -2.0, 0, 2.0, 4.0):
            g.rod("iron", (x - .16, y, z - .30), (x + .16, y, z - .02), .018)
            g.rod("iron", (x + .16, y, z - .30), (x - .16, y, z - .02), .018)
        for x in (-3.8, 3.8):
            g.rod("iron", (x, y, z + .12), (x, y, CEIL_Z - .55), .03)
        g.rivets("brass", (-4.4, y - .09, z + .08), (4.4, y - .09, z + .08), 22, .018)
        for x in xs:
            lamp = Vector((x, y, z - .62)); aim = (target - lamp).normalized()
            q = aim.to_track_quat("Z", "Y"); M = Matrix.Translation(lamp) @ q.to_matrix().to_4x4()
            g.rod("iron", (x, y, z - .38), lamp + Vector((0, 0, .18)), .02)
            g.cyl("iron", M @ Matrix.Translation((0, 0, -.12)), .17, .34, 20, .15)        # can
            g.torus("brass", M @ Matrix.Translation((0, 0, .06)), .17, .022, 24, 6)         # front ring
            g.cyl("lens", M @ Matrix.Translation((0, 0, .055)), .15, .012, 20)               # glowing lens
            g.box("iron", M @ Matrix.Translation((0, .19, 0)), (.03, .06, .22))             # yoke
            for k in range(4):                                                               # barn doors
                a = k * math.pi / 2
                g.box("iron", M @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0, .19, .14)) @ Matrix.Rotation(-.5, 4, "X"),
                      (.26, .01, .14))
    g.done(shadows=False)


# ------------------------------------------------------------------ the proscenium
def proscenium(m):
    """Two riveted iron columns, a bolted iron arch across the top and a brass gear keystone with the GoldCandle candle."""
    p = Piece("Studio proscenium", m)
    for s in (-1, 1):
        x = s * COL_X
        p.box("iron", T(x, COL_Y, .22), (.78, .62, .44))                          # plinth
        p.box("brass", T(x, COL_Y, .47), (.70, .56, .06))
        p.box("iron", T(x, COL_Y, (0.5 + SPRING_Z) / 2), (.52, .42, SPRING_Z - .5))  # shaft
        for z in (1.25, 2.55, 3.85):                                               # brass bands
            p.box("brass", T(x, COL_Y, z), (.58, .48, .10))
        for z0, z1 in ((.62, 1.18), (1.32, 2.48), (2.62, 3.78), (3.92, 5.05)):     # rivet rows on the face
            for dx in (-.19, .19):
                p.rivets("brass", (x + dx, COL_Y - .215, z0), (x + dx, COL_Y - .215, z1), max(3, int((z1 - z0) / .16)), .02)
        p.box("rust", T(x, COL_Y - .215, 2.0), (.10, .015, 2.6))                  # a streak of old paint
        p.box("iron", T(x, COL_Y, SPRING_Z + .06), (.70, .56, .14))                # capital
        p.box("brass", T(x, COL_Y, SPRING_Z - .03), (.62, .50, .05))
    # the arch: a flattened half-ellipse of iron segments with brass edging and rivets
    n = 18; a_x = COL_X; prev = None
    for i in range(n + 1):
        t = math.pi * i / n; x = -a_x * math.cos(t); z = SPRING_Z + .1 + RISE * math.sin(t)
        if prev is not None:
            p0, p1 = prev, Vector((x, COL_Y, z)); mid = (p0 + p1) / 2; d = p1 - p0
            ang = math.atan2(d.z, d.x)
            M = Matrix.Translation(mid) @ Matrix.Rotation(-ang, 4, "Y")
            p.box("iron", M, (d.length + .03, .40, .42))
            p.box("brass", M @ Matrix.Translation((0, -.205, -.19)), (d.length + .03, .02, .04))
            p.box("brass", M @ Matrix.Translation((0, -.205, .19)), (d.length + .03, .02, .04))
            p.ball("brass", M @ Matrix.Translation((0, -.215, 0)), .03, 6)
        prev = Vector((x, COL_Y, z))
    p.done()
    # keystone: a brass gear with the GoldCandle candle standing in its middle
    k = Piece("Studio keystone gear", m); cz = SPRING_Z + .1 + RISE + .05; G = T(0, COL_Y - .26, cz, 0, FACE)
    k.cyl("brass", G, .52, .10, 40); k.cyl("iron", G @ Matrix.Translation((0, 0, -.06)), .40, .06, 36)
    for j in range(16):
        a = 2 * math.pi * j / 16
        k.box("brass", G @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((.57, 0, 0)), (.13, .11, .10))
    for j in range(6):
        a = 2 * math.pi * j / 6 + .26
        k.box("brass", G @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((.27, 0, .05)), (.24, .05, .04))
    k.cyl("candle", T(0, COL_Y - .36, cz - .06), .055, .30, 16)
    k.ball("flame", T(0, COL_Y - .36, cz + .16) @ Matrix.Diagonal((1, 1, 1.9, 1)), .035, 10)
    k.done()


# ------------------------------------------------------------------ backgrounds behind the side seats
def vault_door(m, s=-1):
    """A round goblin vault door set into the angled wall behind Fenwick's seat: steel, a spoked wheel, locking bolts,
    big hinges. Placed where his close-up and three-quarter shots look past his head (measured, Dec 22)."""
    c, rz, inw = side_wall_frame(s, backdrop_at())
    p = Piece("Studio vault door", m); R = .98; zc = 2.55
    W = Matrix.Translation((c.x, c.y, zc)) @ Matrix.Rotation(rz, 4, "Z")           # local x along the wall, -y into the room
    D = W @ Matrix.Rotation(FACE, 4, "X")
    p.cyl("iron", D @ Matrix.Translation((0, 0, .03)), R + .22, .06, 48)              # frame ring in the wall
    p.torus("brass", D @ Matrix.Translation((0, 0, .08)), R + .16, .045, 48, 8)
    for j in range(16):
        a = 2 * math.pi * j / 16
        p.ball("brass", D @ Matrix.Translation(((R + .16) * math.cos(a), (R + .16) * math.sin(a), .12)), .035, 6)
    p.cyl("vault", D @ Matrix.Translation((0, 0, .16)), R, .16, 48)                  # the door
    p.cyl("vault", D @ Matrix.Translation((0, 0, .27)), R * .78, .06, 48)
    p.torus("iron", D @ Matrix.Translation((0, 0, .30)), R * .78, .025, 48, 6)
    for j in range(8):                                                               # locking bolts round the edge
        a = 2 * math.pi * j / 8 + math.pi / 8
        p.cyl("brass", D @ Matrix.Translation((R * .9 * math.cos(a), R * .9 * math.sin(a), .27)), .06, .08, 16)
    p.cyl("brass", D @ Matrix.Translation((0, 0, .34)), .13, .10, 24)               # hub
    for j in range(4):                                                               # spoked wheel
        a = j * math.pi / 4
        p.box("brass", D @ Matrix.Translation((0, 0, .40)) @ Matrix.Rotation(a, 4, "Z"), (1.0, .045, .045))
    p.torus("brass", D @ Matrix.Translation((0, 0, .40)), .50, .03, 40, 6)
    for j in range(8):
        a = j * math.pi / 4
        p.ball("brass", D @ Matrix.Translation((.53 * math.cos(a), .53 * math.sin(a), .40)), .045, 8)
    for dz in (-.45, .45):                                                           # hinges on the wall side
        hx = -s * (R + .25)
        p.box("iron", W @ Matrix.Translation((hx, -.18, dz)), (.30, .22, .22))
        p.cyl("brass", W @ Matrix.Translation((hx - s * .1, -.30, dz)), .07, .30, 16)
    p.cyl("gold", D @ Matrix.Translation((.16, -.20, .40)), .06, .03, 16)            # combination dial
    p.done()
    return c


def harbour_window(m, s=1):
    """A big round harbour window in the angled wall behind Mags's seat: brass ring, bolts, a cross of iron glazing bars
    and the sunset sea of goblin_decor's portholes, so his shots look out over the harbour."""
    import goblin_decor
    c, rz, inw = side_wall_frame(s, backdrop_at())
    p = Piece("Studio harbour window", m); R = .95; zc = 2.65
    W = Matrix.Translation((c.x, c.y, zc)) @ Matrix.Rotation(rz, 4, "Z"); D = W @ Matrix.Rotation(FACE, 4, "X")
    p.cyl("iron", D @ Matrix.Translation((0, 0, .02)), R + .20, .05, 48)
    p.torus("brass", D @ Matrix.Translation((0, 0, .08)), R, .09, 48, 10)
    p.torus("brass", D @ Matrix.Translation((0, 0, .12)), R - .10, .03, 48, 6)
    for j in range(14):
        a = 2 * math.pi * j / 14
        p.ball("iron", D @ Matrix.Translation(((R + .12) * math.cos(a), (R + .12) * math.sin(a), .10)), .032, 6)
    for a in (0, math.pi / 2):
        p.box("iron", D @ Matrix.Translation((0, 0, .09)) @ Matrix.Rotation(a, 4, "Z"), (2 * R - .1, .045, .04))
    p.box("timber", W @ Matrix.Translation((0, -.20, -R - .16)), (R * 1.6, .34, .10))   # a sill
    p.done()
    # the sea picture reads its 'Generated' coordinates: built flat in its own space, then stood up (local y = up)
    view = Piece("Studio harbour view", dict(view=goblin_decor._harbour()))
    view.cyl("view", Matrix(), R - .04, .01, 48, smooth=False)
    v = view.done(shadows=False); v.matrix_world = D @ Matrix.Translation((0, 0, .055))
    return c


def wall_lamps(m):
    """Brass wall lamps with glowing amber glass on the far ends of the angled walls and down the side walls: the room's
    dark corners showed in the side seats' three-quarter shots. Emission only (no extra Cycles lights)."""
    p = Piece("Studio wall lamps", m); spots = []
    for s in (-1, 1):
        c, rz, inw = side_wall_frame(s, 3.0 if set_style() == "arch" else 3.72); spots.append((c, rz))
        ox = s * (SIDE_C.x + SIDE_LEN / 2 * math.cos(SIDE_ANG))
        for y in (-.4, -3.4):      # the side walls: local -y must point into the room (was s * pi / 2, lamps inside the wall)
            spots.append((Vector((ox - s * .14, y)), -s * math.pi / 2 if set_style() != "arch" else s * math.pi / 2))
    for c, rz in spots:
        W = Matrix.Translation((c.x, c.y, 3.95)) @ Matrix.Rotation(rz, 4, "Z")   # above the seated heads in every shot
        p.box("brass", W @ Matrix.Translation((0, -.03, 0)), (.22, .06, .34))
        p.rod("iron", W @ Vector((0, -.05, 0)), W @ Vector((0, -.30, .06)), .018)
        p.lathe("lamp", W @ Matrix.Translation((0, -.34, -.02)), [(.07, 0), (.09, .08), (.08, .20), (.05, .24), (0, .25)], 16)
        p.lathe("brass", W @ Matrix.Translation((0, -.34, .22)), [(.11, 0), (.06, .07), (.015, .10), (0, .10)], 16)
        p.cyl("brass", W @ Matrix.Translation((0, -.34, -.03)), .085, .04, 16)
    return p.done(shadows=False), len(spots)


def studio_lights(window_at=None):
    """Light the set like a studio (Dec 22 roadmap item 48): two warm spots from the lighting rig graze the arch columns,
    so the riveted iron and brass bands read instead of sinking into the wall, and the harbour window behind Mags's seat
    throws a soft sunset-coloured edge onto the seat, as a real window would. Three lights in all, no shadows on the
    window light (it lights an edge, it must not draw a second shadow of the anchor on the desk)."""
    made = []
    for s in (-1, 1):
        L = bpy.data.lights.new(f"Studio arch wash {'L' if s < 0 else 'R'}", "SPOT"); L.energy = 600
        L.color = (1.0, .74, .48); L.spot_size = math.radians(30); L.spot_blend = .7; L.shadow_soft_size = .3
        o = bpy.data.objects.new(L.name, L); bpy.context.scene.collection.objects.link(o)
        o.location = (s * 1.7, -2.6, 6.4)
        # the arch columns (old set), or the timber of the angled walls beside the screens (the clear set): never the screens
        tgt = Vector((s * COL_X, COL_Y, 3.1)) if set_style() == "arch" else Vector((s * 3.9, 1.05, 4.2))
        o.rotation_euler = (tgt - o.location).to_track_quat("-Z", "Y").to_euler(); o[TAG] = True; made.append(o)
    if window_at is not None:
        L = bpy.data.lights.new("Studio window glow", "AREA"); L.shape = "DISK"; L.size = 1.4; L.energy = 300
        L.color = (1.0, .62, .44)
        try: L.use_shadow = False
        except Exception: pass
        o = bpy.data.objects.new(L.name, L); bpy.context.scene.collection.objects.link(o)
        c, rz, inw = window_at
        o.location = (c.x + inw.x * .35, c.y + inw.y * .35, 2.65)
        tgt = Vector((SIDE_C.x * .46, -.48, 2.30))      # the right-hand seat's head, roughly (show_stage SEATS mags 0.5 rad)
        o.rotation_euler = (tgt - o.location).to_track_quat("-Z", "Y").to_euler(); o[TAG] = True; made.append(o)
    return len(made)


# ------------------------------------------------------------------ the clear set (Dec 23)
BEAM_Y, BEAM_Z = 2.30, 5.42     # the header beam: just in front of the wall, above the header display (top 5.14)


def header_beam(m):
    """What a business channel hangs over its video wall (Bloomberg's header element, CNBC's lighting truss), in goblin
    iron and brass: one riveted box beam across the whole wall above the header display, on iron hangers to the ceiling,
    the GoldCandle gear and candle in its middle. Nothing comes down in front of a screen."""
    p = Piece("Studio header beam", m); half = 4.05
    p.box("iron", T(0, BEAM_Y, BEAM_Z), (2 * half, .34, .30))
    for dz in (-.16, .16):
        p.box("brass", T(0, BEAM_Y - .175, BEAM_Z + dz), (2 * half, .02, .04))
    p.rivets("brass", (-half + .1, BEAM_Y - .19, BEAM_Z), (half - .1, BEAM_Y - .19, BEAM_Z), 34, .018)
    for x in (-3.6, -1.2, 1.2, 3.6):
        p.rod("iron", (x, BEAM_Y, BEAM_Z + .15), (x, BEAM_Y, CEIL_Z - .38), .028)
        p.box("brass", T(x, BEAM_Y, BEAM_Z + .2), (.16, .30, .08))
    for sx in (-1, 1):                                        # end caps where the beam meets the angled walls
        p.box("iron", T(sx * half, BEAM_Y, BEAM_Z), (.20, .44, .44))
        p.box("brass", T(sx * half, BEAM_Y - .225, BEAM_Z), (.16, .02, .36))
    p.done()
    if set_style() == "floor": return          # the emerald crystal stands here instead (screen_frame)
    k = Piece("Studio keystone gear", m); cz = BEAM_Z + .52; G = T(0, BEAM_Y - .22, cz, 0, FACE)
    k.cyl("brass", G, .36, .09, 36); k.cyl("iron", G @ Matrix.Translation((0, 0, -.05)), .28, .05, 32)
    for j in range(14):
        a = 2 * math.pi * j / 14
        k.box("brass", G @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((.40, 0, 0)), (.10, .09, .09))
    k.cyl("candle", T(0, BEAM_Y - .32, cz - .05), .045, .24, 16)
    k.ball("flame", T(0, BEAM_Y - .32, cz + .13) @ Matrix.Diagonal((1, 1, 1.9, 1)), .03, 10)
    k.done()


def clear_wall():
    """Moves the pieces that hung over the screen wall to the angled walls beside it, where a lamp or a notice belongs on
    a real set: wow_look's four lanterns (two hung in front of the charts, two sat on the old columns), goblin_decor's two
    notices (over the header's ends); wow_look's steam wisps rose in front of the charts and are left out of the render.
    Idempotent (gc_studio_cleared)."""
    moved, hidden = 0, 0
    def move_group(prefix, anchor_name, c, rz, z):
        nonlocal moved
        a = bpy.data.objects.get(anchor_name)
        if a is None or a.get("gc_studio_cleared"): return
        P = a.matrix_world.translation.copy()
        M = Matrix.Translation((c.x, c.y, z)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Translation(-P)
        for o in [o for o in bpy.data.objects if o.name.startswith(prefix) and o.parent is None]:
            o.matrix_world = M @ o.matrix_world; o["gc_studio_cleared"] = True; moved += 1
    # lanterns 0 and 1: on the angled walls between the tall side screen and the door or window, above head height;
    # lanterns 2 and 3 and the two notices: on the side walls running toward the cameras
    for k, (sx, along, z) in enumerate(((-1, 1.27, 4.05), (1, 1.27, 4.05))):
        c, rz, inw = side_wall_frame(sx, along); c = c + inw * .30
        move_group(f"WOW lantern {k} ", f"WOW lantern {k} glass", c, rz, z)
    ox = lambda sx: sx * (SIDE_C.x + SIDE_LEN / 2 * math.cos(SIDE_ANG)) - sx * .14
    for k, sx in ((2, -1), (3, 1)):
        move_group(f"WOW lantern {k} ", f"WOW lantern {k} glass", Vector((ox(sx) - sx * .30, -1.9)), -sx * math.pi / 2, 3.7)
    for k, sx in enumerate((-1, 1)):
        move_group(f"Goblin notice {k}", f"Goblin notice {k}", Vector((ox(sx) - sx * .02, -2.6)), -sx * math.pi / 2, 2.9)
    for o in bpy.data.objects:
        if o.name.startswith("WOW steam") and not o.hide_render:
            o.hide_render = True; o.hide_viewport = True; hidden += 1
    return dict(moved=moved, steam_hidden=hidden)


# ------------------------------------------------------------------ the clear set, part 2 (Kevin, Dec 23: "All three together")
def _picture_material(name, arr, strength=1.0):
    """An emissive material showing a picture painted in code (studio_pictures.py), packed into the .blend."""
    img = bpy.data.images.get(name)
    if img is None:
        h, w = arr.shape[:2]
        img = bpy.data.images.new(name, w, h, alpha=False); img.pixels.foreach_set(arr.astype("float32").ravel())
        img.file_format = "PNG"; img.pack()
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission"); tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img; tex.interpolation = "Linear"; em.inputs["Strength"].default_value = strength
    nt.links.new(tex.outputs["Color"], em.inputs["Color"]); nt.links.new(em.outputs[0], out.inputs["Surface"])
    try: m.cycles.emission_sampling = "NONE"      # a picture, not a lamp: no light-sampling cost
    except Exception: pass
    return m


def _picture_plane(name, mat, W, w, h):
    """A w x h picture standing in a wall frame W (local x along the wall, local -y into the room), its UVs filling it."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for li, (u, v) in zip(range(4), ((0, 0), (1, 0), (1, 1), (0, 1))): uv.data[li].uv = (u, v)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.matrix_world = W; o[TAG] = True
    try: o.visible_shadow = False
    except Exception: pass
    _made.append(o); return o


def seamless_wall(m):
    """The screen wall as one surface, the way a business channel's LED wall reads (Bloomberg): the wood between the
    screens turns to a deep, glossy black glass, every screen gets a thin brass frame in place of the dark iron bezel, and
    the copper pipe and valves that ran across the charts come off. Returns what it changed."""
    led = bpy.data.materials.get("Studio LED black") or bpy.data.materials.new("Studio LED black")
    led.use_nodes = True; b = led.node_tree.nodes.get("Principled BSDF")
    if b:
        b.inputs["Base Color"].default_value = (.010, .013, .020, 1); b.inputs["Roughness"].default_value = .28
        b.inputs["Emission Color"].default_value = (.02, .05, .10, 1); b.inputs["Emission Strength"].default_value = .25
    n_bg = n_frame = n_pipe = 0
    for o in bpy.data.objects:
        nm = o.name
        if nm.startswith("Market video wall") and o.type == "MESH":
            for sl in o.material_slots: sl.link = "OBJECT"; sl.material = led
            n_bg += 1
        elif (nm.startswith("Wall tile") and "bezel" in nm) or nm.startswith("Wall lead bezel"):
            for sl in o.material_slots: sl.link = "OBJECT"; sl.material = m["brass"]
            n_frame += 1
        elif nm.startswith(("Copper pipe", "Copper riser", "Goblin valve")) and not o.hide_render:
            o.hide_render = True; o.hide_viewport = True; n_pipe += 1
    return dict(backing=n_bg, brass_frames=n_frame, pipes_off=n_pipe)


SIDE_SCREEN = (.62, .90, 1.45, 4.45)    # along the angled wall from its inner end (m), width, bottom and top z


def side_screens(m):
    """Tall portrait screens on the angled walls right beside the screen wall, like the video panels a business channel
    puts on its pillars (CNBC): a market column on each, in a thin brass frame with rivets top and bottom."""
    import studio_pictures as SP
    along, w, z0, z1 = SIDE_SCREEN; h = z1 - z0; out = []
    p = Piece("Studio side screen frames", m)
    for k, s_ in enumerate((-1, 1)):
        c, rz, inw = side_wall_frame(s_, along)
        W = Matrix.Translation((c.x, c.y, (z0 + z1) / 2)) @ Matrix.Rotation(rz, 4, "Z")
        mat = _picture_material(f"Studio side screen {k}", SP.ticker_column(256, 900, seed=11 + k), 1.1)
        _picture_plane(f"Studio side screen {k}", mat, W @ Matrix.Translation((0, -.035, 0)), w, h)
        p.box("iron", W @ Matrix.Translation((0, -.012, 0)), (w + .12, .04, h + .12))          # backing in the wall
        for dx in (-(w / 2 + .03), w / 2 + .03):
            p.box("brass", W @ Matrix.Translation((dx, -.04, 0)), (.03, .03, h + .06))
        for dz in (-(h / 2 + .03), h / 2 + .03):
            p.box("brass", W @ Matrix.Translation((0, -.04, dz)), (w + .09, .03, .03))
            p.rivets("brass", W @ Vector((-w / 2, -.06, dz)), W @ Vector((w / 2, -.06, dz)), 6, .014, normal=tuple(inw.to_3d()))
        out.append(tuple(round(v, 2) for v in c))
    p.done()
    return out


def big_window(m, s=1):
    """A big window onto a goblin harbour town at dusk (studio_pictures.harbour_dusk) in the angled wall behind the
    right-hand seat, as Bloomberg and CNBC put their city behind the desk: an iron frame with brass edging, glazing bars
    in a 3 x 2 grid and a timber sill."""
    import studio_pictures as SP
    c, rz, inw = side_wall_frame(s, backdrop_at()); w, h, zc = 2.05, 2.15, 2.68
    W = Matrix.Translation((c.x, c.y, zc)) @ Matrix.Rotation(rz, 4, "Z")
    mat = _picture_material("Studio harbour town", SP.harbour_dusk(1024, 768), 1.15)
    _picture_plane("Studio harbour town", mat, W @ Matrix.Translation((0, -.03, 0)), w, h)
    p = Piece("Studio big window", m)
    for dx in (-(w / 2 + .07), w / 2 + .07):
        p.box("iron", W @ Matrix.Translation((dx, -.06, 0)), (.14, .12, h + .28))
        p.box("brass", W @ Matrix.Translation((dx, -.125, 0)), (.05, .02, h + .22))
    for dz in (-(h / 2 + .07), h / 2 + .07):
        p.box("iron", W @ Matrix.Translation((0, -.06, dz)), (w + .28, .12, .14))
        p.box("brass", W @ Matrix.Translation((0, -.125, dz)), (w + .22, .02, .05))
    for dx in (-w / 6, w / 6):                                         # glazing bars
        p.box("iron", W @ Matrix.Translation((dx, -.05, 0)), (.045, .05, h))
    p.box("iron", W @ Matrix.Translation((0, -.05, h * .08)), (w, .05, .045))
    p.box("timber", W @ Matrix.Translation((0, -.20, -h / 2 - .16)), (w + .4, .34, .10))     # sill
    p.rivets("brass", W @ Vector((-w / 2, -.13, h / 2 + .07)), W @ Vector((w / 2, -.13, h / 2 + .07)), 10, .016, normal=tuple(inw.to_3d()))
    p.done()
    return c


# ------------------------------------------------------------------ the trading floor (Kevin's inspiration picture, Dec 23)
def floor_materials(m):
    get = bpy.data.materials.get
    return dict(m,
        emerald=_mat("Studio emerald", (.05, .55, .22), 0, .08, (.10, 1.0, .35), 4.5),
        green_glass=_mat("Studio green lantern glass", (.1, .7, .3), 0, .2, (.15, 1.0, .40), 6.0),
        banner=_painted("Studio green banner", (.03, .20, .09), (.06, .30, .13), 6, rough=.9, bump=.15),
        silver=_mat("Studio silver bar", (.75, .76, .78), 1, .25),
        ore=_painted("Studio ore", (.18, .16, .15), (.42, .30, .20), 9, rough=.8, metal=.3, bump=.5),
        cloth_red=_mat("Studio cloth red", (.45, .05, .05), 0, .85),
        cloth_blue=_mat("Studio cloth blue", (.08, .12, .45), 0, .85),
        leather=_painted("Studio leather", (.20, .10, .04), (.30, .16, .07), 7, rough=.7, bump=.3),
        potion_red=_mat("Studio potion red", (.8, .05, .08), 0, .1, (.9, .05, .08), 2.5),
        potion_blue=_mat("Studio potion blue", (.1, .2, .9), 0, .1, (.15, .3, 1.0), 2.5),
        potion_violet=_mat("Studio potion violet", (.5, .1, .8), 0, .1, (.6, .15, .9), 2.5),
        case_back=_painted("Studio case lining", (.03, .12, .06), (.05, .18, .09), 5, rough=.9, bump=.1),
        platform=_mat("Studio polished platform", (.05, .045, .05), .2, .12),
    )


def screen_frame(m):
    """The heavy brass frame round the whole screen wall in the picture: thick bolted bars, angled corner plates, and an
    emerald crystal standing on the header beam where the gear was (the gear moves to the overhead machinery)."""
    p = Piece("Studio screen frame", m); x0, x1, z0, z1, y = 3.80, 3.80, 1.50, 5.22, 2.38
    for sx in (-1, 1):
        p.box("brass", T(sx * x0, y, (z0 + z1) / 2), (.20, .14, z1 - z0 + .2))
        p.rivets("brass", (sx * x0, y - .08, z0), (sx * x0, y - .08, z1), 14, .02)
    p.box("brass", T(0, y, z0 - .02), (2 * x0 + .2, .14, .16))
    for sx in (-1, 1):
        for sz, z in ((-1, z0), (1, z1)):
            p.box("brass", T(sx * (x0 - .18), y - .05, z - sz * .18) @ Matrix.Rotation(sx * sz * math.pi / 4, 4, "Y"), (.46, .06, .16))
            p.ball("brass", T(sx * x0, y - .09, z), .07, 10)
    p.done()
    c = Piece("Studio emerald crystal", m); cz = BEAM_Z + .78
    c.box("brass", T(0, BEAM_Y - .05, BEAM_Z + .22), (.62, .30, .14))                    # its brass cradle
    for sx in (-1, 1):
        c.box("brass", T(sx * .26, BEAM_Y - .05, BEAM_Z + .40) @ Matrix.Rotation(sx * .4, 4, "Y"), (.06, .2, .36))
    c.cyl("emerald", T(0, BEAM_Y - .05, cz) @ Matrix.Diagonal((.75, .75, 1, 1)), .42, .80, 6, r2=.0, smooth=False)
    c.cyl("emerald", T(0, BEAM_Y - .05, cz - .55) @ Matrix.Rotation(math.pi, 4, "X") @ Matrix.Diagonal((.75, .75, 1, 1)), .42, .30, 6, r2=.0, smooth=False)
    c.done(shadows=False)


def overhead_machinery(m):
    """Copper pipes along the top of the screen wall that turn up into the ceiling, two pressure gauges on the beam,
    gears beside them and two vent stacks at the corners: the goblin works above the screens, never across them."""
    p = Piece("Studio overhead machinery", m); y = BEAM_Y - .02
    for z, r in ((BEAM_Z + .34, .07), (BEAM_Z + .52, .05)):
        p.rod("copper", (-3.7, y + .1, z), (3.7, y + .1, z), r, 14)
    for x in (-3.1, -1.9, 1.9, 3.1):
        p.rod("copper", (x, y + .1, BEAM_Z + .34), (x, y + .1, CEIL_Z - .35), .06, 12)
        p.cyl("brass", T(x, y + .1, BEAM_Z + .34), .09, .10, 14)
    for x in (-1.15, 1.15):                                                    # gauges on the beam
        G = T(x, BEAM_Y - .20, BEAM_Z + .06, 0, FACE)
        p.cyl("brass", G, .20, .06, 28); p.cyl("onair_off", G @ Matrix.Translation((0, 0, .035)), .16, .01, 28)
        p.box("onair", G @ Matrix.Translation((.05, 0, .045)) @ Matrix.Rotation(.6, 4, "Z"), (.12, .015, .01))
    for x, r in ((-2.35, .34), (2.45, .28)):                                   # gears (the old keystone gear's company)
        G = T(x, BEAM_Y - .1, BEAM_Z + .60, 0, FACE)
        p.cyl("brass", G, r, .06, 32); p.cyl("iron", G @ Matrix.Translation((0, 0, .04)), r * .35, .06, 16)
        for j in range(12):
            a = 2 * math.pi * j / 12
            p.box("brass", G @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((r + .04, 0, 0)), (.08, .07, .06))
    for sx in (-1, 1):                                                         # vent stacks
        p.cyl("iron", T(sx * 3.55, y + .05, BEAM_Z + .75), .11, .65, 16); p.cyl("brass", T(sx * 3.55, y + .05, BEAM_Z + 1.08), .14, .06, 16)
    p.done()


def display_cases(m):
    """The auction goods on show either side of the screen wall: a glass-fronted brass case on each angled wall with a
    green lining and three shelves of the trade, ore and gold bars, potions and gems, cloth, leather and coin bags, and
    a green lantern on top. Our own little models, in code."""
    import random as _r
    along, w, z0, z1 = SIDE_SCREEN[0], 1.0, 1.55, 3.55; h = z1 - z0; out = []
    p = Piece("Studio display cases", m)
    for k, s_ in enumerate((-1, 1)):
        rnd = _r.Random(20 + k)
        c, rz, inw = side_wall_frame(s_, along)
        W = Matrix.Translation((c.x, c.y, (z0 + z1) / 2)) @ Matrix.Rotation(rz, 4, "Z")
        L = lambda x, y_, z: W @ Matrix.Translation((x, y_, z))
        p.box("case_back", L(0, -.02, 0), (w, .04, h)); p.box("timber", L(0, -.20, -h / 2 + .03), (w + .08, .40, .06))
        p.box("timber", L(0, -.20, h / 2 - .03), (w + .08, .40, .06))
        for sx in (-1, 1): p.box("brass", L(sx * (w / 2 + .02), -.20, 0), (.06, .42, h + .06))
        p.box("brass", L(0, -.41, h / 2 + .01), (w + .14, .04, .06)); p.box("brass", L(0, -.41, -h / 2 - .01), (w + .14, .04, .06))
        shelves = [-h / 2 + .06 + i * (h - .12) / 3 for i in range(3)]
        for z in shelves[1:]: p.box("brass", L(0, -.20, z), (w, .38, .03))
        z = shelves[0] + .03                                                   # bottom: ore and gold bars
        for i in range(3): p.ball("ore", L(-.32 + i * .14, -.20, z + .07) @ Matrix.Diagonal((1, .8, .7, 1)), .08, 6)
        for i in range(3):
            for j in range(2 - (i == 2)):
                p.box("gold", L(.12 + i * .11, -.20 + j * .02, z + .03 + j * .05), (.10, .16, .045))
        z = shelves[1] + .02                                                   # middle: potions and gems
        for i, key in enumerate(("potion_red", "potion_blue", "potion_violet")):
            x = -.36 + i * .13
            p.cyl(key, L(x, -.20, z + .07), .045, .12, 12); p.ball(key, L(x, -.20, z + .16), .05, 10)
            p.cyl("cloth_red" if i == 0 else "timber", L(x, -.20, z + .23), .015, .04, 8)
        for i in range(3):
            p.cyl("emerald", L(.12 + i * .12, -.20, z + .07) @ Matrix.Diagonal((1, 1, 1.4, 1)), .05, .1, 6, r2=0, smooth=False)
            p.cyl("emerald", L(.12 + i * .12, -.20, z + .03) @ Matrix.Rotation(math.pi, 4, "X") @ Matrix.Diagonal((1, 1, .8, 1)), .05, .06, 6, r2=0, smooth=False)
        z = shelves[2] + .02                                                   # top: cloth, leather, coin bags
        for i, key in enumerate(("cloth_red", "cloth_blue")):
            p.cyl(key, L(-.30 + i * .17, -.20, z + .08) @ Matrix.Rotation(math.pi / 2, 4, "X"), .07, .30, 16)
        p.box("leather", L(.05, -.20, z + .02), (.22, .26, .03)); p.box("leather", L(.06, -.21, z + .05), (.20, .24, .025))
        for i in range(2):
            p.ball("leather", L(.30 + i * .12 * (-1 if i else 1) * 0 + i * .0, -.20 + i * .06, z + .09) @ Matrix.Diagonal((1, 1, 1.15, 1)), .085, 10)
            p.cyl("gold", L(.30, -.30 + i * .06, z + .02 + i * .02), .035, .012, 12)
        # green lantern on top
        p.cyl("brass", L(0, -.20, h / 2 + .06), .10, .04, 16)
        p.lathe("green_glass", L(0, -.20, h / 2 + .08), [(.07, 0), (.09, .08), (.08, .22), (.05, .26), (0, .27)], 16)
        p.lathe("brass", L(0, -.20, h / 2 + .34), [(.11, 0), (.06, .07), (.015, .11), (0, .11)], 16)
        out.append(tuple(round(v, 2) for v in c))
    p.done()
    return out


def _arched_picture(name, mat, W, w, h, segs=16):
    """A picture with a round top (an arched window): straight sides h tall, then a half circle of radius w / 2."""
    r = w / 2; pts = [(-r, -h / 2), (r, -h / 2)]
    pts += [(r * math.cos(math.pi * i / segs), h / 2 + r * math.sin(math.pi * i / segs)) for i in range(segs + 1)]
    H = h + r
    me = bpy.data.meshes.new(name); me.from_pydata([(x, 0, z) for x, z in pts], [], [tuple(range(len(pts)))])
    uv = me.uv_layers.new()
    for li, vi in enumerate(me.polygons[0].vertices):
        x, z = pts[vi]; uv.data[li].uv = (x / w + .5, (z + h / 2) / H)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.matrix_world = W; o[TAG] = True
    try: o.visible_shadow = False
    except Exception: pass
    _made.append(o); return o


def arched_window(m, s):
    """A tall arched window onto the harbour town at dusk (both angled walls in the picture), iron frame with brass
    edging and rivets, glazing bars, a timber sill, and a green banner with the gold candle hanging beside it."""
    import studio_pictures as SP
    c, rz, inw = side_wall_frame(s, backdrop_at()); w, h, zb = 1.75, 1.75, 1.45
    zc = zb + h / 2; W = Matrix.Translation((c.x, c.y, zc)) @ Matrix.Rotation(rz, 4, "Z"); r = w / 2
    mat = _picture_material(f"Studio harbour town {'L' if s < 0 else 'R'}", SP.harbour_dusk(1024, 900, seed=7 + (s > 0)), 1.15)
    _arched_picture(f"Studio harbour town {'L' if s < 0 else 'R'}", mat, W @ Matrix.Translation((0, -.03, 0)), w, h)
    p = Piece(f"Studio arched window {'L' if s < 0 else 'R'}", m)
    L = lambda x, y_, z: W @ Matrix.Translation((x, y_, z))
    for sx in (-1, 1):
        p.box("iron", L(sx * (r + .07), -.06, 0), (.14, .12, h)); p.box("brass", L(sx * (r + .07), -.125, 0), (.05, .02, h))
    n = 14
    for i in range(n):
        a0, a1 = math.pi * i / n, math.pi * (i + 1) / n; am = (a0 + a1) / 2; rr = r + .07
        P = Vector((rr * math.cos(am), 0, h / 2 + rr * math.sin(am))); seg = 2 * rr * math.sin((a1 - a0) / 2) + .02
        R = Matrix.Rotation(-(am - math.pi / 2), 4, "Y")
        p.box("iron", W @ Matrix.Translation((P.x, -.06, P.z)) @ R, (seg, .12, .14))
        p.box("brass", W @ Matrix.Translation((P.x, -.125, P.z)) @ R, (seg, .02, .05))
    p.box("iron", L(0, -.05, 0), (.045, .05, h + r * .95))                      # glazing bars
    for z in (-h / 4, h / 4): p.box("iron", L(0, -.05, z), (w, .05, .04))
    p.box("timber", L(0, -.20, -h / 2 - .08), (w + .4, .34, .10))
    p.done()
    # green banner on the outer side of the window, gold candle on it
    b = Piece(f"Studio banner {'L' if s < 0 else 'R'}", m)
    cb, rzb, inwb = side_wall_frame(s, min(SIDE_LEN - .3, backdrop_at() + 1.25))
    B = Matrix.Translation((cb.x, cb.y, 3.3)) @ Matrix.Rotation(rzb, 4, "Z")
    b.rod("brass", B @ Vector((-.32, -.10, 1.05)), B @ Vector((.32, -.10, 1.05)), .02)
    b.box("banner", B @ Matrix.Translation((0, -.08, .1)), (.56, .02, 1.9))
    b.box("banner", B @ Matrix.Translation((0, -.08, -.92)) @ Matrix.Rotation(math.pi / 4, 4, "Y"), (.40, .02, .40))
    b.box("brass", B @ Matrix.Translation((0, -.095, .1)), (.48, .01, .02)); b.box("brass", B @ Matrix.Translation((0, -.095, .85)), (.48, .01, .02))
    b.box("gold", B @ Matrix.Translation((0, -.10, .35)), (.07, .01, .42)); b.box("gold", B @ Matrix.Translation((0, -.10, .62)), (.015, .01, .16))
    b.done()
    return c


def desk_emblem(m):
    """The golden candlestick emblem on the desk's front (the picture's centrepiece of the desk): a brass plate with a
    bevelled edge and six gold candles of rising height, on the front face below the desk's own logo."""
    p = Piece("Studio desk emblem", m); y, z = -1.80, .30
    p.box("iron", T(0, y + .02, z), (.86, .03, .20)); p.box("brass", T(0, y, z), (.80, .02, .16))
    for sx in (-1, 1): p.box("brass", T(sx * .47, y, z) @ Matrix.Rotation(math.pi / 4, 4, "Y"), (.12, .02, .12))
    for i, hgt in enumerate((.05, .07, .06, .09, .08, .11)):
        x = -.25 + i * .1; p.box("gold", T(x, y - .015, z - .05 + hgt / 2), (.035, .01, hgt))
        p.box("gold", T(x, y - .015, z - .05 + hgt / 2), (.006, .012, hgt + .04))
    p.done()


def round_platform(m, arc):
    """A polished round platform under the desk and the seats, edged in brass (the picture's floor): 3 cm high so chairs and
    feet stay put, centred on the desk's curve."""
    cy = (arc["cy"] if isinstance(arc, dict) else -4.29) + 2.9; R = 4.2
    p = Piece("Studio round platform", m)
    p.cyl("platform", T(0, cy, .015), R, .03, 96)
    p.torus("inlay", T(0, cy, .03), R, .03, 96, 6)
    p.torus("inlay", T(0, cy, .031), R - .35, .012, 96, 4)
    p.done()


# ------------------------------------------------------------------ studio signs and floor
def on_air(m):
    """The ON AIR box over the arch, screen right, lit red: every live studio has one."""
    import goblin_decor
    x, y, z = 1.80, COL_Y - .45, SPRING_Z + .25          # hung under the arch, right of the keystone: in every room shot
    if set_style() != "arch":
        x, y, z = 2.55, BEAM_Y - .30, BEAM_Z + .55        # standing on the header beam, screen right, above the header display
    p = Piece("Studio on air box", m)
    p.box("onair_off", T(x, y, z), (1.25, .22, .40)); p.box("brass", T(x, y - .115, z), (1.31, .02, .46))
    p.box("onair_off", T(x, y - .12, z), (1.19, .02, .34))
    for dx in (-.4, .4):                                  # two chains up to the arch (old set) or two brackets down to the beam
        if set_style() == "arch": p.rod("iron", (x + dx, y, z + .2), (x + dx, y + .40, z + .75), .012)
        else: p.rod("iron", (x + dx, y, z - .2), (x + dx, y + .30, z - .5), .016)
    p.done()
    t = goblin_decor.text("Studio on air letters", "ON AIR", (x, y - .14, z - .01), .25, m["onair"], font="sans")
    t[TAG] = True; _made.append(t)


def floor_inlay(m, arc):
    """A brass compass rose with a coin at its heart, set into the floor in front of the desk."""
    cx, cy = 0.0, arc["cy"] - .35
    # on the trading floor's platform (3 cm) the inlay sits on its top
    p = Piece("Studio floor inlay", m); M = T(cx, cy, .034 if set_style() == "floor" else .004)
    p.torus("inlay", M, 1.55, .035, 72, 6); p.torus("inlay", M, 1.30, .02, 72, 6)
    p.cyl("inlay", M, .42, .012, 40); p.cyl("stone", M @ Matrix.Translation((0, 0, .004)), .34, .012, 40)
    p.torus("inlay", M @ Matrix.Translation((0, 0, .01)), .26, .015, 40, 6)
    for j in range(8):
        a = 2 * math.pi * j / 8; L = 1.45 if j % 2 == 0 else .95
        bm = p.bm; tip = M @ Vector((L * math.cos(a), L * math.sin(a), .006))
        l = M @ Vector((.12 * math.cos(a + 1.3), .12 * math.sin(a + 1.3), .006))
        r = M @ Vector((.12 * math.cos(a - 1.3), .12 * math.sin(a - 1.3), .006))
        base = M @ Vector((.45 * math.cos(a), .45 * math.sin(a), .006))
        f = bm.faces.new((bm.verts.new(base), bm.verts.new(r), bm.verts.new(tip), bm.verts.new(l)))
        f.material_index = p._slot("inlay")
    p.done(shadows=False)


# ------------------------------------------------------------------ cargo in the back corners
def cargo(m, M, kind, seed=0):
    r = random.Random(seed); p = Piece(f"Studio cargo {kind} {seed}", m)
    if kind == "crates":
        for (x, y, z, w, h, rz) in ((0, 0, 0, .85, .75, .05), (.95, .1, 0, .70, .62, -.12), (.35, .05, .75, .62, .55, .2)):
            B = M @ T(x, y, z + h / 2, rz)
            p.box("crate", B, (w, w * .9, h))
            for dz in (-h / 2 + .05, h / 2 - .05):
                p.box("timber", B @ Matrix.Translation((0, -w * .45 - .01, dz)), (w + .02, .05, .08))
            p.box("timber", B @ Matrix.Translation((0, -w * .45 - .02, 0)) @ Matrix.Rotation(math.atan2(h, w), 4, "Y"),
                  (math.hypot(w, h) * .85, .04, .07))
            for dx in (-1, 1):
                for dz in (-1, 1):
                    p.box("iron", B @ Matrix.Translation((dx * (w / 2 - .02), -w * .45 - .02, dz * (h / 2 - .04))), (.10, .02, .10))
        p.lathe("rope", M @ T(.45, -.1, 1.30), [(.16, 0), (.20, .02), (.21, .06), (.18, .10), (.10, .11)], 20)
    elif kind == "barrels":
        for (x, y, rz, h, rr) in ((0, 0, 0, .95, .36), (.78, .2, .4, .85, .32), (.32, .62, .9, .95, .36)):
            B = M @ T(x, y, 0, rz)
            p.lathe("stave", B, [(rr * .82, 0), (rr * .93, h * .12), (rr, h * .5), (rr * .93, h * .88), (rr * .82, h)], 24)
            p.cyl("timber", B @ Matrix.Translation((0, 0, h - .012)), rr * .80, .025, 24)
            for zz, k in ((h * .1, .91), (h * .3, .985), (h * .7, .985), (h * .9, .91)):
                p.torus("iron", B @ Matrix.Translation((0, 0, zz)), rr * k, .014, 32, 6)
    elif kind == "chest":
        B = M @ T(0, 0, .28)
        p.box("crate", B, (1.0, .62, .56)); p.box("brass", B @ Matrix.Translation((0, 0, .26)), (1.04, .66, .06))
        for dx in (-.42, 0, .42): p.box("iron", B @ Matrix.Translation((dx, 0, 0)), (.07, .66, .58))
        lid = B @ Matrix.Translation((0, .31, .30)) @ Matrix.Rotation(-1.1, 4, "X") @ Matrix.Translation((0, -.31, .08))
        p.box("crate", lid, (1.0, .62, .14)); p.box("brass", lid @ Matrix.Translation((0, 0, .07)), (1.04, .64, .03))
        for j in range(60):        # a heap of coins in the open chest
            a = r.uniform(0, 2 * math.pi); d = r.uniform(0, .36); h = .26 + .14 * (1 - d / .36) + r.uniform(-.02, .02)
            p.cyl("gold", B @ Matrix.Translation((d * math.cos(a) * 1.15, d * math.sin(a) * .7, h)) @
                  Matrix.Rotation(r.uniform(-.5, .5), 4, "X"), .045, .012, 12)
    return p.done()


# ------------------------------------------------------------------ tidy what earlier passes left in the way
DROP_PREFIX = ("Goblin coin sack 0", "Goblin coin sack 1", "Goblin coin sack 2", "Goblin crate 0", "Goblin crate 1",
               "Goblin rope coil", "Goblin porthole", "Goblin wheel", "Goblin barrel 0", "Goblin palm fronds",
               "Goblin barrel 1", "Goblin barrel 2", "Goblin barrel 4", "Goblin crate 2", "Goblin crate 5",
               "Brass cog")      # newsroom_grix.py's flat side-wall cogs: the vault door and the window take those spots


def tidy():
    gone = 0
    for o in list(bpy.data.objects):
        if o.name.startswith(DROP_PREFIX) and not o.get(TAG):
            bpy.data.objects.remove(o, do_unlink=True); gone += 1
    # the valves sat in the middle of the top pipe, right above Grix's head in his close-up: out to the pipe's ends
    moved = 0
    for o in bpy.data.objects:
        if o.name.startswith("Goblin valve") and o.parent is None and not o.get("gc_studio_moved"):
            o.location.x += 1.6 if o.matrix_world.translation.x > 0 else -1.6; o["gc_studio_moved"] = True; moved += 1
    # desk_life's coin press and balance stood on the floor in front of the desk, right in the room shots (the real-anchor
    # look run of Dec 22 showed the press big in the establishing shot's foreground): they become working pieces of the
    # cargo corners, the press beside the crates (screen left), the balance on the floor by the open coin chest (screen right).
    # Their animation is keyed on their own parts, so moving the root keeps it.
    for nm, M in (("Desk life coin press", T(-4.45, -1.55, 0, -.55)), ("Desk life coin balance", T(4.25, -1.45, 0, .45))):
        o = bpy.data.objects.get(nm)
        if o is not None and not o.get("gc_studio_moved"):
            sc = o.matrix_world.to_scale()
            o.matrix_world = M @ Matrix.Diagonal((*sc, 1)); o["gc_studio_moved"] = True; moved += 1
    return dict(removed=gone, moved=moved)


def palms(m):
    """Palm fronds from the ceiling corners, outside the arch (goblin_decor's builder, new place)."""
    import goblin_decor
    gm = goblin_decor.materials(); goblin_decor._made.clear()
    goblin_decor.palm_fronds(gm, (-4.9, 1.6, 7.6), -.15, 6, seed=3)
    goblin_decor.palm_fronds(gm, (4.9, 1.6, 7.6), math.pi + .15, 6, seed=8)
    for o in goblin_decor._made: o[TAG] = True; _made.append(o)


# ------------------------------------------------------------------ build
def apply(scene=None):
    """Build the studio; returns a short report. wow_look runs it inside its own guard (a failure never stops a show)."""
    if os.environ.get("GOLDCANDLE_GOBLIN_STUDIO", "1") == "0":
        return "off (GOLDCANDLE_GOBLIN_STUDIO=0)"
    import desk_life
    scene = scene or bpy.context.scene; arc = desk_life.desk_arc(scene); m = materials(); _made.clear(); rep = {}
    rep["tidy"] = tidy()
    if set_style() == "replica":
        import studio_replica
        m = dict(m, wall=studio_replica.replica_materials(m)["wall_iron"])
    shell(m)
    if set_style() == "replica":
        import studio_replica
        rep["replica"] = studio_replica.build(m, arc)
        if os.environ.get("GOLDCANDLE_STUDIO_LIGHTS", "1") != "0":
            rep["lights"] = studio_lights(side_wall_frame(1, studio_replica.WINDOW[0]))
        rep["objects"] = len(_made)
        print("GOBLIN STUDIO", rep, flush=True)
        return rep
    if set_style() == "arch":
        proscenium(m)
    else:
        header_beam(m); rep["clear wall"] = clear_wall()
    if set_style() == "floor":
        m = floor_materials(m)
        rep["seamless wall"] = seamless_wall(m); screen_frame(m); overhead_machinery(m)
        rep["display cases"] = display_cases(m)
        rep["windows"] = [tuple(round(v, 2) for v in arched_window(m, sx)) for sx in (-1, 1)]
        desk_emblem(m); round_platform(m, arc)
    else:
        rep["vault door"] = tuple(round(v, 2) for v in vault_door(m, -1))
    if set_style() == "arch":
        rep["harbour window"] = tuple(round(v, 2) for v in harbour_window(m, 1))
    elif set_style() == "clear":
        rep["seamless wall"] = seamless_wall(m); rep["side screens"] = side_screens(m)
        rep["harbour window"] = tuple(round(v, 2) for v in big_window(m, 1))
    if os.environ.get("GOLDCANDLE_STUDIO_LIGHTS", "1") != "0":
        rep["lights"] = studio_lights(side_wall_frame(1, backdrop_at()))
    on_air(m); floor_inlay(m, arc); palms(m)
    rep["wall lamps"] = wall_lamps(m)[1]
    # cargo: back corners beside the desk's wings, below the counter top, clear of the seats' sight lines
    cargo(m, T(-5.35, -.55, 0, .35), "crates", 1)
    cargo(m, T(-4.95, -2.35, 0, -.2), "barrels", 2)
    cargo(m, T(4.75, -.65, 0, -.45), "chest", 3)
    cargo(m, T(5.05, -2.45, 0, .3), "barrels", 4)
    rep["objects"] = len(_made)
    dg = bpy.context.evaluated_depsgraph_get()
    rep["faces"] = sum(len(o.evaluated_get(dg).data.polygons) for o in _made if o.type == "MESH")
    print("GOBLIN STUDIO", rep, flush=True)
    return rep
