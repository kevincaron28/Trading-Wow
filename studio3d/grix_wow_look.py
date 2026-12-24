"""Grix's friendly WoW look (Kevin, Dec 22: shared an in-game goblin picture, "keep wow vibe but still make it
pleasing to look at", then picked the friendly look from the test stills).

Applied to the stage scene after anchor_finish, Grix only, original shapes (no outside models):

* ears: swing each ear up about its own root (14 degrees at the tip), a touch longer and swept back, the
  tip slightly narrower. Done as one extra shape key, so the face keys and lip sync still work. The coin
  earrings move with the ear.
* skin: a small hue turn from lime green toward a warmer yellow-green.
* ear colour: the pink inner-ear pigment turned up toward the camera with the ears and read as a red
  glow at the tips, so the red in that pigment is pulled back toward the skin colour.
* face: a slight sly squint, a little smug and a small one-sided smile, added on top of the animated face.

* hair at the ears: grix_hair_ears.py fades the scalp paint and the lowest hair cards off the raised ear roots and
  ends the glasses' temple arms at the hair line (GOLDCANDLE_GRIX_HAIR_EARS=0 turns just that off).

GOLDCANDLE_WOW_LOOK=0 turns it all off.
"""
import math, os
import numpy as np

EARS = dict(angle=14.0, length=1.06, back=.25, thin=.95)
SKIN_WARM = dict(hue=-.03, saturation=1.0, value=1.0)     # the Dec 22 friendly look: warmer, more yellow
# Dec 24 polish (roadmap P10, P22): next to Mags's forest green, Grix read mustard yellow rather than goblin green in
# every team shot. His hue now turns a little toward olive green and a touch richer; he stays yellower than Mags.
# GOLDCANDLE_GRIX_SKIN=warm brings back the Dec 22 skin.
SKIN_OLIVE = dict(hue=.04, saturation=1.12, value=1.0)
SKIN = SKIN_WARM if os.environ.get("GOLDCANDLE_GRIX_SKIN", "olive").strip().lower() == "warm" else SKIN_OLIVE
EAR_RED = .1          # share of the extra red kept in the ear pigment
FACE = dict(eyeSquintLeft=.42, eyeSquintRight=.42, browDownLeft=.18, browDownRight=.18, Grix_Smug=.3,
            mouthSmileLeft=.12, cheekSquintLeft=.2, cheekSquintRight=.2)
EAR_KEYS = ("l-ear-scale-incr", "r-ear-scale-incr", "l-ear-shape-pointed", "r-ear-shape-pointed")
KEY_NAME = "gc-wow-ears"
SKIN_NODE = "GC wow skin"


def on():
    return os.environ.get("GOLDCANDLE_WOW_LOOK", "1") != "0"


def ear_delta(p, ear, angle=EARS["angle"], length=EARS["length"], back=EARS["back"], thin=EARS["thin"]):
    """Per-vertex move for the ears (plain numpy). p: (n, 3) mesh points (+x left/right, +y behind, +z up);
    ear: bool mask. Each side swings about its root in the x-z plane; + angle lifts the tip."""
    p = np.asarray(p, float); delta = np.zeros_like(p)
    x, y, z = p.T
    for side in (1, -1):
        sel = ear & (np.sign(x) == side)
        if sel.sum() < 4: continue
        ax = np.abs(x[sel]); x0 = np.percentile(ax, 25); x1 = ax.max()
        t = np.clip((ax - x0) / max(x1 - x0, 1e-6), 0, 1); t = t * t * (3 - 2 * t)
        root = np.array([side * x0, np.median(y[sel]), np.percentile(z[sel], 45)])
        r0 = p[sel] - root; r = r0.copy()
        r[:, 2] *= 1 - (1 - thin) * t
        a = side * math.radians(angle) * t; ca, sa = np.cos(a), np.sin(a)
        nx = r[:, 0] * ca - r[:, 2] * sa; nz = r[:, 0] * sa + r[:, 2] * ca
        k = 1 + (length - 1) * t
        new = np.stack([nx * k, r[:, 1], nz * k], 1)
        new[:, 1] += back * t * np.abs(new[:, 0])
        delta[sel] = new - r0
    return delta


def smooth(delta, edges, rounds=4):
    """Blend the move into the neighbours along mesh edges so the ear root has no crease."""
    delta = np.array(delta, float); edges = np.asarray(edges, int).reshape(-1, 2)
    for _ in range(rounds):
        acc = np.zeros_like(delta); cnt = np.zeros(len(delta))
        np.add.at(acc, edges[:, 0], delta[edges[:, 1]]); np.add.at(acc, edges[:, 1], delta[edges[:, 0]])
        np.add.at(cnt, edges[:, 0], 1); np.add.at(cnt, edges[:, 1], 1)
        nb = acc / np.maximum(cnt, 1)[:, None]
        m = (np.linalg.norm(delta, axis=1) > 0) | (np.linalg.norm(nb, axis=1) > 0)
        delta[m] = .5 * delta[m] + .5 * nb[m]
    return delta


def calm_red(colors, ear, keep=None):
    """Pull red above green back toward the skin on the ear vertices (RGBA rows)."""
    keep = EAR_RED if keep is None else keep
    c = np.array(colors, float)
    r, g = c[ear, 0], c[ear, 1]
    extra = np.maximum(r - g, 0)
    c[ear, 0] = r - extra * (1 - keep)
    return c


def face_value(value, offset):
    return max(0.0, min(1.0, value + offset))


# ---- Blender part ----
def _body(rig):
    import bpy
    best = None
    for o in bpy.data.objects:
        if o.type == "MESH" and o.parent == rig and o.data.shape_keys and "grix-goblin" in o.data.shape_keys.key_blocks:
            if best is None or len(o.data.vertices) > len(best.data.vertices): best = o
    return best


def _co(me, k):
    a = np.empty(len(me.vertices) * 3); k.data.foreach_get("co", a); return a.reshape(-1, 3)


def _ears(body):
    import bpy
    me = body.data; kb = me.shape_keys.key_blocks
    if KEY_NAME in kb: return 0
    base = _co(me, kb[0]); mixed = base.copy()
    for k in kb[1:]:
        if k.value and not k.mute: mixed += k.value * (_co(me, k) - _co(me, k.relative_key))
    ear = np.zeros(len(base), bool)
    for n in EAR_KEYS:
        if n in kb: ear |= np.linalg.norm(_co(me, kb[n]) - _co(me, kb[n].relative_key), axis=1) > 1e-4
    if ear.sum() < 20: print("WOW LOOK ears skipped: no ear keys", flush=True); return 0
    ed = np.empty(len(me.edges) * 2, int); me.edges.foreach_get("vertices", ed)
    delta = smooth(ear_delta(mixed, ear), ed)
    if not np.isfinite(delta).all(): raise RuntimeError("Nonfinite ear move")
    nk = body.shape_key_add(name=KEY_NAME, from_mix=False)
    nk.data.foreach_set("co", (base + delta).ravel()); nk.value = 1.0
    for o in bpy.data.objects:   # earrings hang from the ear: move them with the nearest ear points
        if o.type == "MESH" and o.parent == body.parent and "earring" in o.name.lower():
            v = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
            d2 = np.linalg.norm(mixed - v.mean(0), axis=1); d2[~ear] = 1e9
            o.data.vertices.foreach_set("co", (v + delta[np.argsort(d2)[:12]].mean(0)).ravel()); o.data.update()
    if "GC face pigment" in me.color_attributes:
        ca = me.color_attributes["GC face pigment"]
        if ca.domain == "POINT":
            c = np.empty(len(me.vertices) * 4); ca.data.foreach_get("color", c)
            ca.data.foreach_set("color", calm_red(c.reshape(-1, 4), ear).ravel())
    print("WOW LOOK ears: %d verts, max move %.3f" % (int(ear.sum()), float(np.linalg.norm(delta, axis=1).max())), flush=True)
    return int(ear.sum())


def _skin(body):
    done = 0
    for m in body.data.materials:
        if not m or not m.use_nodes or SKIN_NODE in m.node_tree.nodes: continue
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None or not bsdf.inputs["Base Color"].links: continue
        src = bsdf.inputs["Base Color"].links[0].from_socket
        hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.name = SKIN_NODE
        hsv.inputs["Hue"].default_value = .5 + SKIN["hue"]
        hsv.inputs["Saturation"].default_value = SKIN["saturation"]; hsv.inputs["Value"].default_value = SKIN["value"]
        nt.links.new(src, hsv.inputs["Color"])
        out = hsv.outputs["Color"]
        if SKIN is SKIN_OLIVE and "GC face pigment" in body.data.color_attributes:
            # Dec 24: the olive turn kept off the peach nose and pink inner ears (the first test turned the nose
            # yellow-green): where the face pigment is, the colour before the turn shows through.
            vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "GC face pigment"; vc.name = SKIN_NODE + " pigment"
            mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.name = SKIN_NODE + " keep pigment"
            nt.links.new(vc.outputs["Alpha"], mix.inputs["Factor"])
            nt.links.new(out, mix.inputs[6]); nt.links.new(src, mix.inputs[7])
            out = mix.outputs[2]
        nt.links.new(out, bsdf.inputs["Base Color"])
        done += 1
        break   # the first material is the skin
    return done


def _face(body):
    import show_react
    sk = body.data.shape_keys; kb = sk.key_blocks; n = 0
    for name, off in FACE.items():
        if name not in kb: continue
        fc = show_react._shape_fcurve(sk, name)
        if fc is not None and len(fc.keyframe_points):
            for kp in fc.keyframe_points:
                v = face_value(kp.co[1], off); d = v - kp.co[1]
                kp.co[1] = v; kp.handle_left[1] += d; kp.handle_right[1] += d
            fc.update()
        else:
            kb[name].value = face_value(kb[name].value, off)
        n += 1
    return n


PIGMENT_SOFTEN = 8      # smoothing passes on the face pigment's strength (Dec 23 polish)


def feather(alpha, edges, n, passes=PIGMENT_SOFTEN):
    """The face pigment's strength (per vertex), smoothed over the mesh's edges `passes` times, half its own value and half
    its neighbours' mean each pass. Dec 23 polish: the peach nose went from 0 to 0.8 across one ring of edges, so in close
    shots it read as a separate beige piece stuck on the face; it now fades into the cheeks and brow over a few rings and
    keeps its colour in the middle."""
    import numpy as np
    s = np.asarray(alpha, float).copy(); e = np.asarray(edges, int).reshape(-1, 2)
    if not len(e) or passes <= 0: return s
    deg = np.bincount(e.ravel(), minlength=n).astype(float)
    for _ in range(int(passes)):
        acc = np.zeros(n); np.add.at(acc, e[:, 0], s[e[:, 1]]); np.add.at(acc, e[:, 1], s[e[:, 0]])
        s = .5 * s + .5 * np.where(deg > 0, acc / np.maximum(deg, 1), s)
    return s


def _soft_pigment(body):
    """Feathers the edge of Grix's peach nose and pink inner ears (feather); GOLDCANDLE_SOFT_NOSE=0 off."""
    import os, numpy as np
    if os.environ.get("GOLDCANDLE_SOFT_NOSE", "1") == "0": return None
    me = body.data; a = me.color_attributes.get("GC face pigment")
    if a is None or a.domain != "POINT": return None
    n = len(a.data); c = np.empty(n * 4, np.float32); a.data.foreach_get("color", c); c = c.reshape(-1, 4)
    ed = np.empty(len(me.edges) * 2, int); me.edges.foreach_get("vertices", ed)
    s = feather(c[:, 3], ed, n)
    before = int((c[:, 3] > .05).sum()); c[:, 3] = s
    a.data.foreach_set("color", c.ravel()); me.update()
    return dict(before=before, after=int((s > .05).sum()))


def apply(rigs):
    """rigs: show_stage's {id: (rig, face)}."""
    if not on(): print("WOW LOOK off", flush=True); return {}
    pair = (rigs or {}).get("grix")
    rig = pair[0] if isinstance(pair, (tuple, list)) else pair
    body = _body(rig) if rig else None
    if body is None: print("WOW LOOK skipped: no Grix", flush=True); return {}
    out = dict(ears=_ears(body), skin=_skin(body), face=_face(body))
    try: out["soft_nose"] = _soft_pigment(body)
    except Exception as e: print("SOFT NOSE skipped:", e, flush=True)
    try:   # hair and glasses at the raised ears (grix_hair_ears.py, ROADMAP A7); GOLDCANDLE_GRIX_HAIR_EARS=0 off
        import grix_hair_ears
        out["hair_ears"] = grix_hair_ears.apply(body, KEY_NAME)
    except Exception as e: print("HAIR EARS skipped:", e, flush=True)
    print("WOW LOOK grix", out, flush=True)
    return out
