"""Grix v11 (Claude, Dec 18): match ChatGPT's Grix character sheet on our 3D MPFB model.

Kevin (Dec 18): "dont change the vidison or project just adapt ours with to look more like the
pictures". The references are ChatGPT's character sheet and five expression portraits
(media/grix-concept/ in the handoff notes; project copies in chatgpt-2026-12-18/). This module adds,
all as original procedural geometry skinned to the existing MPFB rig (lip sync keeps working):

* hair: a swept-back black pompadour with grey sides (sculpted shell + fine strands) and bushy
  black brows (strands), instead of the bald head;
* round gold wire glasses (two rims, bridge, temple arms) instead of the monocle;
* coin earrings: a gold ring through each lobe with a hanging GoldCandle chart coin;
* teeth moved forward so the grin shows them, one gold tooth;
* five expression shape keys from the ARKit face units: Grix_Happy, Grix_Shocked, Grix_Smug,
  Grix_Angry, Grix_Laughing (Grix_Happy rests at 0.45, his default grin);
* purple three-piece suit details: gold trim on the jacket edges, a purple vest under the tie with
  gold buttons, a gold pocket square; bigger hands.
Nothing here uses game assets. Private R&D; nothing is published.
"""
import math
import bpy
import numpy as np
from mathutils import Vector

from grix_goblin import mixed, _weights, _landmark, _coords, _ring, _gold_material, _glass_material, _principled, _tint_textures

LOG = []
# Look-dev variants (GRIX_VARIANT, set by the workflow's parallel matrix); "a" is the default production pick.
import os
VARIANTS = {
    "a": dict(hair="short04"),  # Kevin picked slicked back (short04), Dec 18 8:33 AM
    "b": dict(hair="short04"),  # b-d: same hair, material strength tries (grix_materials.MAT)
    "c": dict(hair="short04"),
    "d": dict(hair="short04"),
}
for _v in VARIANTS.values():
    for _k, _d in dict(lens_cut=.86, coin_r=.020, coin_out=.016, brow_r=.0042, premade_brows=False, hair_lift=.005).items():
        _v.setdefault(_k, _d)
V = VARIANTS.get(os.environ.get("GRIX_VARIANT", "a"), VARIANTS["a"])


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    print("LOOK V11", s, flush=True)


# ---------------------------------------------------------------- helpers
def _polys(me):
    n = len(me.polygons)
    start = np.empty(n, np.int64); total = np.empty(n, np.int64)
    me.polygons.foreach_get("loop_start", start); me.polygons.foreach_get("loop_total", total)
    lv = np.empty(len(me.loops), np.int64); me.loops.foreach_get("vertex_index", lv)
    return [lv[s:s + t] for s, t in zip(start, total)]


def _normals(p, polys):
    vn = np.zeros_like(p)
    for f in polys:
        q = p[f]
        n = np.cross(q[1] - q[0], q[2] - q[0])
        if len(f) == 4: n = n + np.cross(q[2] - q[0], q[3] - q[0])
        vn[f] += n
    return vn / np.maximum(np.linalg.norm(vn, axis=1), 1e-12)[:, None]


def _skin_to(ob, rig, src=None, src_index=None, bone="head"):
    """Parent to the rig and skin either 100% to one bone or with a copy of a source vertex's weights."""
    ob.parent = rig; ob.matrix_parent_inverse = rig.matrix_world.inverted()
    idx = list(range(len(ob.data.vertices)))
    if src is not None and src_index is not None:
        names = {g.index: g.name for g in src.vertex_groups}
        for g in src.data.vertices[src_index].groups:
            if g.weight > 1e-4 and names[g.group] in rig.data.bones:
                vg = ob.vertex_groups.get(names[g.group]) or ob.vertex_groups.new(name=names[g.group])
                vg.add(idx, g.weight, "REPLACE")
    if not ob.vertex_groups:
        ob.vertex_groups.new(name=bone).add(idx, 1.0, "REPLACE")
    m = ob.modifiers.new("Armature", "ARMATURE"); m.object = rig
    ob["grix_accessory"] = True
    return ob


def _new_object(name, verts, faces, mats):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in verts], [], faces); me.update()
    for m in mats: me.materials.append(m)
    for f in me.polygons: f.use_smooth = True
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


def _tube(points, radius, sides=10):
    """A smooth tube along a polyline (Catmull-Rom resampled). Returns verts, faces."""
    P = [Vector(p) for p in points]
    if len(P) > 2:
        pts = []
        ext = [P[0] + (P[0] - P[1])] + P + [P[-1] + (P[-1] - P[-2])]
        for i in range(1, len(ext) - 2):
            p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
            for k in range(8):
                t = k / 8
                pts.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
        pts.append(P[-1]); P = pts
    verts, faces = [], []
    for i, c in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        a = d.orthogonal().normalized(); b = d.cross(a).normalized()
        for j in range(sides):
            u = 2 * math.pi * j / sides
            verts.append(c + (a * math.cos(u) + b * math.sin(u)) * radius)
    for i in range(len(P) - 1):
        for j in range(sides):
            j2 = (j + 1) % sides
            faces.append((i * sides + j, i * sides + j2, (i + 1) * sides + j2, (i + 1) * sides + j))
    # caps
    for end, rng in ((0, range(sides - 1, -1, -1)), (len(P) - 1, range(sides))):
        verts.append(P[end]); c = len(verts) - 1
        idx = [end * sides + j for j in rng]
        for j in range(sides):
            faces.append((c, idx[j], idx[(j + 1) % sides]))
    return verts, faces


def _disc(centre, normal, radius, thick, segs=48):
    """A closed coin: front face, back face, rim. Returns verts, faces, front-normal vector."""
    n = Vector(normal).normalized(); a = n.orthogonal().normalized(); b = n.cross(a).normalized()
    c = Vector(centre); verts = [c - n * thick / 2, c + n * thick / 2]
    for side in (-1, 1):
        for i in range(segs):
            u = 2 * math.pi * i / segs
            verts.append(c + n * side * thick / 2 + (a * math.cos(u) + b * math.sin(u)) * radius)
    faces = []
    for i in range(segs):
        i2 = (i + 1) % segs
        faces.append((1, 2 + segs + i2, 2 + segs + i))      # front (-n side is index 0..; +n side is ring 2)
        faces.append((0, 2 + i, 2 + i2))
        faces.append((2 + i, 2 + segs + i, 2 + segs + i2, 2 + i2))
    return verts, faces, a, b, n


def _box(centre, ax, ay, az, sx, sy, sz):
    c = Vector(centre); verts = []
    for dx in (-1, 1):
        for dy in (-1, 1):
            for dz in (-1, 1):
                verts.append(c + ax * dx * sx + ay * dy * sy + az * dz * sz)
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return verts, faces


def _merge(parts):
    V, F = [], []
    for v, f in parts:
        o = len(V); V += list(v); F += [tuple(i + o for i in face) for face in f]
    return V, F


# ---------------------------------------------------------------- landmarks
class Head:
    def __init__(self, base):
        self.base = base
        self.p = p = mixed(base)
        x, y, z = p.T
        self.top = float(z.max()); H = max(float(np.ptp(z)), 1e-6)
        self.head = z > self.top - .15 * H
        self.unit = float(np.clip(H / 1.75, .8, 1.2))
        self.eyes = {}
        for s in ("l", "r"):
            e = _landmark(base, s + "-eye-scale-incr", p, self.head)
            if e is not None: self.eyes[s] = np.array(e)
        ew = None
        for k in ("l-ear-shape-pointed", "r-ear-shape-pointed", "l-ear-scale-incr", "r-ear-scale-incr"):
            w = _weights(base, k)
            if w is not None: ew = w if ew is None else np.maximum(ew, w)
        self.ear_w = ew if ew is not None else np.zeros(len(p))
        self.ez = float(np.mean([e[2] for e in self.eyes.values()])) if self.eyes else self.top - .16
        self.ey = float(np.mean([e[1] for e in self.eyes.values()])) if self.eyes else float(np.percentile(y[self.head], 5))
        hz = self.head & (np.abs(z - self.ez) < .03)
        self.front = float(y[self.head].min()); self.back = float(y[self.head].max())
        self.skull_x = float(np.percentile(np.abs(x[hz & (self.ear_w < .02)]), 97)) if hz.any() else .075
        self.polys = _polys(base.data)
        self.n = _normals(p, self.polys)
        log("head top %.3f eye z %.3f front %.3f back %.3f skull x %.3f unit %.2f" % (self.top, self.ez, self.front, self.back, self.skull_x, self.unit))


# ---------------------------------------------------------------- hair
def _hair_material():
    m = bpy.data.materials.get("Grix hair") or bpy.data.materials.new("Grix hair")
    m.use_nodes = True; nt = m.node_tree
    for nd in list(nt.nodes):
        if nd.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"): nt.nodes.remove(nd)
    b = _principled(m)
    grey = nt.nodes.new("ShaderNodeAttribute"); grey.attribute_name = "grix_hair_grey"
    rest = nt.nodes.new("ShaderNodeAttribute"); rest.attribute_name = "grix_hair_rest"
    # Strands run front-to-back: stripes vary across x and wobble with y.
    wave = nt.nodes.new("ShaderNodeTexWave"); wave.wave_type = "BANDS"; wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 160.0; wave.inputs["Distortion"].default_value = 6.0; wave.inputs["Detail"].default_value = 3.0
    nt.links.new(rest.outputs["Vector"], wave.inputs["Vector"])
    black = nt.nodes.new("ShaderNodeValToRGB")
    black.color_ramp.elements[0].color = (.006, .004, .008, 1); black.color_ramp.elements[1].color = (.055, .030, .060, 1)
    nt.links.new(wave.outputs["Fac"], black.inputs["Fac"])
    silver = nt.nodes.new("ShaderNodeValToRGB")
    silver.color_ramp.elements[0].color = (.20, .20, .21, 1); silver.color_ramp.elements[1].color = (.55, .55, .56, 1)
    nt.links.new(wave.outputs["Fac"], silver.inputs["Fac"])
    gr = nt.nodes.new("ShaderNodeMapRange"); gr.inputs["From Min"].default_value = .25; gr.inputs["From Max"].default_value = .75
    nt.links.new(grey.outputs["Fac"], gr.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMixRGB")
    nt.links.new(gr.outputs["Result"], mix.inputs[0]); nt.links.new(black.outputs["Color"], mix.inputs[1]); nt.links.new(silver.outputs["Color"], mix.inputs[2])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = .38
    for k, v in (("Anisotropic", .75), ("Specular IOR Level", .45), ("Coat Weight", .15), ("Coat Roughness", .3), ("Metallic", 0.)):
        if k in b.inputs: b.inputs[k].default_value = v
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = .6; bump.inputs["Distance"].default_value = .002
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    m["grix_hair"] = True
    return m


def _strands(ob, group, count, length, normal, align, mat_name, children=8, clump=.35, rough=.0008, radius=.00035, kink=0.0):
    """Fine render-only strands on top of a surface (legacy particle hair, Cycles curves)."""
    if mat_name not in [s.material.name for s in ob.material_slots if s.material]:
        ob.data.materials.append(bpy.data.materials[mat_name])
    mod = ob.modifiers.new(f"Grix {group}", "PARTICLE_SYSTEM")
    ps = mod.particle_system; ps.vertex_group_density = group
    st = ps.settings; st.name = f"Grix {group}"
    st.type = "HAIR"; st.count = count; st.hair_length = length; st.use_advanced_hair = False  # advanced mode takes length from velocity (made metre-long spikes)
    st.emit_from = "FACE"; st.use_emit_random = True
    st.child_type = "INTERPOLATED"; st.rendered_child_count = children  # keep low: default 100 made renders 30x slower
    for prop in ("child_percent", "child_nbr", "child_display_percent"):  # renamed across Blender versions
        if hasattr(st, prop):
            try: setattr(st, prop, 2); break
            except Exception: pass
    st.clump_factor = clump; st.clump_shape = .2
    st.roughness_1 = rough; st.roughness_endpoint = rough * 2; st.roughness_end_shape = 1.0
    if kink:
        st.kink = "WAVE"; st.kink_amplitude = kink; st.kink_frequency = 2.0
    st.root_radius = 1.0; st.tip_radius = 0.0; st.radius_scale = radius
    st.material_slot = mat_name
    st.display_step = 3; st.render_step = 3
    ob.show_instancer_for_render = True; ob.show_instancer_for_viewport = True
    log("strands", group, "count", count, "len %.4f" % length)
    return ps


def add_hair(hd, rig):
    """Swept-back black pompadour with grey sides: a sculpted shell skinned like the scalp, plus strands."""
    base = hd.base; p = hd.p; x, y, z = p.T; u = hd.unit
    Ht = hd.top - hd.ez
    s = np.clip((y - hd.front) / max(hd.back - hd.front, 1e-6), 0, 1)        # 0 face .. 1 back of head
    ss = np.clip((s - .12) / .45, 0, 1); ss = ss * ss * (3 - 2 * ss)
    thr = hd.ez + Ht * (.50 - .95 * ss)                                          # high hairline in front, low at the nape
    side = np.abs(x) > hd.skull_x * .62
    temple_cut = side & (s < .42) & (z < hd.ez + Ht * .52)                     # keep the temples/face clear
    mask = hd.head & (z > thr) & (hd.ear_w < .015) & ~temple_cut & (z > hd.ez - Ht * .55)
    sel_f = [f for f in hd.polys if mask[f].all()]
    if len(sel_f) < 30:
        log("hair skipped: only", len(sel_f), "scalp faces"); return None
    verts = sorted(set(int(i) for f in sel_f for i in f)); index = {v: k for k, v in enumerate(verts)}
    P = p[verts]; N = hd.n[verts]
    X, Y, Z = P.T; S = s[verts]
    # Thickness: a tall quiff over the forehead, full crown, slimmer grey sides, thin at the nape.
    up = np.clip((Z - (hd.ez + Ht * .35)) / (Ht * .65), 0, 1)
    quiff = np.exp(-((S - .18) / .20) ** 2) * up * np.exp(-(X / (hd.skull_x * .75)) ** 2)
    crown = np.exp(-((S - .55) / .30) ** 2) * up
    sideness = np.clip((np.abs(X) - hd.skull_x * .45) / (hd.skull_x * .4), 0, 1)
    t = u * (.0045 + .026 * quiff + .010 * crown - .0015 * sideness)
    t = np.maximum(t, u * .0030)
    outer = P + N * t[:, None]
    outer[:, 2] += u * .010 * quiff                      # lift the quiff
    outer[:, 1] += u * (.012 * crown + .006 * quiff) * up  # sweep the mass back
    inner = P - N * (u * .0012)
    nv = len(verts)
    faces = [tuple(index[int(i)] for i in f) for f in sel_f]
    faces += [tuple(nv + index[int(i)] for i in reversed(f)) for f in sel_f]
    # Rim: boundary edges of the selected patch.
    count = {}
    for f in sel_f:
        for a, b in zip(f, np.roll(f, -1)):
            k = (min(a, b), max(a, b)); count[k] = count.get(k, 0) + 1
    border = 0
    for f in sel_f:
        for a, b in zip(f, np.roll(f, -1)):
            if count[(min(a, b), max(a, b))] == 1:
                ia, ib = index[int(a)], index[int(b)]
                faces.append((ib, ia, nv + ia, nv + ib)); border += 1
    V = np.vstack((outer, inner))
    hair = _new_object("Grix pompadour hair", V, faces, [_hair_material()])
    me = hair.data
    # Rest coordinates for the strand texture, and the grey-sides mask.
    rest = me.attributes.new("grix_hair_rest", "FLOAT_VECTOR", "POINT")
    rest.data.foreach_set("vector", ((V - np.array([0, hd.front, hd.ez])) / u).astype(np.float32).ravel())
    grey = np.clip((np.abs(V[:, 0]) - hd.skull_x * .55) / (hd.skull_x * .25), 0, 1) * np.clip((hd.ez + Ht * .62 - V[:, 2]) / (Ht * .20), 0, 1)
    ga = me.attributes.new("grix_hair_grey", "FLOAT", "POINT"); ga.data.foreach_set("value", grey.astype(np.float32))
    # Skin the shell exactly like the scalp vertices underneath.
    names = {g.index: g.name for g in base.vertex_groups}
    groups = {}
    for k, vi in enumerate(verts):
        for g in base.data.vertices[vi].groups:
            nm = names[g.group]
            if nm in rig.data.bones and g.weight > 1e-4:
                groups.setdefault(nm, []).append((k, g.weight))
    for nm, lst in groups.items():
        vg = hair.vertex_groups.new(name=nm)
        for k, w in lst:
            vg.add([k, nv + k], w, "REPLACE")
    hair.parent = rig; hair.matrix_parent_inverse = rig.matrix_world.inverted()
    am = hair.modifiers.new("Armature", "ARMATURE"); am.object = rig; am.use_deform_preserve_volume = True
    # Strands on the outer surface, combed back and up.
    fz = hair.vertex_groups.new(name="grix_hair_strands")
    fz.add(list(range(nv)), 1.0, "REPLACE")
    _strands(hair, "grix_hair_strands", 2600, u * .010, .35, (0, u * .030, u * .010), "Grix hair", children=6, clump=.55, rough=u * .0010, radius=u * .00045, kink=u * .0012)
    hair["grix_accessory"] = True
    log("hair shell", nv, "verts", len(sel_f), "faces", border, "rim edges; max thickness %.4f" % float(t.max()))
    return hair


def add_brows(hd, rig):
    """Bushy black brows: strands on the brow band of the face mesh (they ride the brow shape keys)."""
    base = hd.base; p = hd.p; x, y, z = p.T; u = hd.unit
    w = np.zeros(len(p))
    for e in hd.eyes.values():
        ex, ey, ez = e; sx = 1 if ex >= 0 else -1
        front = np.clip((ey + .012 * u - y) / (.023 * u), 0, 1) * hd.head
        uu = (x - ex) / (.036 * u)
        arch = ez + .028 * u + .005 * u * (1 - uu * uu) + .10 * sx * (x - ex)
        band = np.exp(-((z - arch) / (.0060 * u)) ** 2 - np.abs(uu) ** 4) * front
        w = np.maximum(w, band)
    w = np.where(w > .12, w, 0.)
    vg = base.vertex_groups.get("grix_brows") or base.vertex_groups.new(name="grix_brows")
    idx = np.nonzero(w)[0]
    for i in idx: vg.add([int(i)], float(w[i]), "REPLACE")
    if len(idx) < 10: log("brows skipped"); return None
    ps = _strands(base, "grix_brows", 1400, u * .011, .45, (0, 0, u * .009), "Grix hair", children=9, clump=.35, rough=u * .0018, radius=u * .00055)
    log("brows on", len(idx), "vertices")
    return ps


# ---------------------------------------------------------------- glasses and coin earrings
def _eye_depth(hd, e, r):
    x, y, z = hd.p.T; ex, ey, ez = e; sx = 1 if ex >= 0 else -1
    near = hd.head & (np.abs(x - ex) < r * 1.1) & (np.abs(z - (ez - .004 * hd.unit)) < r * 1.0) & (sx * (x - ex) > -r * .5)
    return float(np.percentile(y[near], 6)) if near.sum() > 8 else ey - .012


# Glasses look-dev (Dec 18, Kevin: "the glasses seemed buggy"). Own procedural frames replace the CC0
# toigo_round_glasses asset, whose human-sized frame was squashed onto the goblin face and read as thick
# doubled washers. Variants g1/g2 are glasses-only previews on top of the production pick "a".
GLASSES = dict(premade_glasses=False, glasses_r=.0150, glasses_wire=.00070, glasses_lens=False, glasses_clear=.0045)  # = g1, Kevin's pick (Dec 18)
for _v in VARIANTS.values():
    for _k, _d in GLASSES.items(): _v.setdefault(_k, _d)
VARIANTS.setdefault("g1", dict(VARIANTS["a"]))                                            # bigger, finer rims (the default)
VARIANTS.setdefault("g2", dict(VARIANTS["a"], glasses_r=.0135, glasses_wire=.00080))  # smaller rims, like ChatGPT's sheet
# Hair fit lines (side low/high, back low/high, in eye-to-crown spans; see _hair_fit). Kevin Dec 18 'grix hair clips':
# h1 = undercut (cards end at the ear root, silver crop below); h2 = fuller sides (cards to the jaw line, only
# the ears and collar cleared). Kevin Dec 18 2:11 PM picked the dark full sides (h3): "a" uses them.
for _v in VARIANTS.values(): _v.setdefault("hair_lines", (-2., -1.9, -.56, -.46))
VARIANTS.setdefault("h1", dict(VARIANTS["a"], hair_lines=(.08, .19, -.34, -.23)))
VARIANTS.setdefault("h2", dict(VARIANTS["a"], hair_lines=(-.30, -.20, -.52, -.42)))
# h3 = the run-78 hair Kevin saw (full sides), only cleared where it met the ears and the collar.
VARIANTS.setdefault("h3", dict(VARIANTS["a"], hair_lines=(-2., -1.9, -.56, -.46)))
# Ear spot tries (Dec 19): e1 paints the crop further up the ear root, e2 lets the hair come closer to the ear,
# e3 does both a little.
VARIANTS.setdefault("e1", dict(VARIANTS["a"], ear_paint=.034))
VARIANTS.setdefault("e2", dict(VARIANTS["a"], ear_clear=(.004, .010)))
VARIANTS.setdefault("e3", dict(VARIANTS["a"], ear_paint=.028, ear_clear=(.007, .011)))
VARIANTS.setdefault("e4", dict(VARIANTS["a"], ear_paint=.030, ear_soft=.014))
# Dec 19 overnight (Kevin approved the polish): e4 read best in the side and three-quarter stills (no jagged dark
# line across the ear root, no green notch), so the production look "a" uses it.
VARIANTS["a"].update(ear_paint=.030, ear_soft=.014)
V = VARIANTS.get(os.environ.get("GRIX_VARIANT", "a"), VARIANTS["a"])


def _clear_lens_material():
    """A barely-there lens: a faint gloss for the 'there is glass here' read, no refraction, eyes fully visible."""
    m = bpy.data.materials.get("Grix glasses lens") or bpy.data.materials.new("Grix glasses lens")
    m.use_nodes = True; b = _principled(m)
    b.inputs["Base Color"].default_value = (1, 1, 1, 1); b.inputs["Metallic"].default_value = 0.0
    b.inputs["Roughness"].default_value = .04
    if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.0
    b.inputs["Alpha"].default_value = .07
    try: m.blend_method = "BLEND"; m.show_transparent_back = False
    except Exception: pass
    try: m.surface_render_method = "BLENDED"
    except Exception: pass
    return m


def _surface_front(hd, px, pz, rad, mask=None):
    """Front-most face depth (smallest y) near an (x, z) spot, or None."""
    x, y, z = hd.p.T
    sel = hd.head & (np.hypot(x - px, z - pz) < rad)
    if mask is not None: sel &= mask
    return float(y[sel].min()) if sel.sum() >= 3 else None


def add_glasses(hd, rig):
    """Round thin gold wire glasses, one rigid piece on the head bone (expressions and lip sync can't bend them).

    Fitted to Grix's own face: each rim is centred on the eye in a plane just in front of the brow, cheek
    and nose skin under it; the bridge arches over the nose and rests on it; the temple arms run along the
    side of the head to where the ear meets it and tuck down behind the ear root.
    """
    if len(hd.eyes) < 2: log("glasses skipped"); return []
    u = hd.unit; gold = _gold_material(); mw = hd.base.matrix_world
    x, y, z = hd.p.T
    wire = V["glasses_wire"] * u; clear = V["glasses_clear"] * u
    ez = hd.ez
    # Nose ridge between the eyes, and its half-width at eye height.
    ridge = hd.head & (np.abs(x) < .004 * u) & (np.abs(z - ez) < .010 * u)
    nose_y = float(np.percentile(y[ridge], 2)) if ridge.sum() >= 3 else hd.ey - .015 * u
    band = hd.head & (np.abs(z - ez) < .004 * u) & (y < nose_y + .007 * u)
    nose_hw = float(np.percentile(np.abs(x[band]), 95)) if band.sum() >= 3 else .008 * u
    # The goblin nose (scaled 2.3x) flares forward below the eyes: find it from its own target weights so the
    # lens plane fits the brow/eye/cheek skin and the bridge alone rests on the nose.
    nw = np.zeros(len(x))
    for k in ("nose-scale-depth-incr", "nose-scale-horiz-incr", "nose-scale-vert-incr"):
        w = _weights(hd.base, k)
        if w is not None: nw = np.maximum(nw, w)
    nose = (nw > .08) & hd.head
    parts = []; rims = {}
    for s, e in sorted(hd.eyes.items()):
        ex, ey, eze = e; sx = 1 if ex >= 0 else -1
        r = V["glasses_r"] * u
        r = float(np.clip(min(r, abs(ex) - nose_hw * .55), .011 * u, r))
        cx = ex + sx * .0015 * u; cz = eze + .0010 * u
        n = Vector((.12 * sx, -1.0, 0.0)).normalized()   # faces the viewer, wrapped a little with the face
        up = (Vector((0, 0, 1)) - n * n.z).normalized(); side = up.cross(n).normalized()
        if side.x * sx < 0: side = -side                 # side points outward (away from the nose)
        # Plane depth from the brow, eye and cheek skin under the rim (not the big nose, which the bridge
        # rests on): that skin stays `clear` behind the lens plane.
        for it in range(10):
            foot = hd.head & (np.hypot(x - cx, z - cz) < r * 1.12) & (sx * x > nose_hw) & ~nose
            if foot.sum() >= 8:
                dots = hd.p[foot] @ np.array(n); top = float(np.max(dots))
                if it == 0: log("glasses %s plane set by skin at (%.4f %.4f %.4f)" % ((s,) + tuple(hd.p[foot][int(np.argmax(dots))])))
            else:
                top = float(np.array(n) @ np.array((cx, ey - .004 * u, cz)))
            cy = (top + clear + wire - cx * n.x) / n.y
            c = Vector((cx, cy, cz))
            # The goblin nose bulges forward under the inner rim: shrink/lift the rim until no rim point is inside it.
            bad = 0
            for i in range(32):
                t = 2 * math.pi * i / 32; q = c + (side * math.cos(t) + up * math.sin(t)) * r
                f = _surface_front(hd, q.x, q.z, .0025 * u)
                if f is not None and q.y + wire > f - .0008 * u: bad += 1
            if not bad: break
            # first slide the rim outward off the nose flank, then lift it, then make it smaller
            if it < 4: cx += sx * .0010 * u
            elif it < 7: cz += .0010 * u
            else: r *= .95
        log("glasses rim %s fit after %d steps, rim points in skin %d" % (s, it, bad))
        c = Vector((cx, cy, cz))
        rims[sx] = (c, r, n, up, side)
        # Torus rim.
        nU, nV = 64, 10; V0 = []; F0 = []
        for i in range(nU):
            t = 2 * math.pi * i / nU; d = side * math.cos(t) + up * math.sin(t)
            for j in range(nV):
                w = 2 * math.pi * j / nV
                V0.append(c + d * (r + wire * math.cos(w)) + n * (wire * math.sin(w)))
        for i in range(nU):
            for j in range(nV):
                i2 = (i + 1) % nU; j2 = (j + 1) % nV
                F0.append((i * nV + j, i2 * nV + j, i2 * nV + j2, i * nV + j2))
        parts.append((V0, F0, 0))
        if V["glasses_lens"]:
            L0 = [c + n * (wire * .2)] + [c + n * (wire * .2) + (side * math.cos(2 * math.pi * i / nU) + up * math.sin(2 * math.pi * i / nU)) * r for i in range(nU)]
            parts.append((L0, [(0, 1 + i, 1 + (i + 1) % nU) for i in range(nU)], 1))
        log("glasses rim %s centre (%.4f %.4f %.4f) r %.4f eye (%.4f %.4f %.4f) depth ahead of eye %.4f" % (s, cx, cy, cz, r, ex, ey, eze, ey - cy))

    def rp(sx, ang):
        c, r, n, up, side = rims[sx]
        return c + (side * math.cos(ang) + up * math.sin(ang)) * r

    # Bridge: Grix's nose juts out right below eye level and there is a deep notch above it, so the bridge
    # runs nearly straight between the inner rims at the lens plane and rests where the nose's top slope
    # comes up to that plane (instead of arching out to the nose ridge, which floated in profile views).
    a_in = math.radians(180 - 22)
    pL, pR = rp(1, a_in), rp(-1, a_in)
    plane_y = (pL.y + pR.y) / 2
    mid_sel = hd.head & (np.abs(x) < .003 * u)
    bz = None
    for zz in np.arange(ez - .006 * u, ez + .016 * u, .0005 * u):
        row = mid_sel & (np.abs(z - zz) < .0008 * u)
        if row.sum() >= 1 and float(y[row].min()) >= plane_y + wire:   # skin is behind the bridge from here up
            bz = float(zz); break
    if bz is None: bz = (pL.z + pR.z) / 2
    bz = max(bz, (pL.z + pR.z) / 2 - .002 * u)
    by = plane_y
    mid = Vector((0, by, bz))
    bridge = []
    for t in map(float, np.linspace(0, 1, 9)):
        # quadratic arch L -> mid -> R, then keep it on or just in front of the skin
        q = (1 - t) ** 2 * pR + 2 * (1 - t) * t * (mid * 2 - (pL + pR) / 2) + t ** 2 * pL
        f = _surface_front(hd, q.x, q.z, .0009 * u)
        if f is not None and q.y > f - wire: q = Vector((q.x, f - wire, q.z))
        bridge.append(q)
    bv, bf = _tube(bridge, wire, 10); parts.append((bv, bf, 0))
    log("glasses bridge at y %.4f z %.4f (eye z %.4f, inner rims z %.4f, nose half-width %.4f)" % (by, bz, ez, (pL.z + pR.z) / 2, nose_hw))

    # Temple arms: outer rim -> hinge -> along the head side -> over the ear root -> down behind it.
    for sx in (1, -1):
        c, r, n, up, side = rims[sx]
        p0 = rp(sx, math.radians(12))
        ear = (hd.ear_w > .25) & hd.head & (np.sign(x) == sx) & (np.abs(z - ez) < .035 * u)
        if ear.sum() >= 5:
            ax = np.abs(x[ear]); root = ear.copy(); root[ear] = ax <= np.percentile(ax, 12)
            rpnt = hd.p[root].mean(0)
            ey_root = float(rpnt[1]); ez_root = float(hd.p[root][:, 2].max())
        else:
            ey_root = hd.ey + .075 * u; ez_root = ez + .004 * u
        arm_z = min(p0.z + .001 * u, ez_root)
        hinge = Vector((p0.x + sx * .0025 * u, p0.y + .0045 * u, p0.z))

        def width(yy, zz):
            """Half-width of skull, temple and cheek at this depth/height (the sideways ear flap excluded)."""
            sel = hd.head & (np.sign(x) == sx) & (np.abs(y - yy) < .006 * u) & (np.abs(z - zz) < .008 * u) \
                & ((hd.ear_w < .15) | (np.abs(x) < hd.skull_x + .012 * u))
            return float(np.abs(x[sel]).max()) if sel.any() else hd.skull_x

        # Straight temple: it only ever widens going back (never dips into the head), clear of the skin,
        # then a short earpiece bends down and tucks in behind where the ear meets the head.
        pts = [p0, hinge]; wmax = abs(hinge.x)
        for t in map(float, np.linspace(.12, 1.0, 9)):
            yy = hinge.y + t * (ey_root - hinge.y); zz = hinge.z + t * (arm_z - hinge.z)
            wmax = max(wmax, width(yy, zz) + wire * 2.5)
            pts.append(Vector((sx * wmax, yy, zz)))
        tip = Vector((sx * (min(wmax, width(ey_root, arm_z)) - .0020 * u), ey_root + .011 * u, arm_z - .011 * u))
        pts.append(tip)
        av, af = _tube(pts, wire * .95, 8); parts.append((av, af, 0))
        log("glasses arm path", " ".join("(%.3f %.3f %.3f)" % tuple(q) for q in pts))
        log("glasses arm %s to ear root y %.4f z %.4f (arm z %.4f)" % ("L" if sx > 0 else "R", ey_root, ez_root, arm_z))

    # One object, two materials (gold wire, optional lens), 100% on the head bone.
    VV, FF, MI = [], [], []
    for pv, pf, mi in parts:
        o = len(VV); VV += [mw @ Vector(v) for v in pv]; FF += [tuple(i + o for i in f) for f in pf]; MI += [mi] * len(pf)
    mats = [gold] + ([_clear_lens_material()] if V["glasses_lens"] else [])
    ob = _new_object("Grix gold glasses", VV, FF, mats)
    for f, mi in zip(ob.data.polygons, MI): f.material_index = mi
    _skin_to(ob, rig, bone="head")
    log("glasses", ob.name, "verts", len(VV), "wire %.5f lens %s" % (wire, V["glasses_lens"]))
    return [ob]


def _coin_material():
    m = bpy.data.materials.get("Grix gold coin") or bpy.data.materials.new("Grix gold coin")
    m.use_nodes = True; b = _principled(m)
    b.inputs["Base Color"].default_value = (.90, .52, .10, 1); b.inputs["Metallic"].default_value = 1.0  # v11: rich gold
    b.inputs["Roughness"].default_value = .28
    return m


def add_coin_earrings(hd, rig):
    """Small gold earrings (Dec 18, Kevin: the big coins looked buggy): a thin hoop through the lower
    rim of each long ear, a little bail, and a small GoldCandle chart coin hanging from it, facing
    forward. Placed out along the ear (not at the jaw) and checked for clearance from the neck."""
    u = hd.unit; gold = _gold_material(); coin = _coin_material(); mw = hd.base.matrix_world
    x, y, z = hd.p.T; made = []
    RR, RT = .0058 * u, .0011 * u        # hoop radius, wire thickness
    BR, BT = .0019 * u, .0008 * u        # bail radius, wire thickness
    R, TH = .0105 * u, .0024 * u         # coin radius, thickness
    body = hd.head & (hd.ear_w < .02)
    for sx in (1, -1):
        ear = (hd.ear_w > .04) & hd.head & (np.sign(x) == sx)
        if ear.sum() < 20: continue
        ax = np.abs(x); tip = float(ax[ear].max()); s0 = hd.skull_x
        frac = (ax - s0) / max(tip - s0, 1e-6)
        pick = None
        for f0 in (.18, .26, .34, .42, .50):
            band = ear & (frac > f0) & (frac < f0 + .12)
            if band.sum() < 3: continue
            lobe = hd.p[band][np.argmin(z[band])]
            ring_c = Vector((lobe[0], lobe[1], lobe[2] - RR * .35))
            bail_c = ring_c + Vector((0, 0, -RR))
            cc = bail_c + Vector((0, 0, -(BR * .7 + R)))
            # Clearance: nothing of the head/neck within the coin's reach (x span ~R) at its height.
            near = body & (np.abs(z - cc.z) < R * 1.3) & (np.abs(y - cc.y) < R * 2.5)
            neck_x = float(np.abs(x[near]).max()) if near.any() else 0.0
            pick = (lobe, ring_c, bail_c, cc, neck_x, f0)
            if abs(cc.x) - R * .97 > neck_x + .004 * u: break
        if pick is None: continue
        lobe, ring_c, bail_c, cc, neck_x, f0 = pick
        log("earring %s lobe (%.3f %.3f %.3f) band %.2f coin x %.3f neck x %.3f" % ("L" if sx > 0 else "R", lobe[0], lobe[1], lobe[2], f0, abs(cc.x), neck_x))
        tag = 'L' if sx > 0 else 'R'
        # Hoop through the ear rim: plane holds the vertical and the ear's forward-facing normal.
        hoop_n = Vector((sx, -.45, 0)).normalized()
        made.append(_ring(f"Grix coin earring ring {tag}", mw @ ring_c, RR, RT, mw.to_3x3() @ hoop_n, gold, rig))
        # Coin faces forward and a little outward; the bail sits in the coin's plane, linked through the hoop.
        nrm = Vector((.25 * sx, -1, 0)).normalized()
        made.append(_ring(f"Grix coin earring bail {tag}", mw @ bail_c, BR, BT, mw.to_3x3() @ nrm, gold, rig))
        dv, df, a, b, n = _disc(cc, nrm, R, TH)
        parts = [(dv, df)]
        face_dir = n if n.y < 0 else -n
        front = cc + face_dir * (TH * .5)
        up = Vector((0, 0, 1)); side = face_dir.cross(up).normalized(); up = side.cross(face_dir).normalized() * -1
        if up.z < 0: up = -up
        k = R / (.020 * u)  # chart emboss was drawn for a .020 coin
        for i, h in enumerate((.35, .55, .80)):
            bc = front + side * ((i - 1) * .0090 * u * k) + up * ((-.0094 + h * .0103) * u * k) + face_dir * (.0004 * u)
            parts.append(_box(bc, side, up, face_dir, .0030 * u * k, h * .0103 * u * k, .0005 * u))
        arrow_c = front + side * (.0005 * u * k) + up * (.0117 * u * k) + face_dir * (.0004 * u)
        diag = (side + up * .55).normalized(); perp = face_dir.cross(diag).normalized()
        parts.append(_box(arrow_c, diag, perp, face_dir, .0117 * u * k, .0012 * u * k, .0004 * u))
        CV, CF = _merge(parts)
        made.append(_skin_to(_new_object(f"Grix GoldCandle coin earring {tag}", [mw @ v for v in CV], CF, [coin]), rig))
    log("coin earrings", [o.name for o in made])
    return made


# ---------------------------------------------------------------- teeth and expressions
def fix_teeth(hd):
    """Bring the teeth forward to the parted lips and gild one upper tooth (his left)."""
    teeth = next((o for o in bpy.data.objects if o.type == "MESH" and any(s.material and "teeth" in s.material.name.lower() for s in o.material_slots)), None)
    if teeth is None: log("teeth: none found"); return None
    me = teeth.data; n = len(me.vertices)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    c = co.mean(0); u = hd.unit
    co = c + (co - c) * np.array([1.12, 1.0, 1.10])
    co[:, 1] -= .0042 * u
    if me.shape_keys:
        for kb in me.shape_keys.key_blocks:
            k = np.empty(n * 3); kb.data.foreach_get("co", k); k = k.reshape(-1, 3)
            k = c + (k - c) * np.array([1.12, 1.0, 1.10]); k[:, 1] -= .0042 * u
            kb.data.foreach_set("co", k.ravel())
    else:
        me.vertices.foreach_set("co", co.ravel())
    me.update()
    # Gold tooth: an upper, front, slightly-left tooth.
    gold = _gold_material()
    if gold.name not in [m.name for m in me.materials if m]: me.materials.append(gold)
    gi = [i for i, m in enumerate(me.materials) if m and m.name == gold.name][0]
    xs, ys, zs = co.T
    xr = np.ptp(xs) / 2; zmid = np.median(zs); yfront = np.percentile(ys, 50)  # audit: wider, so the gold tooth shows
    count = 0
    for f in me.polygons:
        fc = co[list(f.vertices)].mean(0)
        if (fc[0] - c[0]) > .10 * xr and (fc[0] - c[0]) < .36 * xr and fc[2] > zmid - .04 * np.ptp(zs) and fc[1] < yfront:
            f.material_index = gi; count += 1
    log("teeth moved forward %.4f, scaled; gold tooth faces %d" % (.0042 * u, count))
    return teeth


EXPRESSIONS = {
    "Grix_Happy": {"mouthSmileLeft": .9, "mouthSmileRight": .9, "cheekSquintLeft": .45, "cheekSquintRight": .45,
                   "mouthUpperUpLeft": .85, "mouthUpperUpRight": .85, "mouthLowerDownLeft": .55, "mouthLowerDownRight": .55, "jawOpen": .08,
                   "eyeSquintLeft": .25, "eyeSquintRight": .25, "browOuterUpLeft": .2, "browOuterUpRight": .2, "mouthStretchLeft": .2, "mouthStretchRight": .2},
    "Grix_Shocked": {"jawOpen": .80, "eyeWideLeft": 1., "eyeWideRight": 1., "browInnerUp": 1., "browOuterUpLeft": .85, "browOuterUpRight": .85,
                     "mouthFunnel": .25, "mouthUpperUpLeft": .35, "mouthUpperUpRight": .35, "mouthLowerDownLeft": .4, "mouthLowerDownRight": .4},
    "Grix_Smug": {"mouthSmileLeft": .85, "mouthSmileRight": .20, "cheekSquintLeft": .5, "browDownRight": .55, "browOuterUpLeft": .65,
                  "eyeSquintLeft": .45, "eyeSquintRight": .35, "eyeBlinkLeft": .15, "eyeBlinkRight": .15, "mouthUpperUpLeft": .35, "mouthPressLeft": .2},
    # Audit (Dec 18): the old mix (upper lip up + stretch) read as a grin. A scowl: brows hard down, frown, pressed lips.
    "Grix_Angry": {"browDownLeft": 1., "browDownRight": 1., "noseSneerLeft": .9, "noseSneerRight": .9, "mouthFrownLeft": 1., "mouthFrownRight": 1.,
                   "mouthPressLeft": .6, "mouthPressRight": .6, "mouthRollLower": .3, "mouthShrugUpper": .4, "mouthUpperUpLeft": .15, "mouthUpperUpRight": .15,
                   "eyeSquintLeft": .55, "eyeSquintRight": .55, "cheekSquintLeft": .3, "cheekSquintRight": .3, "jawOpen": .03},
    "Grix_Laughing": {"jawOpen": .55, "mouthSmileLeft": 1., "mouthSmileRight": 1., "cheekSquintLeft": .85, "cheekSquintRight": .85,
                      "eyeSquintLeft": .85, "eyeSquintRight": .85, "eyeBlinkLeft": .35, "eyeBlinkRight": .35, "mouthUpperUpLeft": .5,
                      "mouthUpperUpRight": .5, "mouthLowerDownLeft": .45, "mouthLowerDownRight": .45, "browInnerUp": .35},
}
REST_EXPRESSION = ("Grix_Happy", .85)  # v11b: wide toothy grin at rest, like the sheet


def add_expressions(base):
    me = base.data; keys = me.shape_keys.key_blocks
    basis = _coords(me, keys[0].name); made = []
    for name, mix in EXPRESSIONS.items():
        delta = np.zeros_like(basis); missing = []
        for k, w in mix.items():
            if k not in keys: missing.append(k); continue
            delta += w * (_coords(me, k) - _coords(me, keys[k].relative_key.name))
        if name in keys: base.shape_key_remove(keys[name])
        kb = base.shape_key_add(name=name, from_mix=False)
        kb.data.foreach_set("co", (basis + delta).ravel()); kb.value = 0.0; kb.slider_max = 1.0
        made.append(name)
        log("expression", name, "keys", len(mix) - len(missing), "missing", missing)
    keys[REST_EXPRESSION[0]].value = REST_EXPRESSION[1]
    base["grix_rest_expression"] = "%s=%.2f" % REST_EXPRESSION
    return made


# ---------------------------------------------------------------- suit details
def _suit_object():
    return next((o for o in bpy.data.objects if o.type == "MESH" and any(s.material and ("suit" in s.material.name.lower() or "jacket" in s.material.name.lower()) for s in o.material_slots)), None)


def _atlas(mat):
    for nd in mat.node_tree.nodes if mat and mat.use_nodes else []:
        if nd.type == "TEX_IMAGE" and nd.image and not any(k in nd.image.name.lower() for k in ("normal", "bump", "_nm", "rough", "spec", "disp")):
            return nd.image
    return None


def suit_details(hd, rig):
    """Gold trim on the jacket edges, a purple vest (lower shirt and tie), gold buttons, a gold pocket square."""
    ob = _suit_object()
    if ob is None: log("suit details skipped: no suit"); return None
    me = ob.data; n = len(me.vertices); u = hd.unit
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    mat = ob.material_slots[0].material; img = _atlas(mat)
    cls = np.zeros(n, np.int8)  # 0 cloth, 1 shirt, 2 tie
    if img is not None and me.uv_layers.active is not None:
        w, h = img.size; px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(h, w, 4)
        uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
        lv = np.empty(len(me.loops), np.int64); me.loops.foreach_get("vertex_index", lv)
        ix = np.clip((uv[:, 0] % 1.0) * (w - 1), 0, w - 1).astype(int); iy = np.clip((uv[:, 1] % 1.0) * (h - 1), 0, h - 1).astype(int)
        rgb = px[iy, ix, :3]; lum = rgb @ np.array([.2126, .7152, .0722], np.float32)
        lc = np.where(lum > .55, 1, np.where(rgb[:, 0] - rgb[:, 2] > .08, 2, 0))
        votes = np.zeros((n, 3)); np.add.at(votes, (lv, lc), 1); cls = votes.argmax(1).astype(np.int8)
    shirt = cls == 1; tie = cls == 2; cloth = cls == 0
    log("suit classes cloth %d shirt %d tie %d" % (cloth.sum(), shirt.sum(), tie.sum()))
    # Vest: shirt below the collar, and the lower part of the tie, become purple waistcoat cloth.
    vest = np.zeros(n)
    if tie.any():
        tz = co[tie, 2]; t_top, t_bot = tz.max(), tz.min()
        tie_cut = t_top - .42 * (t_top - t_bot)
        collar = (co[shirt, 2].max() if shirt.any() else t_top) - .030 * u
        # Audit: white shirt shows in a V above the vest (was all purple up to the collar), like ChatGPT's sheet.
        vest[(tie & (co[:, 2] < tie_cut)) | (shirt & (co[:, 2] < tie_cut + .010 * u))] = 1.0
        vest_cut = tie_cut + .004 * u
    else:
        tie_cut = collar = vest_cut = None
    # Gold trim: cloth vertices on (or one edge from) open garment edges.
    ed = np.empty(len(me.edges) * 2, np.int64); me.edges.foreach_get("vertices", ed); ed = ed.reshape(-1, 2)
    polys = _polys(me); cnt = {}
    for f in polys:
        for a, b in zip(f, np.roll(f, -1)):
            k = (min(a, b), max(a, b)); cnt[k] = cnt.get(k, 0) + 1
    edge_v = np.zeros(n, bool)
    for (a, b), c in cnt.items():
        if c == 1: edge_v[a] = edge_v[b] = True
    near = edge_v.copy()
    near[ed[edge_v[ed[:, 0]], 1]] = True; near[ed[edge_v[ed[:, 1]], 0]] = True
    near2 = near.copy(); near2[ed[near[ed[:, 0]], 1]] = True; near2[ed[near[ed[:, 1]], 0]] = True
    trim = (edge_v * 1.0 + (near & ~edge_v) * .85 + (near2 & ~near) * .50) * cloth  # audit: bolder piping
    # Audit 2: the vest edge across the tie follows a straight height cut in the shader (rest z, interpolated
    # linearly), not the per-vertex vest flag, which left a ragged, dripping edge on the tie.
    zone = ((tie | shirt) * 1.0).astype(np.float32)
    for name, vals in (("grix_vest", vest), ("grix_trim", trim), ("grix_vestzone", zone), ("grix_restz", co[:, 2].astype(np.float32))):
        at = me.attributes.get(name) or me.attributes.new(name, "FLOAT", "POINT")
        at.data.foreach_set("value", vals.astype(np.float32))
    log("suit vest verts %d, trim verts %d (open edges %d)" % (int((vest > 0).sum()), int((trim > 0).sum()), int(edge_v.sum())))
    # Shader: insert after the wardrobe palette node (purple, gold, cream are set there).
    nt = mat.node_tree; b = _principled(mat)
    src = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].is_linked else None
    if src is not None:
        va = nt.nodes.new("ShaderNodeAttribute"); va.attribute_name = "grix_vest"
        ta = nt.nodes.new("ShaderNodeAttribute"); ta.attribute_name = "grix_trim"
        tr = nt.nodes.new("ShaderNodeMapRange"); tr.inputs["From Min"].default_value = .30; tr.inputs["From Max"].default_value = .55
        nt.links.new(ta.outputs["Fac"], tr.inputs["Value"])
        vm = nt.nodes.new("ShaderNodeMixRGB"); vm.name = vm.label = "Grix purple vest"
        vc = nt.nodes.new("ShaderNodeMapRange"); vc.inputs["From Min"].default_value = .45; vc.inputs["From Max"].default_value = .55  # audit: crisp vest edge
        if vest_cut is not None:
            za = nt.nodes.new("ShaderNodeAttribute"); za.attribute_name = "grix_vestzone"
            zr = nt.nodes.new("ShaderNodeAttribute"); zr.attribute_name = "grix_restz"
            below = nt.nodes.new("ShaderNodeMath"); below.operation = "LESS_THAN"; below.inputs[1].default_value = float(vest_cut)
            nt.links.new(zr.outputs["Fac"], below.inputs[0])
            zm = nt.nodes.new("ShaderNodeMath"); zm.operation = "MULTIPLY"
            nt.links.new(za.outputs["Fac"], vc.inputs["Value"]); nt.links.new(vc.outputs["Result"], zm.inputs[0]); nt.links.new(below.outputs[0], zm.inputs[1])
            nt.links.new(zm.outputs[0], vm.inputs[0])
        else:
            nt.links.new(va.outputs["Fac"], vc.inputs["Value"]); nt.links.new(vc.outputs["Result"], vm.inputs[0])
        nt.links.new(src, vm.inputs[1]); vm.inputs[2].default_value = (.070, .010, .090, 1)
        gm = nt.nodes.new("ShaderNodeMixRGB"); gm.name = gm.label = "Grix gold trim"
        nt.links.new(tr.outputs["Result"], gm.inputs[0]); nt.links.new(vm.outputs["Color"], gm.inputs[1]); gm.inputs[2].default_value = (.80, .52, .12, 1)
        nt.links.new(gm.outputs["Color"], b.inputs["Base Color"])
        for k in ("Metallic",):
            for l in list(b.inputs[k].links): nt.links.remove(l)
            mm = nt.nodes.new("ShaderNodeMath"); mm.operation = "MULTIPLY"; mm.inputs[1].default_value = .85
            nt.links.new(tr.outputs["Result"], mm.inputs[0]); nt.links.new(mm.outputs[0], b.inputs[k])
    made = []
    gold = _gold_material(); coin = _coin_material()
    # Buttons down the vest centre, below the tie.
    if tie_cut is not None:
        centre = np.abs(co[:, 0]) < .010 * u
        for k in range(3):
            zb = tie_cut - (.022 + .030 * k) * u
            band = centre & (np.abs(co[:, 2] - zb) < .008 * u)
            if band.sum() < 2: continue
            i = int(np.nonzero(band)[0][np.argmin(co[band, 1])])
            c = Vector((0, co[i, 1] - .0022 * u, zb))
            v, f, *_ = _disc(c, (0, -1, 0), .0042 * u, .0022 * u, 24)
            made.append(_skin_to(_new_object(f"Grix vest button {k+1}", [ob.matrix_world @ q for q in map(Vector, v)], f, [coin]), rig, ob, i))
    # Gold pocket square on his left chest (+x).
    if collar is not None:
        zc = collar - .085 * u; xc = .072 * u
        band = (np.abs(co[:, 0] - xc) < .012 * u) & (np.abs(co[:, 2] - zc) < .012 * u) & cloth
        if band.sum() >= 2:
            i = int(np.nonzero(band)[0][np.argmin(co[band, 1])])
            yb = co[i, 1] - .0015 * u
            peaks = [(-.016, .0), (-.009, .016), (-.002, .006), (.004, .019), (.010, .007), (.016, .0)]
            peaks = [(dx * 1.6, dz * 1.6) for dx, dz in peaks]  # audit: bigger, readable pocket square
            V = [(xc + dx * u, yb, zc + dz * u) for dx, dz in peaks] + [(xc + dx * u, yb + .0018 * u, zc + dz * u) for dx, dz in peaks]
            V += [(xc, yb, zc - .002 * u), (xc, yb + .0018 * u, zc - .002 * u)]
            c0, c1 = 12, 13; F = []
            for j in range(5):
                F.append((c0, j, j + 1)); F.append((c1, 6 + j + 1, 6 + j)); F.append((j, 6 + j, 6 + j + 1, j + 1))
            made.append(_skin_to(_new_object("Grix gold pocket square", [ob.matrix_world @ Vector(q) for q in V], F, [gold]), rig, ob, i))
    log("suit extras", [o.name for o in made])
    return made


def big_hands(rig, scale=1.22):
    done = []
    for side in ("L", "R"):
        pb = rig.pose.bones.get(f"wrist.{side}")
        if pb: pb.scale = (scale,) * 3; done.append(pb.name)
    log("hands scaled", scale, done)
    return done


# ---------------------------------------------------------------- entry

def _grey_sides(m, b):
    """ChatGPT's Grix: swept-back black hair going grey low on the sides and back (undeformed coords, so it holds still)."""
    nt = m.node_tree; sock = b.inputs["Base Color"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.clamp = True
    mr.inputs["From Min"].default_value = .26; mr.inputs["From Max"].default_value = .44  # hair fit: the lowest cards silver into the crop
    mr.inputs["To Min"].default_value = 1.0; mr.inputs["To Max"].default_value = 0.0
    mix = nt.nodes.new("ShaderNodeMixRGB"); mix.blend_type = "MIX"
    nt.links.new(tc.outputs["Generated"], sep.inputs[0]); nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], mix.inputs["Fac"])
    if sock.links: nt.links.new(sock.links[0].from_socket, mix.inputs["Color1"])
    else: mix.inputs["Color1"].default_value = sock.default_value
    mix.inputs["Color2"].default_value = (.56, .56, .60, 1)  # audit: clean silver temples like the sheet, not grey patches
    nt.links.new(mix.outputs["Color"], sock)


def _tight_alpha(m, b):
    """Audit: faint card fringes caught the key light as white specks on the crown. Sharpen the strand alpha."""
    sock = b.inputs.get("Alpha")
    if sock is None or not sock.links: return
    nt = m.node_tree; src = sock.links[0].from_socket
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.clamp = True
    mr.inputs["From Min"].default_value = .35; mr.inputs["From Max"].default_value = .65
    nt.links.new(src, mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], sock)


def _scalp_shadow(hd, obs):
    """Audit: skin showed through gaps between hair cards (a yellow-grey patch above the ear in 3/4).
    Mark the skin that has hair right above it (along its normal) as 'grix_scalp'; the skin shader
    paints it hair-dark, so gaps read as dense hair instead of scalp."""
    from mathutils import kdtree
    base = hd.base; inv = base.matrix_world.inverted()
    pts = []
    for o in obs:
        M = inv @ o.matrix_world
        pts += [M @ v.co for v in o.data.vertices]
    if not pts: return
    kd = kdtree.KDTree(len(pts))
    for i, q in enumerate(pts): kd.insert(q, i)
    kd.balance()
    R = .045 * hd.unit; val = np.zeros(len(hd.p))
    for i in np.nonzero(hd.head & (hd.ear_w < .05))[0]:
        p = Vector(hd.p[i]); n = Vector(hd.n[i])
        best = 0.
        for q, _, d in kd.find_range(p, R):
            if d < 1e-6: continue
            c = (q - p).dot(n) / d
            if c > .75: best = max(best, min(1., (R - d) / (.4 * R)) * min(1., (c - .75) / .15))
        val[i] = best
    me = base.data
    at = me.attributes.get("grix_scalp") or me.attributes.new("grix_scalp", "FLOAT", "POINT")
    at.data.foreach_set("value", val.astype(np.float32))
    log("scalp shadow verts %d" % int((val > .5).sum()))


def _hair_fit(hd, obs):
    """Kevin Dec 18 'grix hair clips': the short04 shell hung like a helmet to the jaw, the big goblin ears
    passed through it and it met the collar. Stylized game hair (WoW goblins, Blender Studio's stylized
    workflow) keeps the volume on top and crops the sides: so
      1. push every card out of the skull to a small clearance (no strands inside the head),
      2. 'grix_hair_fade' fades the cards out below the ear tops on the sides, lower at the back, and
         around the ears, so nothing crosses the ears or the collar,
      3. 'grix_crop' on the skin marks where the cards faded; the skin shader paints it as a short
         silver crop (ChatGPT's grey temples), so the sides read as an undercut, not bare scalp."""
    from mathutils import kdtree
    base = hd.base; inv = base.matrix_world.inverted(); u = hd.unit
    x, y, z = hd.p.T
    # Previews 80-82: the ear morph weights spread over the whole side of the skull, so 'ear_w' alone
    # excluded the skull above and behind the ear (bare green) and faded the hair there. The ear itself is
    # the weighted part that stands out past the skull.
    # Preview 84: one skull width (measured at the eyes) still called the wider cranium above the ear 'ear'.
    # Measure the skull's width per 5 mm height band from unweighted verts; the ear is what sticks out past it.
    ax = np.abs(x); zb = np.floor(z / .005).astype(int); band = {}
    for zi, xi in zip(zb[hd.head & (hd.ear_w < .02)], ax[hd.head & (hd.ear_w < .02)]):
        if xi > band.get(zi, 0.): band[zi] = xi
    wide = np.array([max(band.get(k, 0.), band.get(k - 1, 0.), band.get(k + 1, 0.)) or hd.skull_x for k in zb])
    # Previews 89/90: the per-band width came only from unweighted verts, which at ear height are the front
    # and back of the head, so it still called the wide cranium above the ear 'ear' (green patches there).
    # The ear flap is what stands out past the widest skull (whichever measure is wider) by 1 cm.
    ear_geo = hd.head & (hd.ear_w > .04) & (ax > np.maximum(wide, hd.skull_x) + .010 * u)
    skull = np.nonzero(hd.head & ~ear_geo)[0]
    ear = np.nonzero(ear_geo)[0]
    span = max(hd.top - hd.ez, 1e-3)
    ear_y = float(np.mean(y[ear])) if len(ear) else hd.ey + .17 * u
    kd = kdtree.KDTree(len(skull))
    for j, i in enumerate(skull): kd.insert(Vector(hd.p[i]), j)
    kd.balance()
    ke = None
    if len(ear):
        ke = kdtree.KDTree(len(ear))
        for j, i in enumerate(ear): ke.insert(Vector(hd.p[i]), j)
        ke.balance()

    def keep(zz, yy):
        """1 where hair (dark) stays, 0 where the side/back is cropped; side line above the ear root, back line lower."""
        # Preview 80: a wide soft fade read as a grey ghost on the back and left the top a thin cap.
        # Lines lowered to the ear root, transition kept narrow (~1 cm) so cards end cleanly over the painted crop.
        tb = np.clip((yy - (ear_y + .020 * u)) / (.030 * u), 0, 1)
        sl, sh, bl, bh = V["hair_lines"]
        lo = hd.ez + span * ((1 - tb) * sl + tb * bl)
        hi = hd.ez + span * ((1 - tb) * sh + tb * bh)
        t = np.clip((zz - lo) / np.maximum(hi - lo, 1e-4), 0, 1)
        return t * t * (3 - 2 * t)

    # Footprint of the original hair on the skin: cast a ray out along each skull normal and see whether it
    # meets the (unfaded) hair shell within 9 cm. Previews 80/81: a near-distance test missed the sides,
    # because the short04 shell stood far off the goblin's skull there, so the sides rendered bare green.
    from mathutils.bvhtree import BVHTree
    vs, fs = [], []
    for o in obs:
        M = inv @ o.matrix_world; off = len(vs)
        vs += [M @ v.co for v in o.data.vertices]
        fs += [[off + k for k in pl.vertices] for pl in o.data.polygons]
    bvh = BVHTree.FromPolygons(vs, fs)
    foot = np.zeros(len(hd.p))
    for i in skull:
        pv = Vector(hd.p[i]); nv = Vector(hd.n[i])
        if nv.length < .5: continue
        hit = bvh.ray_cast(pv + nv * .001, nv, .09 * u)
        if hit[0] is not None:
            foot[i] = float(np.clip((.09 * u - hit[3]) / (.02 * u), 0, 1))
    # Preview 83: the ray test still left the skull above and behind the ear bare. Add the barber's map of the
    # cranium as well: everything behind the sideburn line, above the ear root on the sides and above the
    # nape at the back (smooth ~1 cm edges). The face and neck stay skin.
    def ss(v, a, b):
        t = np.clip((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
    temple_y = hd.ey + .45 * (ear_y - hd.ey)
    tb = ss(y, ear_y + .005 * u, ear_y + .035 * u)
    floor_z = hd.ez + span * ((1 - tb) * -.10 + tb * -.48)
    cran = ss(y, temple_y - .004 * u, temple_y + .008 * u) * ss(z, floor_z - .006 * u, floor_z + .006 * u)
    # Preview 91: the skull just above and in front of the ear root still read as 'ear' and stayed green.
    # Paint the crop over every head vert out to 2.2 cm past the skull, so the ear root is covered too;
    # only the flap further out stays skin.
    # Dec 19 (Kevin's 'ear spot'): a small green spot stayed where the top of each ear meets the hair, since the
    # cards clear the ear by 1 to 2.4 cm but the crop paint stopped 2.2 cm out. "ear_paint" reaches further out
    # above eye level (the upper ear root) only; "ear_clear" lets the cards come closer to the ear.
    reach = np.where(z > hd.ez, V.get("ear_paint", .022), .022) * u
    edge = V.get("ear_soft", 0.) * u
    if edge > 0:
        # e4: a soft edge (fades out over `edge`) instead of a hard cut, which left a jagged dark line across the ear root
        # with a green notch of ear skin poking into it.
        lim = np.maximum(wide, hd.skull_x) + reach
        cran *= np.where(hd.head, ss(lim - ax, 0, edge), 0)
    else:
        cran[~(hd.head & (ax < np.maximum(wide, hd.skull_x) + reach))] = 0
    # Previews 86/88: the ray footprint left dark blotches on the temples; keep only the smooth barber map.
    foot = cran
    me = base.data
    sc = me.attributes.get("grix_scalp")
    if sc is not None:
        old = np.zeros(len(hd.p), np.float32); sc.data.foreach_get("value", old); foot = np.maximum(foot, old)
    else:
        sc = me.attributes.new("grix_scalp", "FLOAT", "POINT")
    sc.data.foreach_set("value", foot.astype(np.float32))

    clear = .0015 * u; pushed = 0; faded = 0
    for o in obs:
        M = inv @ o.matrix_world; Mi = M.inverted()
        n = len(o.data.vertices)
        co = np.empty(n * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        fade = np.ones(n)
        for k in range(n):
            q = M @ Vector(co[k])
            hit = kd.find(q)
            if hit[0] is not None:
                i = skull[hit[1]]; nn = Vector(hd.n[i]); d = (q - hit[0]).dot(nn)
                # Preview 86: pushing every card within 4.5 mm out puffed the hair into a beret. Only cards
                # actually inside the skull move, just past its surface.
                # Previews 86/88: a card near the ear root measured against a sideways normal got shoved up to
                # 3 cm out (a beret). Only cards a few mm inside move, at most 6 mm.
                if -.006 * u < d < 0 and hit[2] < .015 * u:
                    q = q + nn * (clear - d); co[k] = Mi @ q; pushed += 1
            f = float(keep(np.array([q.z]), np.array([q.y]))[0])
            if ke is not None:
                e = ke.find(q)
                if e[0] is not None:
                    c0, cw = V.get("ear_clear", (.010, .014))
                    f *= float(np.clip((e[2] - c0 * u) / (cw * u), 0, 1))
            fade[k] = f
        o.data.vertices.foreach_set("co", co.ravel()); o.data.update()
        at = o.data.attributes.get("grix_hair_fade") or o.data.attributes.new("grix_hair_fade", "FLOAT", "POINT")
        at.data.foreach_set("value", fade.astype(np.float32)); faded += int((fade < .5).sum())
    # Skin: cropped where the hair is gone (slightly lower than the card fade, so the two overlap into a fade cut).
    crop = 1 - keep(z + .03 * span, y)
    at = me.attributes.get("grix_crop") or me.attributes.new("grix_crop", "FLOAT", "POINT")
    at.data.foreach_set("value", crop.astype(np.float32))
    log("hair fit: skull %d ear %d verts, eye y %.3f temple y %.3f, cranium verts %d" % (len(skull), len(ear), hd.ey, temple_y, int((cran > .5).sum())))
    log("hair fit: %d hair verts pushed out of the skull, %d faded (sides/back/ears), ear y %.3f, footprint verts %d, crop verts %d"
        % (pushed, faded, ear_y, int((foot > .5).sum()), int(((foot > .5) & (crop > .5)).sum())))


def _fade_alpha(m, b):
    """Multiply the strand alpha by the per-vertex 'grix_hair_fade' (see _hair_fit)."""
    sock = b.inputs.get("Alpha")
    if sock is None: return
    nt = m.node_tree
    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "grix_hair_fade"
    if sock.links:
        src = sock.links[0].from_socket
        mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.use_clamp = True
        nt.links.new(src, mul.inputs[0]); nt.links.new(at.outputs["Fac"], mul.inputs[1]); nt.links.new(mul.outputs[0], sock)
    else:
        nt.links.new(at.outputs["Fac"], sock)
    try: m.blend_method = "HASHED"
    except Exception: pass


def _premade(*slugs):
    """Objects MPFB loaded from the CC0 packs (named after their asset), e.g. toigo_round_glasses."""
    return [o for o in bpy.data.objects if o.type == "MESH" and any(sl in o.name.lower() for sl in slugs)]


def premade_hair(hd, rig):
    """MakeHuman CC0 system hair 'short02' (short, combed back), fitted by MPFB, recoloured Grix black."""
    obs = _premade(V["hair"]) or _premade("short0")
    if not obs: return False
    # v11f: ChatGPT's Grix has a full swept-back top: lift and push back the upper half of the hair shell.
    for o in obs:
        co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        z0, z1 = co[:, 2].min(), co[:, 2].max(); zm = z0 + .45 * (z1 - z0)
        t = np.clip((co[:, 2] - zm) / max(z1 - zm, 1e-6), 0, 1) ** 1.5
        co[:, 2] += t * V["hair_lift"] * hd.unit; co[:, 1] += t * .6 * V["hair_lift"] * hd.unit
        o.data.vertices.foreach_set("co", co.ravel()); o.data.update()
    _scalp_shadow(hd, obs)
    _hair_fit(hd, obs)
    for o in obs:
        for s in o.material_slots:
            m = s.material
            if m is None or not m.use_nodes: continue
            m = m.copy(); s.material = m; m["grix_hair"] = True; b = _principled(m)
            if b is None: continue
            # Keep the strand texture and its alpha; push it to near-black with a soft sheen (not plastic).
            if _tint_textures(m, .5, .30, .36):
                # v11 materials pass: aubergine black like ChatGPT's sheet, not neutral grey-black.
                nt = m.node_tree
                for hs in [x for x in nt.nodes if x.type == "HUE_SAT"]:
                    for lk in list(hs.outputs["Color"].links):
                        mx = nt.nodes.new("ShaderNodeMixRGB"); mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1.
                        mx.inputs[2].default_value = (.45, .16, .72, 1)
                        to = lk.to_socket; nt.links.remove(lk)
                        nt.links.new(hs.outputs["Color"], mx.inputs[1]); nt.links.new(mx.outputs[0], to)
            else:
                for l in list(b.inputs["Base Color"].links): m.node_tree.links.remove(l)
                b.inputs["Base Color"].default_value = (.030, .012, .040, 1)
            b.inputs["Roughness"].default_value = .62  # audit: top light washed the crown pale grey at .45
            _grey_sides(m, b)
            _tight_alpha(m, b)
            _fade_alpha(m, b)
            if "Specular IOR Level" in b.inputs: b.inputs["Specular IOR Level"].default_value = .10  # audit: crown still read pale at .22
            if "Coat Weight" in b.inputs: b.inputs["Coat Weight"].default_value = 0.
            if "Coat Roughness" in b.inputs: b.inputs["Coat Roughness"].default_value = .25
        log("premade hair", o.name)
    return True



def _cut_lenses(o, co):
    """Delete the lens discs (faces well inside each round rim) so the eyes show; frames and arms stay."""
    import bmesh
    ymin, ymax = co[:, 1].min(), co[:, 1].max(); cx = (co[:, 0].min() + co[:, 0].max()) / 2
    front = co[:, 1] < ymin + .25 * (ymax - ymin)
    inner = np.zeros(len(co), bool)
    for side in (co[:, 0] > cx, co[:, 0] <= cx):
        sel = front & side
        if sel.sum() < 8: continue
        zs = co[sel][:, 2]; z0, z1 = zs.min(), zs.max(); R = (z1 - z0) / 2; zc = (z0 + z1) / 2
        rimz = sel & ((co[:, 2] > z1 - .12 * R) | (co[:, 2] < z0 + .12 * R))
        xc = float(np.median(co[rimz, 0])) if rimz.any() else float(co[sel, 0].mean())
        r = np.hypot(co[:, 0] - xc, co[:, 2] - zc)
        inner |= sel & (r < V["lens_cut"] * R)
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
    dead = [f for f in bm.faces if all(inner[v.index] for v in f.verts)]
    bmesh.ops.delete(bm, geom=dead, context="FACES"); bm.to_mesh(o.data); bm.free(); o.data.update()
    return len(dead)


def premade_glasses(hd, rig):
    obs = _premade("round_glasses")
    if not obs: return False
    if not V["premade_glasses"]:
        # Dec 18: the CC0 asset looked buggy on Grix (thick doubled rims, deformed by face weights); use add_glasses.
        for o in obs: bpy.data.objects.remove(o, do_unlink=True)
        log("premade glasses removed; building Grix's own frames"); return False
    for o in obs:
        al = []
        for s in o.material_slots:
            m = s.material
            if m is None or not m.use_nodes: s.material = _gold_material(); continue
            m = m.copy(); s.material = m; b = _principled(m)
            if b is None: continue
            # Keep the asset's alpha (open lenses), turn the frame into polished gold wire.
            for name in ("Base Color", "Metallic", "Roughness"):
                for l in list(b.inputs[name].links): m.node_tree.links.remove(l)
            b.inputs["Base Color"].default_value = (.92, .54, .11, 1)  # v11: same gold as _gold_material
            b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = .22
            # Clear lenses: the texture's lens alpha is partial, the frame's is full; push lenses to ~0.
            al = list(b.inputs["Alpha"].links)
            if al:
                src = al[0].from_socket; mr = m.node_tree.nodes.new("ShaderNodeMapRange"); mr.clamp = True
                mr.inputs["From Min"].default_value = .55; mr.inputs["From Max"].default_value = .95
                m.node_tree.links.new(src, mr.inputs["Value"]); m.node_tree.links.new(mr.outputs["Result"], b.inputs["Alpha"])
            try: m.blend_method = "HASHED"
            except Exception: pass
        # Grix's eyes sit closer than a human's: shrink the frames around their own centre (arms keep their length).
        co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        c = (co.min(0) + co.max(0)) / 2; front = co[:, 1] < c[1]
        co[:, 0] = c[0] + (co[:, 0] - c[0]) * .80; co[front, 2] = c[2] + (co[front, 2] - c[2]) * .82
        o.data.vertices.foreach_set("co", co.ravel()); o.data.update()
        cut = _cut_lenses(o, co)
        log("premade glasses", o.name, "slots", len(o.material_slots), "alpha remapped", bool(al), "lens faces removed", cut)
    return True


def tube_brows(hd, rig):
    """Thick black brows above the glasses, angled down toward the nose (ChatGPT's sly look), on the head bone."""
    u = hd.unit; mw = hd.base.matrix_world; x, y, z = hd.p.T
    m = bpy.data.materials.new("Grix bushy brows"); m.use_nodes = True; b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (.012, .009, .010, 1); b.inputs["Roughness"].default_value = .75
    made = []
    for side, e in hd.eyes.items():
        ex, ey, ez = e; sx = 1 if ex >= 0 else -1; pts = []
        for t in np.linspace(-1, 1, 9):
            px = ex + sx * t * .019 * u; pz = ez + .024 * u + .004 * u * (1 - t * t) + .004 * u * t
            near = hd.head & (np.hypot(x - px, z - pz) < .005 * u) & (y < ey + .010 * u)
            py = (y[near].min() if near.any() else ey - .006 * u) - .7 * V["brow_r"] * u
            pts.append((px, py, pz))
        verts, faces = _tube(pts, V["brow_r"] * u, sides=10)
        made.append(_skin_to(_new_object(f"Grix bushy brow {side}", [mw @ Vector(v) for v in verts], faces, [m]), rig))
    log("tube brows", [o.name for o in made], "radius", V["brow_r"])
    return bool(made)


def premade_brows(hd, rig):
    obs = _premade("mindfront_eyebrows")
    if not obs: return False
    if not V["premade_brows"]:
        for o in obs: o.hide_render = True; o.hide_viewport = True
        log("premade brows hidden for this variant"); return True
    for o in obs:
        for s in o.material_slots:
            m = s.material
            if m is None or not m.use_nodes: continue
            m = m.copy(); s.material = m; m["grix_hair"] = True; b = _principled(m)
            if b is None: continue
            # Keep the asset's alpha (hair-card shape), make the colour Grix's bushy black.
            for l in list(b.inputs["Base Color"].links): m.node_tree.links.remove(l)
            b.inputs["Base Color"].default_value = (.010, .007, .010, 1); b.inputs["Roughness"].default_value = .45
            al = list(b.inputs["Alpha"].links)
            if al:  # bushy: fill in the thin hair-card strands
                mr = m.node_tree.nodes.new("ShaderNodeMapRange"); mr.clamp = True
                mr.inputs["From Min"].default_value = .05; mr.inputs["From Max"].default_value = .35
                m.node_tree.links.new(al[0].from_socket, mr.inputs["Value"]); m.node_tree.links.new(mr.outputs["Result"], b.inputs["Alpha"])
        # v11c: ChatGPT's Grix has thick black brows above the glasses: lift, thicken and bring them out of the skin.
        co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        u = hd.unit; cx = (co[:, 0].min() + co[:, 0].max()) / 2
        for side in (co[:, 0] > cx, co[:, 0] <= cx):
            if not side.any(): continue
            c = (co[side].min(0) + co[side].max(0)) / 2
            co[side] = c + (co[side] - c) * np.array([1.15, 1.0, 2.0])
        co[:, 2] += .006 * u; co[:, 1] -= .003 * u
        o.data.vertices.foreach_set("co", co.ravel()); o.data.update()
        log("premade brows", o.name, "lifted and thickened")
    return True


def premade_shoes():
    obs = _premade("boots", "shoe")
    if not obs: return False
    m = bpy.data.materials.new("Grix dark leather shoes"); m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (.018, .012, .010, 1); b.inputs["Roughness"].default_value = .28
    for o in obs:
        o.data.materials.clear(); o.data.materials.append(m); log("premade shoes", o.name)
    return True


def apply(base, rig):
    """Run after dress/anchor_pose/finish_wardrobe. Replaces gold_accessories (hoops and monocle)."""
    if rig is None: log("skipped: no rig"); return LOG
    hd = Head(base); log("variant", os.environ.get("GRIX_VARIANT", "a"), V)
    for step in (lambda: premade_hair(hd, rig) or add_hair(hd, rig),
                 lambda: premade_brows(hd, rig) or add_brows(hd, rig), lambda: tube_brows(hd, rig),
                 lambda: premade_glasses(hd, rig) or add_glasses(hd, rig), premade_shoes,
                 lambda: add_coin_earrings(hd, rig), lambda: fix_teeth(hd), lambda: add_expressions(base),
                 lambda: suit_details(hd, rig), lambda: big_hands(rig)):
        try: step()
        except Exception as e:
            import traceback; traceback.print_exc(); log("STEP FAILED", repr(e))
    return LOG
