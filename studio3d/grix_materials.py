"""Grix and newsroom materials (Claude owns materials and textures since Dec 17 evening; ChatGPT owns
the mesh, sculpt, wardrobe cut and set layout). Called at the end of newsroom_grix.py, so it shades
whatever model and set ChatGPT's scripts built, without changing their geometry.

Everything is procedural Blender shading (no downloaded textures, no paid tools):
* skin: stylised goblin green in three tones, freckles and small warts, darker creases (ambient
  occlusion + curvature), painted top-light on brow, nose and cheekbones, warm subsurface, oily
  highlights broken up by noise, and pore/wart/wrinkle bump. Coordinates are a rest-pose attribute
  normalised to head size, so the texture never slides when Grix talks;
* eyes: warm yellow sclera and amber iris (reads goblin, not human), wet coat for catchlights;
* suit: wool sheen and twill bump on ChatGPT's palette; the tie mask from ChatGPT's palette drives a
  gold-thread satin (partly metallic, anisotropic);
* set: dark walnut desk top, brushed metal panels, scuffed brass, stone floor, fabric acoustic wall,
  glossy screen glass, scratched gold coins.
Each step is wrapped so a shading problem logs and never stops an episode.
"""
import math
import bpy
import numpy as np

REST = "GC rest head units"


# ---------- small node helpers ----------
class G:
    def __init__(self, mat):
        self.m = mat; self.nt = mat.node_tree; self.n = self.nt.nodes; self.l = self.nt.links

    def node(self, kind, **props):
        nd = self.n.new(kind)
        for k, v in props.items(): setattr(nd, k, v)
        return nd

    def link(self, a, b): self.l.new(a, b)

    def set(self, sock, v):
        if hasattr(v, "is_output"): self.link(v, sock)
        else: sock.default_value = v

    def math(self, op, a, b=0.0, clamp=False):
        nd = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.set(nd.inputs[0], a); self.set(nd.inputs[1], b); return nd.outputs[0]

    def rng(self, v, lo, hi, a=0.0, b=1.0):
        nd = self.node("ShaderNodeMapRange", clamp=True)
        self.set(nd.inputs["Value"], v)
        nd.inputs["From Min"].default_value = lo; nd.inputs["From Max"].default_value = hi
        nd.inputs["To Min"].default_value = a; nd.inputs["To Max"].default_value = b
        return nd.outputs["Result"]

    def mix(self, fac, a, b, mode="MIX"):
        nd = self.node("ShaderNodeMixRGB", blend_type=mode)
        self.set(nd.inputs[0], fac); self.set(nd.inputs[1], a); self.set(nd.inputs[2], b); return nd.outputs[0]

    def noise(self, vec, scale, detail=4.0, rough=0.5, distortion=0.0):
        nd = self.node("ShaderNodeTexNoise")
        if vec is not None: self.link(vec, nd.inputs["Vector"])
        nd.inputs["Scale"].default_value = scale; nd.inputs["Detail"].default_value = detail
        nd.inputs["Roughness"].default_value = rough; nd.inputs["Distortion"].default_value = distortion
        return nd.outputs["Fac"]

    def voronoi(self, vec, scale, feature="F1", rand=1.0):
        nd = self.node("ShaderNodeTexVoronoi", feature=feature)
        if vec is not None: self.link(vec, nd.inputs["Vector"])
        nd.inputs["Scale"].default_value = scale
        if "Randomness" in nd.inputs: nd.inputs["Randomness"].default_value = rand
        return nd.outputs["Distance"]

    def mapping(self, vec, scale=(1, 1, 1), rot=(0, 0, 0)):
        nd = self.node("ShaderNodeMapping")
        if vec is not None: self.link(vec, nd.inputs["Vector"])
        nd.inputs["Scale"].default_value = scale; nd.inputs["Rotation"].default_value = rot
        return nd.outputs["Vector"]

    def bump(self, height, strength, distance, normal=None):
        nd = self.node("ShaderNodeBump")
        nd.inputs["Strength"].default_value = strength; nd.inputs["Distance"].default_value = distance
        self.set(nd.inputs["Height"], height)
        if normal is not None: self.link(normal, nd.inputs["Normal"])
        return nd.outputs["Normal"]

    def bsdf(self):
        return next((x for x in self.n if x.type == "BSDF_PRINCIPLED"), None)


def _put(g, b, name, v):
    s = b.inputs.get(name)
    if s is None: return
    for lk in list(s.links): g.l.remove(lk)
    g.set(s, v)


def _obj_coords(g):
    return g.node("ShaderNodeTexCoord").outputs["Object"]


def _world(g):
    """World position for the static set, so texture size does not depend on each cube's scale."""
    return g.node("ShaderNodeNewGeometry").outputs["Position"]


# ---------- Grix ----------
def _rest_attribute(base):
    """Rest-pose coordinates normalised to head height, centred on the head, as a point attribute."""
    me = base.data
    co = np.empty(len(me.vertices) * 3, dtype=np.float32); me.vertices.foreach_get("co", co); p = co.reshape(-1, 3)
    z = p[:, 2]; H = float(np.ptp(z)) or 1.0
    head = z > z.max() - 0.15 * H
    c = p[head].mean(0) if head.any() else p.mean(0)
    rest = (p - c) / (H / 7.0)
    at = me.attributes.get(REST) or me.attributes.new(REST, "FLOAT_VECTOR", "POINT")
    at.data.foreach_set("vector", rest.astype(np.float32).ravel())


import os
# v11 materials pass: strength tries, one per look-dev variant (GRIX_VARIANT); "a" is the default build.
MAT = {
    "a": dict(bump=1.15, warm=.95, freck=1.0, suit_sat=1.7, suit_val=.65, pig_sat=1.7),  # picked: try "c" of Dec 18 1:55 PM
    "b": dict(bump=1.15, warm=.95, freck=1.0, suit_sat=1.7, suit_val=.65, pig_sat=2.2),
    "c": dict(bump=1.15, warm=.95, freck=1.0, suit_sat=1.7, suit_val=.65, pig_sat=1.3),
}
M = MAT.get(os.environ.get("GRIX_VARIANT", "a"), MAT["a"])


def skin(mat, has_pigment=True):
    g = G(mat); b = g.bsdf()
    if b is None: return False
    for nd in [x for x in g.n if x.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL")]: g.n.remove(nd)
    v = g.node("ShaderNodeAttribute", attribute_name=REST).outputs["Vector"]
    # Three goblin greens: deep olive in shade, grass green, warm yellow-green on the high points.
    big = g.noise(v, 2.2, 3, .55, .3); mid = g.noise(v, 7.5, 5, .6)
    tone = g.math("ADD", g.math("MULTIPLY", big, .65), g.math("MULTIPLY", mid, .35))
    ramp = g.node("ShaderNodeValToRGB"); g.link(tone, ramp.inputs["Fac"])
    e = ramp.color_ramp.elements
    # v8: brighter, warmer yellow-green (classic goblin) so Grix pops against the navy set.
    # v11: ChatGPT's sheet: yellow-olive, not grass green.
    # v11 materials pass: chartreuse like ChatGPT's sheet, deeper olive in the shade tones.
    e[0].position, e[0].color = .36, (.085, .120, .010, 1)
    e[1].position, e[1].color = .66, (.400, .470, .060, 1)  # audit: a touch more olive, less lime, like the sheet
    e.new(.51).color = (.220, .300, .035, 1)
    col = ramp.outputs["Color"]
    if has_pigment:  # ChatGPT's face pigment (warm ears and nose, cheeks, brows, lips) stays on top
        vc = g.node("ShaderNodeVertexColor", layer_name="GC face pigment")
        pig = vc.outputs["Color"]
        # v11: warmer, more saturated peach-orange nose and inner ears, like ChatGPT's sheet.
        ps = g.node("ShaderNodeHueSaturation"); g.link(pig, ps.inputs["Color"])
        ps.inputs["Saturation"].default_value = M.get("pig_sat", 1.7); ps.inputs["Hue"].default_value = .49
        pig = g.mix(1., ps.outputs["Color"], (1.0, .78, .55, 1), "MULTIPLY")
        col = g.mix(.50, col, pig)
        col = g.mix(vc.outputs["Alpha"], col, pig)  # v11: peach nose and pink inner ears stay strong
    # v11: ochre warmth in broad patches (ChatGPT's cheeks and jowls go yellow-orange).
    warm = g.rng(g.noise(v, 1.6, 2, .5, .4), .46, .66, 0., M["warm"])
    col = g.mix(warm, col, (.520, .330, .030, 1))
    # Freckles and liver spots, sparse.
    spots = g.rng(g.voronoi(v, 18, rand=1.0), .0, .26, 1., 0.)
    sparse = g.rng(g.noise(v, 4.0, 2), .40, .56)
    col = g.mix(g.math("MULTIPLY", g.math("MULTIPLY", spots, sparse), M["freck"]), col, (.120, .050, .008, 1))  # v11: brown freckles
    fine = g.rng(g.voronoi(v, 38, rand=1.0), .0, .16, 1., 0.)
    col = g.mix(g.math("MULTIPLY", g.math("MULTIPLY", fine, g.rng(g.noise(v, 6.0, 2), .40, .62)), .55), col, (.230, .120, .020, 1))
    # Broad darker olive patches, like painted shadow tones.
    patch = g.rng(g.noise(v, 3.0, 3, .5, .6), .42, .64, 0., .80)  # v10: stronger mottling
    col = g.mix(patch, col, (.090, .120, .014, 1))
    # Small warts: smooth cells give a raised bump and a slightly yellower top.
    wart_cells = g.voronoi(v, 7, rand=.9)
    warts = g.math("MULTIPLY", g.rng(wart_cells, .0, .15, 1., 0.), g.rng(g.noise(v, 3.1, 2), .50, .62))
    col = g.mix(g.math("MULTIPLY", warts, .8), col, (.200, .230, .060, 1))
    # Painted top light: up-facing planes (brow, nose bridge, cheekbones) a touch lighter and warmer.
    nz = g.node("ShaderNodeSeparateXYZ"); g.link(g.node("ShaderNodeNewGeometry").outputs["Normal"], nz.inputs[0])
    col = g.mix(g.rng(nz.outputs["Z"], .15, .85, 0., .22), col, (.300, .320, .070, 1), "SCREEN")
    # Audit: skin under the hair (scalp, see grix_look._scalp_shadow) goes hair-dark so card gaps don't show skin.
    scalp = g.node("ShaderNodeAttribute", attribute_name="grix_scalp").outputs["Fac"]
    # Hair fit (Kevin: 'grix hair clips'): where the cards fade out on the sides and back ('grix_crop',
    # grix_look._hair_fit) the scalp is a short swept-back silver crop with fine strands, like ChatGPT's grey temples.
    gen = g.node("ShaderNodeTexCoord").outputs["Generated"]
    strands = g.rng(g.noise(g.mapping(gen, (900, 70, 900)), 1.0, 2.0, .6), .30, .72, .45, 1.15)
    crop = g.node("ShaderNodeAttribute", attribute_name="grix_crop").outputs["Fac"]
    silver = g.mix(1.0, (.36, .36, .40, 1), strands, "MULTIPLY")
    dark = g.mix(1.0, (.030, .016, .036, 1), strands, "MULTIPLY")
    edge = g.rng(g.math("ADD", scalp, g.math("MULTIPLY", g.math("SUBTRACT", g.noise(g.mapping(gen, (300, 300, 300)), 1.0, 3.0), .5), .25)), .30, .55)
    col = g.mix(edge, col, g.mix(crop, dark, silver))
    # Creases: ambient occlusion and curvature darken folds (eye sockets, nostrils, ear bowls, mouth corners).
    ao = g.node("ShaderNodeAmbientOcclusion", only_local=True); ao.inputs["Distance"].default_value = .07
    occl = g.rng(ao.outputs["AO"], .35, 1., .10, 1.)
    point = g.rng(g.node("ShaderNodeNewGeometry").outputs["Pointiness"], .45, .55, .45, 1.18)
    shade = g.math("MULTIPLY", occl, point)
    sh = g.node("ShaderNodeCombineXYZ")
    for i in range(3): g.link(shade, sh.inputs[i])
    col = g.mix(1., col, sh.outputs[0], "MULTIPLY")
    g.link(col, b.inputs["Base Color"])
    # Oily, broken-up highlights rather than plastic.
    _put(g, b, "Roughness", g.rng(g.noise(v, 9, 3), .3, .7, .46, .72))  # v11: matte, painted skin
    _put(g, b, "Specular IOR Level", .34); _put(g, b, "Metallic", 0.)
    _put(g, b, "Coat Weight", 0.); _put(g, b, "Coat Roughness", .5)  # v11: no plastic coat
    _put(g, b, "Subsurface Weight", .38); _put(g, b, "Subsurface Radius", (.70, 1.0, .35))
    _put(g, b, "Subsurface Scale", .025)  # v10: softer, fleshier light through ears and nose
    # Bump: pores, warts and fine horizontal forehead wrinkles.
    pores = g.noise(v, 140, 2, .5)
    wave = g.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z")
    g.link(v, wave.inputs["Vector"]); wave.inputs["Scale"].default_value = 9.0
    wave.inputs["Distortion"].default_value = 3.0; wave.inputs["Detail"].default_value = 2.0
    fine_w = g.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z")
    g.link(v, fine_w.inputs["Vector"]); fine_w.inputs["Scale"].default_value = 34.0
    fine_w.inputs["Distortion"].default_value = 6.0; fine_w.inputs["Detail"].default_value = 3.0
    leather = g.voronoi(v, 60, "DISTANCE_TO_EDGE")  # v11: leathery cells, like the reference's skin
    height = g.math("ADD", g.math("MULTIPLY", pores, .45), g.math("MULTIPLY", warts, 2.2))
    height = g.math("ADD", height, g.math("MULTIPLY", wave.outputs["Fac"], .15))  # audit: was .45, read as horizontal stripes across the face
    height = g.math("ADD", height, g.math("MULTIPLY", fine_w.outputs["Fac"], .05))
    height = g.math("ADD", height, g.math("MULTIPLY", g.rng(leather, .0, .06, 0., 1.), .08))  # audit: softer, no scaly chin
    _put(g, b, "Normal", g.bump(height, M["bump"], .003))
    return True


def eyes(mat):
    g = G(mat); b = g.bsdf()
    if b is None: return False
    base = b.inputs["Base Color"]
    src = base.links[0].from_socket if base.is_linked else None
    warm = (1.0, .78, .30, 1)  # yellowed sclera and amber-gold iris: goblin, not human
    if src is not None:
        hs = g.node("ShaderNodeHueSaturation"); g.link(src, hs.inputs["Color"])
        hs.inputs["Hue"].default_value = .52; hs.inputs["Saturation"].default_value = 1.9; hs.inputs["Value"].default_value = 1.6
        g.link(g.mix(1., hs.outputs["Color"], warm, "MULTIPLY"), base)
    else: base.default_value = (.85, .62, .25, 1)
    _put(g, b, "Roughness", .18); _put(g, b, "Specular IOR Level", .55)
    _put(g, b, "Coat Weight", 1.0); _put(g, b, "Coat Roughness", .02); _put(g, b, "Coat IOR", 1.38)
    return True


def suit(mat):
    g = G(mat); b = g.bsdf()
    if b is None: return False
    v = _obj_coords(g)
    tw = g.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="DIAGONAL")
    g.link(v, tw.inputs["Vector"]); tw.inputs["Scale"].default_value = 260.0
    fuzz = g.noise(v, 90, 3, .6)
    height = g.math("ADD", g.math("MULTIPLY", tw.outputs["Fac"], .5), g.math("MULTIPLY", fuzz, .5))
    old = b.inputs["Normal"].links[0].from_socket if b.inputs["Normal"].is_linked else None
    _put(g, b, "Normal", g.bump(height, .18, .0015, old))
    _put(g, b, "Sheen Weight", .55); _put(g, b, "Sheen Roughness", .40); _put(g, b, "Sheen Tint", (.85, .55, 1.0, 1))  # v11: purple velvet
    # v11 materials pass: crushed-velvet mottling and a touch more saturation on the cloth colour.
    bc = b.inputs["Base Color"]
    if bc.is_linked:
        src = bc.links[0].from_socket
        hs = g.node("ShaderNodeHueSaturation"); g.link(src, hs.inputs["Color"])
        hs.inputs["Saturation"].default_value = M["suit_sat"]; hs.inputs["Value"].default_value = M["suit_val"]
        mott = g.rng(g.noise(v, 22, 4, .6), .35, .65, .78, 1.12)
        mv = g.node("ShaderNodeCombineXYZ")
        for i in range(3): g.link(mott, mv.inputs[i])
        g.link(g.mix(1., hs.outputs["Color"], mv.outputs[0], "MULTIPLY"), bc)
    tie = next((x for x in g.n if x.label == "Grix atlas tie mask" or x.name == "Grix atlas tie mask"), None)
    if tie is not None:  # gold-thread satin on the tie only
        m = tie.outputs[0]
        _put(g, b, "Metallic", g.math("MULTIPLY", m, .45))
        _put(g, b, "Roughness", g.mix(m, (.74, .74, .74, 1), (.30, .30, .30, 1)))
        _put(g, b, "Anisotropic", g.math("MULTIPLY", m, .6))
        _put(g, b, "Specular IOR Level", g.rng(m, 0., 1., .25, .55))
    return True


def grix(log):
    base = next((o for o in bpy.data.objects if o.type == "MESH" and o.data.shape_keys
                 and "viseme_PP" in o.data.shape_keys.key_blocks), None)
    if base is None: log.append("no Grix base"); return
    _rest_attribute(base)
    pig = base.data.color_attributes.get("GC face pigment") is not None
    done = set()
    for s in base.material_slots:
        if s.material and s.material.get("grix_hair"): continue  # v11: brow strands keep the hair shader
        if s.material and s.material.name not in done and s.material.use_nodes:
            skin(s.material, pig); done.add(s.material.name); log.append(("skin", s.material.name))
    for o in bpy.data.objects:
        if o.type != "MESH" or o == base: continue
        for s in o.material_slots:
            m = s.material
            if not m or m.name in done or not m.use_nodes or m.get("grix_hair"): continue
            n = m.name.lower(); on = o.name.lower()
            if ("eye" in n or "eye" in on or "high-poly" in n or "low-poly" in n) and not any(k in n + on for k in ("brow", "lash")):
                eyes(m); done.add(m.name); log.append(("eyes", m.name))
            elif any(k in n for k in ("suit", "jacket", "tie")) or "suit" in on:
                suit(m); done.add(m.name); log.append(("suit", m.name))


# ---------- newsroom ----------
def walnut(name="Walnut desk top"):
    m = bpy.data.materials.new(name); m.use_nodes = True
    g = G(m); b = g.bsdf(); v = _world(g)
    grain = g.mapping(v, (1.0, 14.0, 1.0))
    wv = g.node("ShaderNodeTexWave", wave_type="RINGS"); g.link(grain, wv.inputs["Vector"])
    wv.inputs["Scale"].default_value = 1.4; wv.inputs["Distortion"].default_value = 9.0
    wv.inputs["Detail"].default_value = 3.0; wv.inputs["Detail Scale"].default_value = 1.5
    fine = g.noise(g.mapping(v, (2.0, 60.0, 2.0)), 6, 4, .6)
    t = g.math("ADD", g.math("MULTIPLY", wv.outputs["Fac"], .7), g.math("MULTIPLY", fine, .3))
    r = g.node("ShaderNodeValToRGB"); g.link(t, r.inputs["Fac"])
    r.color_ramp.elements[0].color = (.030, .012, .005, 1); r.color_ramp.elements[1].color = (.110, .048, .018, 1)
    r.color_ramp.elements[0].position = .25; r.color_ramp.elements[1].position = .80
    g.link(r.outputs["Color"], b.inputs["Base Color"])
    _put(g, b, "Roughness", g.rng(fine, .3, .7, .22, .40)); _put(g, b, "Coat Weight", .55); _put(g, b, "Coat Roughness", .08)
    _put(g, b, "Normal", g.bump(t, .12, .003))
    return m


def brushed(mat, stretch=70.0, scratches=True):
    g = G(mat); b = g.bsdf()
    if b is None: return
    v = _world(g)
    streak = g.noise(g.mapping(v, (1.0, 1.0, stretch)), 30, 6, .65)
    rough0 = b.inputs["Roughness"].default_value
    r = g.rng(streak, .3, .7, max(.05, rough0 - .12), min(1., rough0 + .12))
    if scratches:
        sc = g.voronoi(g.mapping(v, (1.0, 1.0, 1.0), (0, 0, .6)), 18, "DISTANCE_TO_EDGE")
        r = g.math("MINIMUM", r, g.rng(sc, .0, .015, .08, 1.))
    _put(g, b, "Roughness", r)
    col = b.inputs["Base Color"].default_value[:]
    g.link(g.mix(g.rng(streak, .3, .7, 0., .25), col, tuple(c * .65 for c in col[:3]) + (1,)), b.inputs["Base Color"])
    _put(g, b, "Anisotropic", .55)


def stone(mat):
    g = G(mat); b = g.bsdf()
    if b is None: return
    v = _world(g)
    tiles = g.voronoi(g.mapping(v, (1, 1, 1)), .55, "DISTANCE_TO_EDGE")
    grout = g.rng(tiles, .0, .02, 0., 1.)
    mottle = g.noise(v, 3.0, 6, .6)
    col = b.inputs["Base Color"].default_value[:]
    c = g.mix(g.rng(mottle, .3, .7, 0., .5), col, tuple(x * 1.8 for x in col[:3]) + (1,))
    c = g.mix(grout, (.004, .006, .009, 1), c)
    g.link(c, b.inputs["Base Color"])
    _put(g, b, "Roughness", g.rng(mottle, .3, .7, .18, .45))
    _put(g, b, "Normal", g.bump(g.math("ADD", grout, g.math("MULTIPLY", mottle, .2)), .25, .01))


def fabric(mat):
    g = G(mat); b = g.bsdf()
    if b is None: return
    v = _world(g)
    weave = g.node("ShaderNodeTexChecker"); g.link(v, weave.inputs["Vector"]); weave.inputs["Scale"].default_value = 160.0
    fuzz = g.noise(v, 40, 4, .7)
    old = b.inputs["Normal"].links[0].from_socket if b.inputs["Normal"].is_linked else None
    _put(g, b, "Normal", g.bump(g.math("ADD", g.math("MULTIPLY", weave.outputs["Fac"], .4), fuzz), .22, .004, old))
    col = b.inputs["Base Color"].default_value[:]
    if not b.inputs["Base Color"].is_linked:
        g.link(g.mix(g.rng(fuzz, .35, .65, 0., .3), col, tuple(x * 1.5 for x in col[:3]) + (1,)), b.inputs["Base Color"])
    _put(g, b, "Sheen Weight", .3)


def screen(mat):
    """Glass over the dark panel: a clean reflection and faint unevenness, no pixel grid (it would moire)."""
    g = G(mat); b = g.bsdf()
    if b is None: return
    v = _world(g)
    _put(g, b, "Roughness", g.rng(g.noise(v, 2.0, 3), .3, .7, .10, .22))
    _put(g, b, "Coat Weight", .6); _put(g, b, "Coat Roughness", .04)


def newsroom(log):
    by = {m.name: m for m in bpy.data.materials}
    def has(n): return by.get(n) is not None and by[n].use_nodes
    for n in ("Midnight navy", "Dark brushed panel", "Counter graphite", "Embossed satin navy", "Muted sapphire inlay"):
        if has(n): brushed(by[n], 60, scratches=False); log.append(("brushed", n))
    for n in ("Brushed brass", "Cog brass", "Coin gold"):
        if has(n): brushed(by[n], 25 if n != "Coin gold" else 4, scratches=True); log.append(("metal", n))
    if has("Polished slate"): stone(by["Polished slate"]); log.append(("stone", "Polished slate"))
    for n in ("Studio acoustic panel", "Dark blue fabric"):
        if has(n): fabric(by[n]); log.append(("fabric", n))
    if has("Screen substrate"): screen(by["Screen substrate"]); log.append(("screen", "Screen substrate"))
    desk = bpy.data.objects.get("Desk counter")
    if desk is not None and desk.type == "MESH":
        w = walnut(); desk.data.materials.clear(); desk.data.materials.append(w); log.append(("wood", desk.name))


def eye_light(head, cam):
    """A small soft light just above the close camera: puts a catchlight in Grix's eyes."""
    if head is None or cam is None: return
    from mathutils import Vector
    d = bpy.data.lights.new("Eye catchlight", "AREA"); d.size = .35; d.energy = 14; d.color = (1, .95, .88)
    o = bpy.data.objects.new("Eye catchlight", d); bpy.context.scene.collection.objects.link(o)
    o.location = cam.location + Vector((0, 0, .35))
    o.rotation_euler = (Vector(head) - o.location).to_track_quat("-Z", "Y").to_euler()


def apply(head=None, cam=None):
    log = []
    for step in (grix, newsroom):
        try: step(log)
        except Exception as e: log.append((step.__name__, "FAILED", repr(e)))
    try: eye_light(head, cam)
    except Exception as e: log.append(("eye_light", "FAILED", repr(e)))
    print("MATERIALS", log, flush=True)
    return log
