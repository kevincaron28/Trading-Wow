"""Finishing light and detail on the anchors themselves (Dec 22 2026, Kevin: "a perfect and polished show that looks
professionally made").

The Dec 22 review of the posted shows: the goblins' heads melt into the dark wall behind them (the room's rim light is
aimed at Grix's old spot, so the guests at the curved desk get none), the eyes are dull in wide shots, and Fenwick's
white brows read as two smooth tubes. This pass runs once on the staged show (show_stage.py, after skin_cloth.py) and
only touches the anchors, never the set:
* a kicker per goblin: a soft area light behind the head, on the side away from the room's key, light-linked so it
  lights that goblin and nothing else (the set, the desk and the other goblins look exactly as before). It draws the
  bright edge on the ears, the bald scalp and the shoulders that separates a TV presenter from the background;
* an eye light per goblin: a small soft light just above that goblin's own close-up camera, linked to the eyes only,
  so each eye carries a clear catchlight (the coat on the eye material is already there; it had nothing to reflect);
* hair-like brows: the tube brows get a strand texture along their length (colour from white to grey, roughness and a
  fine bump) and a soft sheen, so they read as bushy hair instead of plastic.
GOLDCANDLE_ANCHOR_FINISH=0 turns it off. Render cost: two small lights per goblin that only hit that goblin (Cycles
light linking), and a few shader nodes.
"""
import math, os

DONE = "GC anchor finish v1"
KICK = dict(back=1.35, side=.95, up=.55, size=.9, watts=380.0, colour=(1.0, .86, .62))   # warm lantern edge
EYE = dict(up=.18, size=.25, watts=10.0, colour=(1.0, .97, .92))
BROW = dict(strands=420.0, across=6.0, bump=.35, grey=(.62, .6, .58), sheen=.5)


def on():
    return os.environ.get("GOLDCANDLE_ANCHOR_FINISH", "1") != "0"


def kicker_spot(head, cam, key):
    """Where the kicker goes (plain tuples, tested): behind the head as seen from the anchor's own camera, on the side
    away from the room's key light, a little above. head, cam, key: (x, y, z) world positions."""
    fx, fy = head[0] - cam[0], head[1] - cam[1]            # from the camera through the head = "behind"
    n = math.hypot(fx, fy) or 1.0; fx, fy = fx / n, fy / n
    sx, sy = -fy, fx                                       # the anchor's side axis
    kx, ky = key[0] - head[0], key[1] - head[1]
    away = -1.0 if (kx * sx + ky * sy) > 0 else 1.0        # opposite the key
    return (head[0] + fx * KICK["back"] + sx * KICK["side"] * away,
            head[1] + fy * KICK["back"] + sy * KICK["side"] * away,
            head[2] + KICK["up"])


def _collection(name, objs):
    import bpy
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    for o in objs:
        if o.name not in c.objects: c.objects.link(o)
    return c


def _aim(o, target):
    from mathutils import Vector
    d = Vector(target) - o.location
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def _light(name, kind, watts, size, colour, at, target, receivers):
    import bpy
    old = bpy.data.objects.get(name)
    if old is not None: bpy.data.objects.remove(old, do_unlink=True)
    d = bpy.data.lights.new(name, kind); d.energy = watts; d.color = colour
    if kind == 'AREA': d.shape = 'DISK'; d.size = size
    try: d.use_shadow = True
    except Exception: pass
    o = bpy.data.objects.new(name, d); bpy.context.scene.collection.objects.link(o)
    o.location = at; _aim(o, target)
    o.visible_camera = False
    o.light_linking.receiver_collection = _collection(name + " receivers", receivers)
    o[DONE] = True
    return o


def _meshes(rig):
    import bpy
    return [o for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render and
            (o.parent == rig or o.find_armature() == rig)]


def _brows(mats):
    """Strand texture on the tube brows (made by grix_look.tube_brows; the material name starts 'Grix bushy brows')."""
    out = []
    for m in mats:
        if not m or not m.use_nodes or m.get(DONE): continue
        nt = m.node_tree; b = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if b is None or b.inputs["Base Color"].is_linked: continue
        base = tuple(b.inputs["Base Color"].default_value)
        light = sum(base[:3]) / 3 > .3                   # Fenwick's white brows; the others are near black
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        mp.inputs["Scale"].default_value = (BROW["across"], BROW["across"], BROW["strands"])
        # strands run along the tube: a wave texture banded across it, broken up by noise
        wv = nt.nodes.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'Z'
        wv.inputs["Scale"].default_value = 1.0; wv.inputs["Distortion"].default_value = 6.0
        wv.inputs["Detail"].default_value = 4.0
        nt.links.new(mp.outputs["Vector"], wv.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        lo = BROW["grey"] + (1.0,) if light else tuple(v * .5 for v in base[:3]) + (1.0,)
        ramp.color_ramp.elements[0].color = lo; ramp.color_ramp.elements[1].color = base
        nt.links.new(wv.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = BROW["bump"]
        bump.inputs["Distance"].default_value = .002
        nt.links.new(wv.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
        b.inputs["Roughness"].default_value = .62
        if "Sheen Weight" in b.inputs: b.inputs["Sheen Weight"].default_value = BROW["sheen"]
        for n in (tc, mp, wv, ramp, bump): n.label = DONE
        m[DONE] = True; out.append(m.name)
    return out


def apply(scene, rigs, heads, cams):
    """rigs: {id: (rig, face)}; heads: {id: world head position}; cams: {id: that anchor's close-up camera}."""
    if not on():
        print('ANCHOR FINISH: off (GOLDCANDLE_ANCHOR_FINISH=0)', flush=True); return dict(off=True)
    import bpy
    from mathutils import Vector
    key = bpy.data.objects.get("Key")
    keyp = tuple(key.location) if key is not None else (-2.2, -3.2, 4.5)
    rep = {}
    for gid, (rig, face) in rigs.items():
        if rig is None: continue
        h = heads.get(gid); cam = cams.get(gid)
        if h is None or cam is None: continue
        meshes = _meshes(rig)
        spot = kicker_spot(tuple(h), tuple(cam.location), keyp)
        k = _light("GC kicker %s" % gid, 'AREA', KICK["watts"], KICK["size"], KICK["colour"], spot, h, meshes)
        eyes = [o for o in meshes if o.name.endswith(".high-poly")]
        e = None
        if eyes:
            at = cam.location + Vector((0, 0, EYE["up"]))
            dist = (Vector(h) - at).length
            e = _light("GC eye light %s" % gid, 'AREA', EYE["watts"] * (dist / 1.2) ** 2, EYE["size"], EYE["colour"], at, h, eyes)
        rep[gid] = dict(kicker=[round(v, 2) for v in spot], eyes=bool(e), meshes=len(meshes))
    brows = _brows([m for m in bpy.data.materials if m.name.startswith("Grix bushy brows")])
    rep["brows"] = brows
    print('ANCHOR FINISH %s' % rep, flush=True)
    return rep
