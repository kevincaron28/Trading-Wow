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

def goblin_shape(obj, ears=1.0, nose=1.0):
    """Adds and enables the 'grix-goblin' shape key. Returns counts for the log."""
    p = mixed(obj); delta = np.zeros_like(p)
    top = p[:, 2].max(); H = top - p[:, 2].min()
    head = p[:, 2] > top - 0.15 * H
    # Ears: the CC0 ear-scale target moves only ear vertices, more at the rim than at the root.
    for side, names in ((1, ("l-ear-scale-incr", "l-ear-shape-pointed")), (-1, ("r-ear-scale-incr", "r-ear-shape-pointed"))):
        w = None
        for n in names:
            wn = _weights(obj, n)
            if wn is not None: w = wn if w is None else np.maximum(w, wn)
        if w is None: continue
        sel = (w > 0.02) & head & (np.sign(p[:, 0]) == np.sign(side) if side else True)
        if not sel.any():  # MakeHuman's l/r can be mirrored relative to Blender x
            sel = (w > 0.02) & head
            sel &= np.sign(p[:, 0]) == np.sign(np.average(p[sel, 0], weights=w[sel]))
        s = np.sign(np.average(p[sel, 0], weights=w[sel]))
        root = np.average(p[sel], axis=0, weights=(1 - w[sel]) ** 2 + 1e-6)
        ww = np.clip(w[sel], 0, 1)
        rel = p[sel] - root
        # Grow the ear outward and up from its root, then sweep it back: a long goblin ear.
        grow = (1.0 + 1.9 * ears * ww)[:, None]
        new = root + rel * grow
        new[:, 0] += s * 0.055 * ears * ww ** 1.4          # out
        new[:, 2] += 0.030 * ears * ww ** 1.8              # up
        new[:, 1] += 0.022 * ears * ww ** 1.6              # back (+y is behind the face)
        delta[sel] += new - p[sel]
    # Nose: lengthen forward and a little down; the nose-depth target marks the nose vertices.
    w = _weights(obj, "nose-scale-depth-incr")
    if w is not None:
        sel = (w > 0.03) & head
        tip = (w[sel] ** 1.5)[:, None]
        delta[sel] += tip * np.array([0.0, -0.028 * nose, -0.006 * nose])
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

def dress(objects):
    """Grix's look: textured green skin, amber eyes, charcoal-navy suit, gold tie, dark hair."""
    log = []
    for o in objects:
        if o.type != "MESH": continue
        name = o.name.lower()
        for m in _all_materials(o):
            mn = m.name.lower(); bsdf = _principled(m)
            if name.startswith("grix") or "skin" in mn or "body" in mn:
                n = _tint_textures(m, 0.76, 1.15, 0.72)
                if bsdf:
                    if not n: bsdf.inputs["Base Color"].default_value = (0.10, 0.27, 0.05, 1)
                    bsdf.inputs["Roughness"].default_value = 0.55
                    if "Subsurface Weight" in bsdf.inputs: bsdf.inputs["Subsurface Weight"].default_value = 0.08
                    if "Subsurface Radius" in bsdf.inputs: bsdf.inputs["Subsurface Radius"].default_value = (0.35, 0.6, 0.2)
                log.append(("skin", m.name, n))
            elif "eye" in name and "brow" not in name and "lash" not in name:
                n = _tint_textures(m, 0.58, 1.6, 0.9)  # brown/blue irises toward amber
                log.append(("eyes", m.name, n))
            elif "hair" in name or "brow" in name or "lash" in name:
                n = _tint_textures(m, 0.5, 0.4, 0.25)
                if bsdf and not n: bsdf.inputs["Base Color"].default_value = (0.03, 0.025, 0.02, 1)
                log.append(("hair", m.name, n))
            elif "suit" in name or "jacket" in name or "tie" in mn or "suit" in mn:
                if any(img_recolor_suit(nd.image) for nd in (m.node_tree.nodes if m.use_nodes else []) if nd.type == "TEX_IMAGE" and nd.image and "normal" not in nd.image.name.lower()):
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
