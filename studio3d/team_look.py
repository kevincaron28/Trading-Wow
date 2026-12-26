"""Look pass for the guest anchors, Zip, Mags and Fenwick (ROADMAP P10, Kevin's roadmap run of Dec 26).

Seen in close-ups of the Dec 25 shows: the warm edge light (anchor_finish) and white cloth sheen washed their hair out to
pale plastic (Zip's orange read as salmon, Mags's near-black as grey), their brows looked like strings of grey or pink
beads, their pale noses sat on the face like a separate piece (as Grix's did before Dec 23), and Zip's shirt front
was stripes and gold patches. Here, on the finished stage, for guests only (Grix has grix_wow_look.py):

* hair   keeps its own colour under the edge light: darker strands, a rougher, less shiny surface;
* brows  one clean tapered brow instead of the row of beads (brow_shape), in the hair's colour, with no white sheen;
* nose   its pale colour fades into the cheeks (grix_wow_look.feather, the same as Grix's) and is a third weaker;
* cloth  less white sheen, so a red suit stays red at the shoulders; Zip's shirt front is one plain cloth.

Materials and small vertex moves only: no pose, no light, no render time. GOLDCANDLE_TEAM_LOOK=0 turns it off. A part that
can't be applied is skipped and printed; a show never stops for it.
"""
import os

GUESTS = ("zip", "mags", "fenwick")
HAIR = dict(rough=.60, spec=.04)                       # roughness and shine
HAIR_RANGE = {"zip": (.03, .24), "mags": (.06, .55)}   # darkest and lightest strand; a wide low range shows the strands
HAIR_COLOUR = {"zip": (1.0, .29, .0, 1)}               # with that range: red-orange, where the old one went salmon
PALE = .65                                             # share kept of the pale nose and inner-ear colour
BROW_COLOUR = {"zip": (.13, .022, .001, 1), "mags": (.012, .006, .004, 1)}   # Fenwick keeps his white brows
RIDE = 12                                              # rings either side a brow looks for the skin's outermost bump
CLOTH_SHEEN = .35                                      # share of the sheen kept
# Zip's suit (bow-tie pattern): the shirt front is the texture's top right corner (u, v from), its own stripes and the
# wardrobe pass's gold bands on it read as patches; the bow tie, lower on the texture, keeps its gold.
PLAIN_SHIRT = {"zip": dict(u=.74, v=.78, colour=(.72, .70, .62, 1))}
DONE = "GC team look v1"


def on(env=None):
    return str((os.environ if env is None else env).get("GOLDCANDLE_TEAM_LOOK", "1")).strip().lower() not in ("0", "off", "no", "false")


def brow_shape(co, sides=10, smooth=9.0, tall=1.25, deep=.85, tip=.45):
    """grix_look.tube_brows' vertices (rings of `sides` along the brow, then two end points) laid out as one clean brow: the
    middle line followed the bumps of the skin, so its rings folded into each other and showed as a row of beads. The line
    is smoothed, every ring stands square on it, a little taller than deep, full at the nose end and thin at the outer end.
    Other shapes come back as they were."""
    import numpy as np
    co = np.asarray(co, float); rings = (len(co) - 2) // sides
    if rings < 5 or rings * sides + 2 != len(co): return co
    r = co[:rings * sides].reshape(rings, sides, 3); c = r.mean(1)
    radius = float(np.median(np.linalg.norm(r - c[:, None], axis=2)))
    k = np.arange(rings)
    # The bumps it followed are the skin's own (-y is out of the face): the line rides on the outermost of them, not through.
    c = c.copy(); c[:, 1] = [c[max(0, i - RIDE):i + RIDE + 1, 1].min() for i in range(rings)]
    # the ends are carried on past themselves in a straight line, so smoothing doesn't pull them in
    ghost = np.vstack([2 * c[0] - c[rings - 1:0:-1], c, 2 * c[-1] - c[rings - 2::-1]])
    gk = np.arange(len(ghost)) - (rings - 1); w = np.exp(-.5 * ((k[:, None] - gk[None]) / smooth) ** 2); w /= w.sum(1, keepdims=True)
    line = w @ ghost
    t = np.gradient(line, axis=0); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    up = np.array([0, 0, 1.0]) - t * t[:, 2:3]; up /= np.maximum(np.linalg.norm(up, axis=1, keepdims=True), 1e-12)
    out = np.cross(t, up)
    f = k / (rings - 1.0)
    if abs(line[0, 0]) > abs(line[-1, 0]): f = 1 - f                       # 0 at the nose end, 1 at the outer end
    size = radius * (1 - (1 - tip) * f) * np.minimum(1, np.sqrt(np.clip(np.minimum(k, rings - 1 - k) + .6, 0, None) / 3.5))
    ang = 2 * np.pi * np.arange(sides) / sides
    new = line[:, None] + size[:, None, None] * (tall * np.cos(ang)[None, :, None] * up[:, None] + deep * np.sin(ang)[None, :, None] * out[:, None])
    ends = np.array([line[0] - t[0] * radius * .3, line[-1] + t[-1] * radius * .3])
    if np.linalg.norm(co[-2] - c[0]) > np.linalg.norm(co[-1] - c[0]): ends = ends[::-1]
    return np.vstack([new.reshape(-1, 3), ends])


def _bsdf(m):
    return next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m and m.use_nodes else None


def _set(b, **kw):
    for k, v in kw.items():
        s = b.inputs.get(k.replace("_", " "))
        if s is not None and not s.is_linked: s.default_value = v


def _hair(o, gid):
    """The strand texture's brightness goes into HAIR_RANGE (anchor_style.hair_material's Map Range) in the hair colour."""
    out = []
    for m in o.data.materials:
        b = _bsdf(m)
        if b is None or not m.get("grix_hair") or m.get(DONE): continue
        for n in m.node_tree.nodes:
            if n.type == 'MAP_RANGE' and n.data_type == 'FLOAT' and gid in HAIR_RANGE:
                n.inputs['To Min'].default_value, n.inputs['To Max'].default_value = HAIR_RANGE[gid]
            if n.type == 'MIX_RGB' and n.blend_type == 'MULTIPLY' and gid in HAIR_COLOUR and any(l.to_socket == b.inputs["Base Color"] for l in n.outputs[0].links):
                n.inputs[2].default_value = HAIR_COLOUR[gid]
        _set(b, Roughness=HAIR["rough"], Specular_IOR_Level=HAIR["spec"], Coat_Weight=0.0)
        m[DONE] = True; out.append(m.name)
    return out


def _brow(o, gid):
    """Lays one brow tube out cleanly (brow_shape) and gives it the hair's colour with no white sheen."""
    import numpy as np
    me = o.data; n = len(me.vertices)
    if not o.get(DONE):
        keys = me.shape_keys.key_blocks if me.shape_keys else [me.vertices]
        for k in keys:
            data = k.data if me.shape_keys else k
            co = np.empty(n * 3); data.foreach_get("co", co)
            data.foreach_set("co", brow_shape(co.reshape(-1, 3)).ravel())
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.update(); o[DONE] = True
    for m in me.materials:
        b = _bsdf(m)
        if b is None: continue
        c = BROW_COLOUR.get(gid)
        _set(b, Sheen_Weight=.08, Roughness=.7, Specular_IOR_Level=.2)
        if c:
            if "Sheen Tint" in b.inputs: b.inputs["Sheen Tint"].default_value = c
            ramp = next((x for x in m.node_tree.nodes if x.type == 'VALTORGB'), None)
            if ramp:
                ramp.color_ramp.elements[0].color = tuple(v * .5 for v in c[:3]) + (1.0,); ramp.color_ramp.elements[1].color = c
            else: _set(b, Base_Color=c)
    return o.name


def _nose(body):
    import numpy as np, grix_wow_look as W
    me = body.data; a = me.color_attributes.get("GC face pigment")
    if a is None or a.domain != "POINT" or body.get(DONE + " nose"): return None
    n = len(a.data); c = np.empty(n * 4, np.float32); a.data.foreach_get("color", c); c = c.reshape(-1, 4)
    ed = np.empty(len(me.edges) * 2, int); me.edges.foreach_get("vertices", ed)
    c[:, 3] = W.feather(c[:, 3], ed, n) * PALE; a.data.foreach_set("color", c.ravel()); me.update(); body[DONE + " nose"] = True
    return int((c[:, 3] > .05).sum())


def _plain_shirt(nt, b, spec):
    """One plain cloth over the texture's shirt corner, after every other colour pass (weave and folds stay in the bump)."""
    sock = b.inputs["Base Color"]
    if not sock.is_linked: return
    src = sock.links[0].from_socket; new = nt.nodes.new
    uv = new("ShaderNodeUVMap"); sep = new("ShaderNodeSeparateXYZ"); nt.links.new(uv.outputs[0], sep.inputs[0])
    gu, gv, both = (new("ShaderNodeMath") for _ in range(3))
    for n, axis, at in ((gu, 0, spec["u"]), (gv, 1, spec["v"])):
        n.operation = 'GREATER_THAN'; n.inputs[1].default_value = at; nt.links.new(sep.outputs[axis], n.inputs[0])
    both.operation = 'MULTIPLY'; nt.links.new(gu.outputs[0], both.inputs[0]); nt.links.new(gv.outputs[0], both.inputs[1])
    mix = new("ShaderNodeMixRGB"); mix.inputs[2].default_value = spec["colour"]
    nt.links.new(both.outputs[0], mix.inputs[0]); nt.links.new(src, mix.inputs[1]); nt.links.new(mix.outputs[0], sock)
    for n in (uv, sep, gu, gv, both, mix): n.label = DONE


def _cloth(o, gid):
    out = []
    for m in o.data.materials:
        b = _bsdf(m)
        if b is None or m.get(DONE): continue
        nt = m.node_tree
        if not any("Grix midnight wool" in (n.name, n.label) for n in nt.nodes): continue
        s = b.inputs.get("Sheen Weight")
        if s is not None and not s.is_linked: s.default_value *= CLOTH_SHEEN
        if gid in PLAIN_SHIRT: _plain_shirt(nt, b, PLAIN_SHIRT[gid])
        m[DONE] = True; out.append(m.name)
    return out


def apply(rigs):
    """rigs: show_stage's {id: (rig, face)}. Returns what was changed per guest."""
    if not on(): print("TEAM LOOK: off (GOLDCANDLE_TEAM_LOOK=0)", flush=True); return {}
    import bpy
    rep = {}
    for gid in GUESTS:
        pair = (rigs or {}).get(gid); rig = pair[0] if isinstance(pair, (tuple, list)) else pair
        if rig is None: continue
        r = rep[gid] = {}
        for o in bpy.data.objects:
            if o.type != 'MESH' or o.hide_render or not (o.parent == rig or o.find_armature() == rig): continue
            try:
                if o.name.startswith("Grix bushy brow"): r.setdefault("brows", []).append(_brow(o, gid))
                h = _hair(o, gid); c = _cloth(o, gid)
                if h: r["hair"] = h
                if c: r["cloth"] = c
                n = _nose(o)
                if n: r["nose"] = n
            except Exception as e:  # noqa: BLE001 - a look pass never stops a show
                print("TEAM LOOK %s %s skipped: %r" % (gid, o.name, e), flush=True)
    print("TEAM LOOK %s" % rep, flush=True)
    return rep
