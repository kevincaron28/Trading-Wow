"""Skin and cloth up close (media/ROADMAP.md item 17).

The review of the Dec 20 shows: suits look stiff, like moulded plastic, and skin is too smooth in the close-ups. Zip's
washed-out face was the first part of this item (PR 223). This pass runs once on the staged show (show_stage.py, after
wow_look.py) and only adds to the shaders every anchor already has, so it reaches Grix and the whole team from main's
files (Grix's own look files come from the studio3d-continue branch and are not changed):
* cloth: a soft fabric hand instead of one smooth surface: gentle crumple in the normal, a fine diagonal twill and
  fibre noise, roughness that varies across the cloth, a little colour heather, and more sheen (the soft light wool and
  velvet catch at grazing angles). Grix's suit is velvet, so it gets the most sheen;
* skin: a pore layer and a soft grain under wow_look's weathering, a faint mottle in the colour, the highlight broken up
  by the pores, and a slightly shorter subsurface scatter so the detail is not blurred to wax.
Everything stays matte and painted (the WoW look): no clear coat, no gloss. Texture coordinates are rest-space (the
cloth's sewn coordinates, the skin's head units), so nothing crawls when an arm or the face moves. GOLDCANDLE_SKIN_CLOTH=0
turns it off. Render cost: shader nodes only, no lights or geometry.
"""
import os
import bpy

SKIN_ATTR = "GC rest head units"        # grix_materials.REST: rest coordinates in head units
CLOTH_ATTR = "grix_tailor_native"       # grix_wardrobe._TAILOR_ATTR: rest coordinates of the cloth, in rig units
CLOTH_MARKS = ("Grix micro-weave bump", "Grix midnight wool")   # node names / labels the wardrobe pass leaves on suits
DONE = "GC skin cloth v1"

# Per anchor: Grix wears velvet (news_team.py: "purple velvet suit"); the team wears wool.
SHEEN = {"grix": (.55, .45), "default": (.40, .55)}          # (weight, roughness)
# Sizes, Dec 21 stills: at the show's 1080 width a pixel is about 1 mm of a seated anchor (2 mm in a 540 preview), so the
# first pass's 0.7 mm pores vanished. Detail now sits at 3 to 10 mm (skin grain, soft folds), with colour and roughness
# carrying it too, since the denoiser keeps colour detail better than bump detail.
CLOTH = dict(crumple=(18.0, .16, .006), twill=(420.0, .08, .00035), fibre=(160.0, .06, .0006),
             rough=(.84, 1.16), heather=(.92, 1.06))       # (scale, strength, distance) / multiplier ranges
SKIN = dict(pores=(120.0, .32, .0025), micro=(30.0, .22, .004), rough=(.80, 1.25), tone=(45.0, .94, 1.05), sss_max=.018)


class G:
    def __init__(self, m):
        self.m = m; self.nt = m.node_tree; self.n = self.nt.nodes; self.l = self.nt.links

    def node(self, kind, **kw):
        nd = self.n.new(kind)
        for k, v in kw.items(): setattr(nd, k, v)
        nd.label = DONE
        return nd

    def set(self, sock, v):
        if hasattr(v, "is_output"): self.l.new(v, sock)
        else: sock.default_value = v

    def math(self, op, a, b=0.0):
        nd = self.node("ShaderNodeMath", operation=op); self.set(nd.inputs[0], a); self.set(nd.inputs[1], b); return nd.outputs[0]

    def rng(self, v, lo, hi, a, b):
        nd = self.node("ShaderNodeMapRange", clamp=True); self.set(nd.inputs["Value"], v)
        for k, x in (("From Min", lo), ("From Max", hi), ("To Min", a), ("To Max", b)): nd.inputs[k].default_value = x
        return nd.outputs["Result"]

    def noise(self, vec, scale, detail=2.0, rough=.55, dist=0.0):
        nd = self.node("ShaderNodeTexNoise"); self.l.new(vec, nd.inputs["Vector"])
        nd.inputs["Scale"].default_value = scale; nd.inputs["Detail"].default_value = detail
        nd.inputs["Roughness"].default_value = rough; nd.inputs["Distortion"].default_value = dist
        return nd.outputs["Fac"]

    def voronoi(self, vec, scale):
        nd = self.node("ShaderNodeTexVoronoi", feature="F1"); self.l.new(vec, nd.inputs["Vector"])
        nd.inputs["Scale"].default_value = scale; return nd.outputs["Distance"]

    def wave(self, vec, scale):
        nd = self.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="DIAGONAL"); self.l.new(vec, nd.inputs["Vector"])
        nd.inputs["Scale"].default_value = scale; nd.inputs["Distortion"].default_value = 1.5; nd.inputs["Detail"].default_value = 1.0
        return nd.outputs["Fac"]

    def bump(self, h, strength, distance, normal=None):
        nd = self.node("ShaderNodeBump"); self.set(nd.inputs["Height"], h)
        nd.inputs["Strength"].default_value = strength; nd.inputs["Distance"].default_value = distance
        if normal is not None: self.l.new(normal, nd.inputs["Normal"])
        return nd.outputs["Normal"]

    def bsdf(self):
        return next((x for x in self.n if x.type == "BSDF_PRINCIPLED"), None)

    def source(self, sock):
        """What feeds a socket now: the linked output, or its plain value."""
        return sock.links[0].from_socket if sock.is_linked else (
            tuple(sock.default_value) if hasattr(sock.default_value, "__len__") else sock.default_value)

    def scale_input(self, b, name, lo, hi, var):
        """Multiply whatever drives a float input by a variation between lo and hi."""
        s = b.inputs.get(name)
        if s is None: return
        src = self.source(s)
        out = self.math("MULTIPLY", src, self.rng(var, 0, 1, lo, hi))
        for lk in list(s.links): self.l.remove(lk)
        self.l.new(out, s)

    def add_normal(self, b, h, strength, distance):
        s = b.inputs["Normal"]; old = s.links[0].from_socket if s.is_linked else None
        nrm = self.bump(h, strength, distance, old)
        for lk in list(s.links): self.l.remove(lk)
        self.l.new(nrm, s)


def _attr_or_uv(g, mesh_has_attr, name):
    if mesh_has_attr:
        return g.node("ShaderNodeAttribute", attribute_name=name).outputs["Vector"]
    return g.node("ShaderNodeTexCoord").outputs["UV"]


def is_cloth(m):
    return bool(m and m.use_nodes and any(n.name in CLOTH_MARKS or n.label in CLOTH_MARKS for n in m.node_tree.nodes))


def is_skin(m):
    if not (m and m.use_nodes) or m.get("grix_hair"): return False
    nt = m.node_tree; b = next((x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"), None)
    return bool(b is not None and b.inputs["Base Color"].is_linked and
                any(x.type == "ATTRIBUTE" and x.attribute_name == SKIN_ATTR for x in nt.nodes))


def cloth(m, owner, has_attr):
    g = G(m); b = g.bsdf()
    if b is None or m.get(DONE): return False
    v = _attr_or_uv(g, has_attr, CLOTH_ATTR)
    sc, st, di = CLOTH["crumple"]; crumple = g.noise(v, sc, 3.0, .5, .4)
    tw_sc, tw_st, tw_di = CLOTH["twill"]; twill = g.wave(v, tw_sc)
    fb_sc, fb_st, fb_di = CLOTH["fibre"]; fibre = g.noise(v, fb_sc, 2.0, .6)
    g.add_normal(b, crumple, st, di); g.add_normal(b, twill, tw_st, tw_di); g.add_normal(b, fibre, fb_st, fb_di)
    g.scale_input(b, "Roughness", *CLOTH["rough"], g.noise(v, 55.0, 3.0, .6))
    col = b.inputs["Base Color"]
    if col.is_linked:   # heather: the dye is a touch uneven, as wool is
        h = g.rng(g.noise(v, 90.0, 2.0, .6), .3, .7, *CLOTH["heather"])
        mix = g.node("ShaderNodeMixRGB", blend_type="MULTIPLY"); mix.inputs[0].default_value = 1.0
        g.l.new(col.links[0].from_socket, mix.inputs[1])
        cx = g.node("ShaderNodeCombineXYZ")
        for i in range(3): g.l.new(h, cx.inputs[i])
        g.l.new(cx.outputs[0], mix.inputs[2]); g.l.new(mix.outputs[0], col)
    w, r = SHEEN.get(owner, SHEEN["default"])
    for name, val in (("Sheen Weight", w), ("Sheen Roughness", r), ("Coat Weight", 0.0)):
        s = b.inputs.get(name)
        if s is not None and not s.is_linked: s.default_value = val
    m[DONE] = True
    return True


def skin(m):
    g = G(m); b = g.bsdf()
    if b is None or m.get(DONE): return False
    v = g.node("ShaderNodeAttribute", attribute_name=SKIN_ATTR).outputs["Vector"]
    sc, st, di = SKIN["pores"]; pores = g.rng(g.voronoi(v, sc), 0.0, .45, 0.0, 1.0)
    msc, mst, mdi = SKIN["micro"]; micro = g.noise(v, msc, 2.0, .6)
    g.add_normal(b, pores, st, di); g.add_normal(b, micro, mst, mdi)
    tsc, tlo, thi = SKIN["tone"]; col = b.inputs["Base Color"]   # a faint mottle in the colour itself
    if col.is_linked:
        t = g.rng(g.noise(v, tsc, 3.0, .6), .3, .7, tlo, thi)
        mix = g.node("ShaderNodeMixRGB", blend_type="MULTIPLY"); mix.inputs[0].default_value = 1.0
        g.l.new(col.links[0].from_socket, mix.inputs[1]); cx = g.node("ShaderNodeCombineXYZ")
        for i in range(3): g.l.new(t, cx.inputs[i])
        g.l.new(cx.outputs[0], mix.inputs[2]); g.l.new(mix.outputs[0], col)
    # pores and fine grain break up the highlight: a little rougher in the pores, varied across the face
    g.scale_input(b, "Roughness", *SKIN["rough"], g.math("MULTIPLY", g.math("ADD", g.math("SUBTRACT", 1.0, pores), micro), .5))
    s = b.inputs.get("Subsurface Scale")
    if s is not None and not s.is_linked and s.default_value > SKIN["sss_max"]: s.default_value = SKIN["sss_max"]
    m[DONE] = True
    return True


def owners(rigs):
    """Material -> anchor id, from the meshes each anchor's rig deforms."""
    out = {}
    for gid, (rig, _face) in (rigs or {}).items():
        for o in bpy.data.objects:
            if o.type != "MESH": continue
            if o.parent is rig or any(md.type == "ARMATURE" and md.object is rig for md in o.modifiers):
                for sl in o.material_slots:
                    if sl.material: out.setdefault(sl.material.name, (gid, o))
    return out


def apply(rigs=None):
    if os.environ.get("GOLDCANDLE_SKIN_CLOTH", "1") == "0":
        print("SKIN CLOTH off (GOLDCANDLE_SKIN_CLOTH=0)", flush=True); return {}
    who = owners(rigs); done = dict(cloth=[], skin=[])
    for m in bpy.data.materials:
        try:
            if is_cloth(m):
                gid, o = who.get(m.name, ("default", None))
                has = o is not None and o.type == "MESH" and CLOTH_ATTR in o.data.attributes
                if cloth(m, gid, has): done["cloth"].append("%s (%s, %s)" % (m.name, gid, "sewn coords" if has else "uv"))
            elif is_skin(m):
                if skin(m): done["skin"].append(m.name)
        except Exception as e:   # one material never stops a show
            done.setdefault("failed", []).append("%s: %r" % (m.name, e))
    print("SKIN CLOTH", done, flush=True)
    return done
