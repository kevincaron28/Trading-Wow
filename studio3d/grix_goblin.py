"""Grix GoldCandle v2: turn ChatGPT's MPFB base (studio3d/create_grix_mpfb.py) into a clear goblin.

ChatGPT's Dec 17 review: "the character still reads as a green human with small pointed ears; the
suit and backdrop need art direction, and the shoulder pose needs rigging". Next steps it listed:
"original goblin silhouette and ears, more expressive brows and eyes, deliberate dark tailored
wardrobe, seated pose/upper-body rig". This module does those steps with original geometry:

* goblin_shape(): one extra MPFB shape key built from the CC0 ear and nose targets' own vertex
  weights: long swept-back ears, a long pointed nose, a heavier brow. Loaded before clothes,
  eyes and hair, so MPFB fits them to the new head.
* add_rig() / anchor_pose(): MPFB's own default rig; arms lowered from the T-pose to rest on the
  desk, shoulders relaxed, head slightly forward.
* dress(): green skin from MPFB's textured skin (hue shift, keeps pores and shading), amber eyes,
  charcoal-navy suit, gold tie, white shirt, dark slicked hair.
Nothing here uses game assets; MPFB core assets and targets are CC0.
"""
import math
import bpy
import numpy as np
from mathutils import Vector, Quaternion, Matrix

def _coords(mesh, key=None):
    kb = mesh.shape_keys.key_blocks[key] if key else None
    arr = np.empty(len(mesh.vertices) * 3, dtype=np.float64)
    (kb.data if kb else mesh.vertices).foreach_get("co", arr)
    return arr.reshape(-1, 3)

def mixed(obj):
    """Vertex positions with every current shape key value applied (no modifiers)."""
    me = obj.data; keys = me.shape_keys.key_blocks
    base = _coords(me, keys[0].name); out = base.copy()
    for kb in keys[1:]:
        if kb.value and not kb.mute:
            out += kb.value * (_coords(me, kb.name) - _coords(me, kb.relative_key.name))
    return out

def _weights(obj, key):
    keys = obj.data.shape_keys.key_blocks
    if key not in keys: return None
    d = np.linalg.norm(_coords(obj.data, key) - _coords(obj.data, keys[key].relative_key.name), axis=1)
    return d / d.max() if d.max() > 0 else None

def _smooth(me, delta, iters):
    """Average each moved vertex's offset with its neighbours, so shaped areas blend into the head."""
    e = np.empty(len(me.edges) * 2, dtype=np.int64); me.edges.foreach_get("vertices", e); e = e.reshape(-1, 2)
    moved = np.linalg.norm(delta, axis=1) > 1e-6
    keep = moved.copy()
    for _ in range(2):  # let the smoothing reach a 2-ring around shaped areas
        grow = keep.copy(); grow[e[keep[e[:, 0]], 1]] = True; grow[e[keep[e[:, 1]], 0]] = True; keep = grow
    for _ in range(iters):
        acc = np.zeros_like(delta); cnt = np.zeros(len(delta))
        np.add.at(acc, e[:, 0], delta[e[:, 1]]); np.add.at(acc, e[:, 1], delta[e[:, 0]])
        np.add.at(cnt, e[:, 0], 1); np.add.at(cnt, e[:, 1], 1)
        avg = acc / np.maximum(cnt, 1)[:, None]
        delta = np.where(keep[:, None], 0.5 * delta + 0.5 * avg, delta)
    return delta

def goblin_shape(obj, ears=1.0, nose=1.0):
    """Adds and enables the 'grix-goblin' shape key. Returns counts for the log."""
    p = mixed(obj); delta = np.zeros_like(p)
    top = p[:, 2].max(); H = top - p[:, 2].min()
    head = p[:, 2] > top - 0.15 * H
    # Ears: the CC0 ear targets mark which vertices are ear. Each ear vertex moves by how far it
    # already sticks out from the skull (t), so the root stays on the head and the rim stretches
    # into one long blade that sweeps out, up and back. Smooth by construction (no spikes).
    w = None
    for n in ("l-ear-shape-pointed", "r-ear-shape-pointed", "l-ear-scale-incr", "r-ear-scale-incr"):
        wn = _weights(obj, n)
        if wn is not None: w = wn if w is None else np.maximum(w, wn)
    if w is not None:
        cand = (w > 0.04) & head
        for s in (1, -1):
            sel = cand & (np.sign(p[:, 0]) == s)
            if sel.sum() < 20: continue
            ax = np.abs(p[sel, 0]); x0 = np.percentile(ax, 30); x1 = ax.max()
            t = np.clip((ax - x0) / max(x1 - x0, 1e-6), 0, 1) ** 1.2
            z = p[sel, 2]; zc = np.percentile(z, 40); z1 = z.max()
            tip = np.clip((z - zc) / max(z1 - zc, 1e-6), 0, 1)
            d = np.zeros((int(sel.sum()), 3))
            d[:, 0] = s * 0.100 * ears * t * (0.45 + 0.55 * tip)  # out: long, mostly sideways
            d[:, 2] = 0.022 * ears * t * tip                       # a little up at the tip
            d[:, 1] = 0.034 * ears * t * (0.3 + 0.7 * tip)         # back (+y is behind the face)
            delta[sel] += d; print(f"GOBLIN ear side {s}: {int(sel.sum())} vertices, skull x {x0:.3f}, tip x {x1:.3f}", flush=True)
    # Nose: the nose-depth target marks the nose; the most forward part (the tip) moves the most.
    w = _weights(obj, "nose-scale-depth-incr")
    if w is not None:
        sel = (w > 0.02) & head
        fwd = -p[sel, 1]; f = np.clip((fwd - fwd.min()) / max(np.ptp(fwd), 1e-6), 0, 1) ** 2
        k = (f * np.sqrt(w[sel]))[:, None]
        delta[sel] += k * np.array([0.0, -0.030 * nose, 0.009 * nose])
    # Sculpt the brow ridge and upper cheek using each eye target as an anatomical
    # landmark. Localized smooth offsets preserve the eyelid rim and lip region.
    for side, sign in (("l", 1), ("r", -1)):
        ew = _weights(obj, side + "-eye-scale-incr")
        if ew is None: continue
        sel = (ew > 0.23) & head
        if sel.sum() < 12: continue
        eye = np.average(p[sel], axis=0, weights=ew[sel])
        # Targets may differ by side; use the measured x rather than guessing.
        ex, ey, ez = eye
        x, y, z = p.T
        front = np.clip((ey + 0.012 - y) / 0.026, 0, 1)
        brow = np.exp(-((x-ex)/0.030)**2-((z-(ez+0.028))/0.013)**2) * front * head
        cheek = np.exp(-((x-ex*1.20)/0.024)**2-((z-(ez-0.038))/0.021)**2) * front * head
        delta[:, 1] -= 0.010 * brow + 0.006 * cheek
        delta[:, 2] += 0.004 * brow
        print(f"ART V4 {side} eye landmark {eye.tolist()}", flush=True)
    delta = _smooth(obj.data, delta, 5)
    me = obj.data
    if "grix-goblin" in me.shape_keys.key_blocks:
        obj.shape_key_remove(me.shape_keys.key_blocks["grix-goblin"])
    kb = obj.shape_key_add(name="grix-goblin", from_mix=False)
    base = _coords(me, me.shape_keys.key_blocks[0].name)
    kb.data.foreach_set("co", (base + delta).ravel())
    kb.value = 1.0
    moved = int((np.linalg.norm(delta, axis=1) > 1e-5).sum())
    print(f"GOBLIN shape: {moved} vertices moved, max {np.linalg.norm(delta, axis=1).max():.4f} m", flush=True)
    return moved

def add_rig(HumanService, obj):
    """MPFB's built-in default rig, added before clothes so MPFB rigs the clothes too."""
    for name in ("add_builtin_rig",):
        fn = getattr(HumanService, name, None)
        if fn:
            try:
                rig = fn(obj, "default", import_weights=True)
            except TypeError:
                rig = fn(obj, "default")
            print("RIG", rig.name if rig else None, flush=True)
            return rig
    print("RIG unavailable; HumanService has", [m for m in dir(HumanService) if "rig" in m.lower()], flush=True)
    return None

def _aim(rig, bone, direction):
    """Rotate a pose bone (in armature space) so it points along direction."""
    pb = rig.pose.bones.get(bone)
    if pb is None: return False
    bpy.context.view_layer.update()
    m = pb.matrix.copy(); head = m.translation.copy()
    cur = (pb.tail - pb.head).normalized()
    r = cur.rotation_difference(Vector(direction).normalized()).to_matrix().to_4x4()
    pb.matrix = Matrix.Translation(head) @ r @ Matrix.Translation(-head) @ m
    bpy.context.view_layer.update()
    return True

def anchor_pose(rig):
    """Seated news-anchor pose: arms down along the body, forearms forward onto the desk."""
    if rig is None: return []
    names = [b.name for b in rig.pose.bones]
    print("BONES", names[:80], flush=True)
    done = []
    for side, s in (("L", 1), ("R", -1)):
        # MakeHuman default rig: +x is the character's left in Blender after MPFB import.
        for bone, d in ((f"upperarm01.{side}", (0.18 * s, -0.10, -1.0)),
                        (f"lowerarm01.{side}", (0.10 * s, -1.0, -0.12)),
                        (f"wrist.{side}", (-0.20 * s, -1.0, -0.05))):
            if _aim(rig, bone, d): done.append(bone)
    for bone, d in (("neck01", (0, -0.12, 1.0)), ("head", (0, -0.06, 1.0))):
        if _aim(rig, bone, d): done.append(bone)
    # Goblin proportions: a bigger head on narrower shoulders.
    hb = rig.pose.bones.get("head")
    if hb: hb.scale = (1.14, 1.14, 1.14); done.append("head-scale")
    for side in ("L", "R"):
        cb = rig.pose.bones.get(f"clavicle.{side}")
        if cb: cb.scale = (0.9, 0.9, 0.9); done.append(cb.name)
    print("POSED", done, flush=True)
    return done

def _principled(mat):
    return next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if mat and mat.use_nodes else None

def _tint_textures(mat, hue, sat, val):
    """Insert a hue/saturation node after each colour texture feeding the shader."""
    nt = mat.node_tree; n = 0
    for link in list(nt.links):
        src = link.from_node
        if src.type == "TEX_IMAGE" and link.to_socket.name in ("Base Color", "Color", "Subsurface Color", "Color1", "Color2", "A"):
            if src.image and any(k in src.image.name.lower() for k in ("normal", "bump", "rough", "spec", "displace", "ao")): continue
            hs = nt.nodes.new("ShaderNodeHueSaturation")
            hs.inputs["Hue"].default_value = hue; hs.inputs["Saturation"].default_value = sat; hs.inputs["Value"].default_value = val
            nt.links.new(src.outputs["Color"], hs.inputs["Color"]); nt.links.new(hs.outputs["Color"], link.to_socket); n += 1
    return n

def _all_materials(obj):
    return [s.material for s in obj.material_slots if s.material]

def img_recolor_suit(img):
    """Recolour a suit texture atlas in place: grey cloth -> charcoal navy, colourful tie -> gold,
    white shirt kept. Works on pixels, so it does not depend on the atlas layout."""
    if img is None or img.size[0] == 0: return False
    px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32); img.pixels.foreach_get(px)
    a = px.reshape(-1, 4); rgb = a[:, :3]
    mx = rgb.max(1); mn = rgb.min(1); sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    tie = sat > 0.22
    shirt = (~tie) & (lum > 0.78)
    cloth = ~(tie | shirt)
    gold = np.array([0.80, 0.50, 0.10], dtype=np.float32); navy = np.array([0.045, 0.06, 0.11], dtype=np.float32)
    rgb[tie] = gold * (0.55 + 0.6 * lum[tie, None])
    rgb[cloth] = navy * (0.55 + 1.1 * lum[cloth, None])
    a[:, :3] = rgb; img.pixels.foreach_set(a.ravel()); img.update()
    try: img.pack()
    except Exception: pass
    print("SUIT ATLAS", img.name, "tie px", int(tie.sum()), "shirt px", int(shirt.sum()), "cloth px", int(cloth.sum()), flush=True)
    return True

def _skin_detail(m, bsdf):
    """Procedural (original, no textures) skin: mottled olive tones and fine pore bump."""
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 18.0; nz.inputs["Detail"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.033, 0.080, 0.017, 1); ramp.color_ramp.elements[1].color = (0.078, 0.17, 0.035, 1)
    pores = nt.nodes.new("ShaderNodeTexNoise"); pores.inputs["Scale"].default_value = 260.0; pores.inputs["Detail"].default_value = 2.0
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.22; bump.inputs["Distance"].default_value = 0.0008
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"]); nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    # Cavity shading from mesh curvature: darker creases (eye sockets, nostrils, mouth corners, ear folds)
    # and lighter ridges, so the face reads as sculpted goblin skin instead of flat plastic.
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    cav = nt.nodes.new("ShaderNodeValToRGB")
    cav.color_ramp.elements[0].position = 0.42; cav.color_ramp.elements[0].color = (0.35, 0.33, 0.30, 1)
    cav.color_ramp.elements[1].position = 0.56; cav.color_ramp.elements[1].color = (1.12, 1.12, 1.05, 1)
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 0.22
    nt.links.new(geo.outputs["Pointiness"], cav.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mul.inputs[6]); nt.links.new(cav.outputs["Color"], mul.inputs[7])
    nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(tc.outputs["Object"], pores.inputs["Vector"]); nt.links.new(pores.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

def dress(objects):
    """Grix's look: textured green skin, amber eyes, charcoal-navy suit, gold tie, dark hair."""
    log = []
    for o in objects:
        if o.type != "MESH": continue
        is_base = bool(o.data.shape_keys and "viseme_PP" in o.data.shape_keys.key_blocks)
        for m in _all_materials(o):
            mn = m.name.lower(); bsdf = _principled(m)
            kind = ("suit" if any(k in mn for k in ("suit", "jacket", "tie")) else
                    "eyes" if any(k in mn for k in ("high-poly", "low-poly", "eye")) and "brow" not in mn and "lash" not in mn else
                    "hair" if any(k in mn for k in ("hair", "short0", "brow", "lash")) else
                    "teeth" if any(k in mn for k in ("teeth", "tongue")) else
                    "skin" if is_base or "skin" in mn else "other")
            if kind == "skin":
                n = _tint_textures(m, 0.76, 1.15, 0.72)
                if bsdf:
                    if not n: _skin_detail(m, bsdf)
                    bsdf.inputs["Roughness"].default_value = 0.6
                    if "Subsurface Weight" in bsdf.inputs: bsdf.inputs["Subsurface Weight"].default_value = 0.05
                    if "Subsurface Radius" in bsdf.inputs: bsdf.inputs["Subsurface Radius"].default_value = (0.35, 0.6, 0.2)
                log.append(("skin", m.name, n))
            elif kind == "eyes":
                n = _tint_textures(m, 0.58, 1.6, 0.9)  # brown/blue irises toward amber
                log.append(("eyes", m.name, n))
            elif kind == "hair":
                n = _tint_textures(m, 0.5, 0.4, 0.25)
                if bsdf and not n: bsdf.inputs["Base Color"].default_value = (0.03, 0.025, 0.02, 1)
                log.append(("hair", m.name, n))
            elif kind == "suit":
                if any(img_recolor_suit(nd.image) for nd in (m.node_tree.nodes if m.use_nodes else []) if nd.type == "TEX_IMAGE" and nd.image and not any(k in nd.image.name.lower() for k in ("normal", "bump", "_nm", "rough", "spec", "disp"))):
                    log.append(("suit-atlas", m.name, 1))
                elif "tie" in mn:
                    for nd in [x for x in m.node_tree.nodes if x.type == "TEX_IMAGE"]: m.node_tree.nodes.remove(nd)
                    if bsdf:
                        bsdf.inputs["Base Color"].default_value = (0.75, 0.42, 0.06, 1)
                        bsdf.inputs["Metallic"].default_value = 0.35; bsdf.inputs["Roughness"].default_value = 0.35
                    log.append(("tie", m.name, 0))
                elif "shirt" in mn:
                    log.append(("shirt", m.name, 0))
                else:
                    n = _tint_textures(m, 0.62, 0.9, 0.22)  # dark navy, pinstripes kept faintly
                    if bsdf and not n: bsdf.inputs["Base Color"].default_value = (0.02, 0.03, 0.06, 1)
                    log.append(("suit", m.name, n))
    print("DRESS", log, flush=True)
    return log
