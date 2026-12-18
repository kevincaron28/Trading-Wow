"""GoldCandle art-only tailoring and resting hands.

Operates on a fresh MPFB rig and its already-fitted CC0 formal suit. Does not
add geometry/assets, alter facial shape keys, keyframe anything, or touch the
newsroom cameras. Call after grix_goblin.anchor_pose(), before the .blend save.
"""
import math
import re

import bpy
from mathutils import Matrix, Vector

_FINGER = re.compile(r"^finger([1-5])-([1-3])\.([LR])$")
_ART_GROUP = "Grix tailored shoulder blend"
_ART_MODIFIER = "Grix tailored shoulder correction"
# A topology-changing modifier ahead of the armature invalidates ORCO smoothing.
_SAFE_PRE_ARMATURE = {"ARMATURE", "CAST", "DISPLACE", "LATTICE", "SHRINKWRAP",
                       "SIMPLE_DEFORM", "SMOOTH", "CORRECTIVE_SMOOTH", "WAVE",
                       "HOOK", "MESH_DEFORM", "SURFACE_DEFORM", "WARP", "SKEW"}


def _aim(rig, name, direction):
    """Aim a pose bone in armature coordinates, preserving its location/scale."""
    pb = rig.pose.bones.get(name)
    if pb is None:
        return False
    bpy.context.view_layer.update()
    forward = pb.tail - pb.head
    target = Vector(direction)
    if forward.length < 1e-8 or target.length < 1e-8:
        return False
    pivot = pb.head.copy()
    rotate = forward.normalized().rotation_difference(target.normalized()).to_matrix().to_4x4()
    pb.matrix = Matrix.Translation(pivot) @ rotate @ Matrix.Translation(-pivot) @ pb.matrix
    bpy.context.view_layer.update()
    return True


def _level_palm(rig, side, sign):
    """Roll the wrist around its own axis until the finger-root span is level.

    MPFB's stock T-pose hands can retain a near-vertical palm when the wrist
    direction is aimed at the desk. Index-to-pinky span should point outwards,
    keeping the thumb/index inward on either hand. Use measured anatomy and a
    bounded roll; never displace or rescale a bone.
    """
    wrist = rig.pose.bones.get(f"wrist.{side}")
    index = rig.pose.bones.get(f"finger2-1.{side}")
    pinky = rig.pose.bones.get(f"finger5-1.{side}")
    if wrist is None or index is None or pinky is None:
        return None
    bpy.context.view_layer.update()
    axis = wrist.tail - wrist.head
    span = pinky.head - index.head
    if axis.length < 1e-8:
        return None
    axis.normalize()
    span -= axis * span.dot(axis)
    target = Vector((0, 0, 1)).cross(axis) * sign
    if span.length < 1e-6 or target.length < 1e-6:
        return None
    span.normalize()
    target.normalize()
    angle = math.atan2(axis.dot(span.cross(target)), span.dot(target))
    # Treat palm roll as art posture, not a motion cue. The measured MPFB
    # model requires ~74 degrees. Limit to 95 to avoid unnatural 180deg flips
    # on an unexpected rig and log the remaining endpoint clearance.
    limit = math.radians(95.0)
    angle = max(-limit, min(limit, angle))
    from mathutils import Quaternion
    pivot = wrist.head.copy()
    rotation = Quaternion(axis, angle).to_matrix().to_4x4()
    wrist.matrix = Matrix.Translation(pivot) @ rotation @ Matrix.Translation(-pivot) @ wrist.matrix
    bpy.context.view_layer.update()
    return math.degrees(angle)


def _soft_fingers(rig, side):
    """Keep natural finger fan; set only a mild downwards arc in a desk-rest pose."""
    count = 0
    bones = sorted(((int(m[1]), int(m[2]), b.name)
                    for b in rig.pose.bones if (m := _FINGER.fullmatch(b.name))
                    and m[3] == side), key=lambda p: (p[0], p[1]))
    for digit, segment, name in bones:
        pb = rig.pose.bones[name]
        direction = (pb.tail - pb.head).normalized()
        xy = Vector((direction.x, direction.y, 0))
        if xy.length < 1e-6:
            continue  # retain rest pose on any unexpected nearly-vertical digit
        xy.normalize()
        # First digit is most likely the MPFB thumb; retain its naturally
        # sideways orientation. Fingers 2–5 make a modest, relaxed curl.
        z = (max(-0.055, min(0.075, direction.z)) if digit == 1
             else (-0.025, -0.075, -0.12)[segment - 1])
        xy *= math.sqrt(max(0, 1 - z * z))
        xy.z = z
        count += _aim(rig, name, xy)
    return count


def _hand_floor(rig, side):
    """Lowest finger endpoint relative to the wrist tail (armature metres)."""
    wrist = rig.pose.bones.get(f"wrist.{side}")
    fingers = [b for b in rig.pose.bones
               if (m := _FINGER.fullmatch(b.name)) and m[3] == side]
    if wrist is None or not fingers:
        return None
    return float(min(min(b.head.z, b.tail.z) for b in fingers) - wrist.tail.z)


def rest_hands(rig):
    """Static art pose only. The shared performance driver can still animate it.

    Claude's placement puts the lower wrist tail 5 cm above the desk after a
    2x host scale. Target a finger endpoint floor of -1.8 cm before scaling
    to leave ~1.4 cm for finger thickness at the desk. No world/desk coordinates
    are changed here and endpoint clearance is not a mesh collision proof.
    """
    if rig is None:
        return {}
    report = {}
    for side, sign in (("L", 1), ("R", -1)):
        # Forearms turn inward instead of splaying sideways. Preserve current
        # upper-arm/clavicle posture to avoid introducing new shoulder creases.
        _aim(rig, f"lowerarm01.{side}", (-0.12 * sign, -1.0, -0.035))  # flatter, so the forearm lies along the desk
        finger_count = 0
        floor = None
        roll_total = 0.0
        # Adjust palm lift iteratively only if bone-endpoint clearance requires it.
        # Bounded to a shallow angle; an unsupported rig logs a warning instead.
        for tilt in (0.025, 0.055, 0.085, 0.115):
            if not _aim(rig, f"wrist.{side}", (-0.22 * sign, -1.0, tilt)):
                break
            roll = _level_palm(rig, side, sign)
            if roll is not None:
                roll_total += roll
            finger_count = _soft_fingers(rig, side)
            floor = _hand_floor(rig, side)
            if floor is None or floor >= -0.018:
                break
        report[side] = {"finger_bones": finger_count, "palm_roll_deg": round(roll_total, 2),
                        "relative_floor_m": None if floor is None else round(floor, 4),
                        "endpoint_clearance_ok": floor is not None and floor >= -0.018}
    print("GRIX REST HANDS", report, flush=True)
    return report


def _is_suit(obj):
    """Only operate on the fitted formal garment, not skin, hair or eye meshes."""
    tokens = ("suit", "jacket", "blazer", "coat", "tie")
    return (obj.type == "MESH" and
            any(token in name.lower() for token in tokens
                for name in [obj.name] +
                [s.material.name for s in obj.material_slots if s.material]))


def _shoulder_field(obj, rig):
    """Joint-local taper for cloth correction in native armature metres."""
    group_indices = {g.index: (0.35 if g.name.startswith("upperarm02.") else 1.0)
                     for g in obj.vertex_groups
                     if g.name.startswith(("clavicle.", "shoulder", "upperarm01.", "upperarm02."))}
    shoulder_points = []
    for side in ("L", "R"):
        bone = rig.data.bones.get(f"upperarm01.{side}")
        shoulder = rig.data.bones.get(f"shoulder01.{side}")
        if bone is not None:
            # Anatomical joint centres are INSIDE the shoulder. The formal
            # CC0 garment lies roughly 0.10–0.15 m outside those centres;
            # the former 0.055 m joint radius selected no garment vertices.
            radius = max(0.14, (bone.length + (shoulder.length if shoulder else 0.0)) * 0.95)
            shoulder_points.append((bone.head_local.copy(), radius))
            if shoulder is not None:
                shoulder_points.append((shoulder.head_local.lerp(shoulder.tail_local, 0.65),
                                        radius * 0.84))
    if not shoulder_points or not group_indices:
        return {}
    xf = rig.matrix_world.inverted() @ obj.matrix_world
    out = {}
    for v in obj.data.vertices:
        influence = min(1.0, sum(g.weight * group_indices[g.group] for g in v.groups if g.group in group_indices))
        if influence <= 0.025:
            continue
        point = xf @ v.co
        t = min(max(0.0, (point - c).length / radius) for c, radius in shoulder_points)
        if t >= 1.0:
            continue
        taper = 1 - t * t * (3 - 2 * t)
        w = influence * taper
        if w >= 0.01:
            out[v.index] = w
    return out


def _deform_weights(obj, rig, indices):
    deform_names = {b.name for b in rig.data.bones if b.use_deform}
    by_index = {g.index: g.name for g in obj.vertex_groups if g.name in deform_names}
    return {i: {by_index[g.group]: float(g.weight) for g in obj.data.vertices[i].groups
                if g.group in by_index and g.weight > 1e-7} for i in indices}


def _align_coincident_seam_weights(obj, rig, field):
    """Prevent a duplicate garment seam from splitting under the same arm pose.

    Only near-exact (<= 10 micrometre) coincident coordinates *inside* the
    shoulder field are eligible. Do not weld geometry or touch UV/material
    seams, body weights, non-deform groups, or separate cloth layers.
    """
    epsilon = 1e-5
    cells = {}
    for index, w in field.items():
        if w < 0.07:
            continue
        co = obj.data.vertices[index].co
        key = tuple(round(float(t) / epsilon) for t in co)
        cells.setdefault(key, []).append(index)
    colocated = [ids for ids in cells.values() if 1 < len(ids) <= 8 and all(
        (obj.data.vertices[i].co - obj.data.vertices[ids[0]].co).length <= epsilon
        for i in ids)]
    weights = _deform_weights(obj, rig, [i for ids in colocated for i in ids])
    groups, vertices = 0, 0
    for ids in colocated:
        maps = [weights[i] for i in ids]
        totals = [sum(m.values()) for m in maps]
        # Typical skinning totals are normalized; do not invent weights if a
        # coincident point was intentionally unweighted or otherwise unusual.
        if any(abs(t - 1.0) > 0.04 for t in totals):
            continue
        names = set().union(*(m.keys() for m in maps))
        # Require related skinning profiles. This excludes a physically
        # unrelated garment layer crossing the same coordinate.
        distance = max(sum(abs(maps[a].get(n, 0) - maps[b].get(n, 0)) for n in names)
                       for a in range(len(maps)) for b in range(a))
        if not 0.005 < distance <= 0.35:
            continue
        mean = {name: sum(m.get(name, 0) for m in maps) / len(maps) for name in names}
        norm = sum(mean.values())
        if norm < 1e-8:
            continue
        for i in ids:
            for name, w in mean.items():
                group = obj.vertex_groups.get(name)
                if group is not None:
                    group.add([i], w / norm, "REPLACE")
        groups += 1
        vertices += len(ids)
    return groups, vertices


def tailor_shoulders(obj, rig):
    """Small, non-destructive cloth-only corrective smoothing near shoulder joints."""
    armatures = [m for m in obj.modifiers if m.type == "ARMATURE" and m.object == rig]
    if not armatures:
        return {"object": obj.name, "status": "no_matching_armature"}
    for mod in armatures:
        mod.use_deform_preserve_volume = True
    field = _shoulder_field(obj, rig)
    if not field:
        return {"object": obj.name, "status": "no_matching_shoulder_weights"}
    patched, verts = _align_coincident_seam_weights(obj, rig, field)
    arm = armatures[-1]
    index = list(obj.modifiers).index(arm)
    before = list(obj.modifiers)[:index]
    if any(m.type not in _SAFE_PRE_ARMATURE for m in before):
        # ORCO is not safe after a topology change. Report and retain seam
        # weight alignment and dual-quaternion armature deformation.
        return {"object": obj.name, "status": "topology_modifier_before_armature",
                "shoulder_vertices": len(field), "seam_clusters": patched,
                "seam_vertices": verts}
    group = obj.vertex_groups.get(_ART_GROUP)
    if group is None:
        group = obj.vertex_groups.new(name=_ART_GROUP)
    # Fresh pipeline builds one group; repeat invocation resets it.
    group.remove(list(range(len(obj.data.vertices))))
    for i, w in field.items():
        group.add([i], w, "REPLACE")
    smooth = obj.modifiers.get(_ART_MODIFIER)
    if smooth is None:
        smooth = obj.modifiers.new(_ART_MODIFIER, "CORRECTIVE_SMOOTH")
    smooth.vertex_group = group.name
    smooth.rest_source = "ORCO"
    smooth.smooth_type = "LENGTH_WEIGHTED"
    smooth.factor = 0.40
    smooth.iterations = 4
    smooth.use_pin_boundary = True
    # Leave subsequent subdivision/finish modifiers untouched; only insert
    # behind the existing armature for this garment.
    here = list(obj.modifiers).index(smooth)
    index = list(obj.modifiers).index(arm)
    if here != index + 1:
        obj.modifiers.move(here, index + 1)
    return {"object": obj.name, "status": "corrective_smooth",
            "shoulder_vertices": len(field), "seam_clusters": patched,
            "seam_vertices": verts}


_TAILOR_ATTR = "grix_tailor_native"
_PALETTE_NODE = "Grix market desk palette V6"


def _tailor_coordinates(obj, rig):
    """Rest-space coordinates remain attached to the fabric through animation.

    The attribute is a shader input only. It does not change mesh points, UVs,
    topology, skinning or pose. Z is relative to the measured shoulder line.
    """
    centres = [b.head_local.z for side in ("L", "R")
               if (b := rig.data.bones.get(f"upperarm01.{side}")) is not None]
    if not centres:
        return False
    shoulder_z = sum(centres) / len(centres)
    mat = rig.matrix_world.inverted() @ obj.matrix_world
    attr = obj.data.attributes.get(_TAILOR_ATTR)
    if attr is not None and (attr.domain != "POINT" or attr.data_type != "FLOAT_VECTOR"):
        return False
    if attr is None:
        attr = obj.data.attributes.new(_TAILOR_ATTR, "FLOAT_VECTOR", "POINT")
    points = []
    for v in obj.data.vertices:
        point = mat @ v.co
        points.extend((point.x, point.y, point.z - shoulder_z))
    attr.data.foreach_set("vector", points)
    return True


def _set_socket(nt, socket, value):
    if isinstance(value, (int, float, tuple, list)):
        socket.default_value = value
    else:
        nt.links.new(value, socket)


def _palette_finish(mat, bsdf, patterned=True):
    """Node-layer art direction on the existing CC0 atlas; no pixel mutation.

    The upstream suit recolor maps cloth to cool navy, the tie to warm brass,
    and retains an achromatic shirt. Soft warm/cool/luminance separation
    therefore retains those textile boundaries even if the source atlas was
    packed/reloaded. Source luminance survives within each color family.
    """
    nt = mat.node_tree
    if nt.nodes.get(_PALETTE_NODE):
        return True
    def node(kind, label):
        n = nt.nodes.new(kind); n.name = n.label = label
        return n
    def unary(op, a, label):
        n = node("ShaderNodeMath", label); n.operation = op
        _set_socket(nt, n.inputs[0], a)
        return n.outputs[0]
    def binary(op, a, b, label):
        n = node("ShaderNodeMath", label); n.operation = op
        _set_socket(nt, n.inputs[0], a); _set_socket(nt, n.inputs[1], b)
        return n.outputs[0]
    def ramp(value, lo, hi, a, b, label):
        n = node("ShaderNodeMapRange", label); n.clamp = True
        n.interpolation_type = "SMOOTHSTEP"
        _set_socket(nt, n.inputs["Value"], value)
        for key, val in (("From Min", lo), ("From Max", hi), ("To Min", a), ("To Max", b)):
            n.inputs[key].default_value = val
        return n.outputs["Result"]
    def mix(fac, a, b, label, mode="MIX"):
        n = node("ShaderNodeMixRGB", label); n.blend_type = mode
        _set_socket(nt, n.inputs[0], fac); _set_socket(nt, n.inputs[1], a); _set_socket(nt, n.inputs[2], b)
        return n.outputs[0]
    base = bsdf.inputs["Base Color"]
    # A plain single-part material without a color link can still retain its
    # distinct gold/shirt family from the upstream dress() base color.
    source = base.links[0].from_socket if base.is_linked else tuple(base.default_value)
    rgb = node("ShaderNodeSeparateColor", "Grix suit atlas RGB")
    rgb.mode = "RGB"; _set_socket(nt, rgb.inputs[0], source)
    red, green, blue = rgb.outputs[:3]
    hsv = node("ShaderNodeSeparateColor", "Grix suit atlas HSV")
    hsv.mode = "HSV"; _set_socket(nt, hsv.inputs[0], source)
    grey = node("ShaderNodeRGBToBW", "Grix cloth original shade")
    _set_socket(nt, grey.inputs[0], source); lum = grey.outputs[0]
    warmth = binary("SUBTRACT", red, blue, "Grix brass warmth")
    warm = ramp(warmth, .025, .10, 0., 1., "Grix tie warmth mask")
    saturation = ramp(hsv.outputs[1], .12, .48, 0., 1., "Grix pigmented silk mask")
    tie = binary("MULTIPLY", warm, saturation, "Grix atlas tie mask")
    white = ramp(lum, .35, .80, 0., 1., "Grix bright collar mask")
    # Keep the atlas's highlights and lapel shading in a much richer navy.
    shade = ramp(lum, .0, .22, .60, 1.36, "Grix preserve navy shade")
    navy = mix(1., (.095,.014,.125,1), shade, "Grix midnight wool", "MULTIPLY")  # v11: ChatGPT purple suit
    collar = mix(white, navy, (.80,.74,.62,1), "Grix champagne shirt")
    # Re-map the bright gold atlas into warm bronze silk. Its tonal variation
    # stays visible without a yellow/orange neon tie.
    silkshade = ramp(lum, .045, .5, .68, 1.29, "Grix retain silk detail")
    silk = mix(1., (.62,.38,.050,1), silkshade, "Grix antiqued silk", "MULTIPLY")  # v11: gold tie
    if patterned:
        attr = node("ShaderNodeAttribute", "Grix sewn pattern coordinates")
        attr.attribute_name = _TAILOR_ATTR
        axes = node("ShaderNodeSeparateXYZ", "Grix native cloth axes")
        nt.links.new(attr.outputs["Vector"], axes.inputs[0])
        # Narrow diagonal woven stripes run through the tie in rest-space,
        # so there is no sliding pattern when the rig bends or camera cuts.
        skew = binary("MULTIPLY", axes.outputs[0], 1.25, "Grix angled silk grain")
        diag = binary("ADD", skew, axes.outputs[2], "Grix diagonal grain")
        period = binary("MULTIPLY", diag, 2*math.pi*38., "Grix woven stripe spacing")
        waves = unary("SINE", period, "Grix silk stripe waves")
        stripe = ramp(waves, .75, .98, 0., .42, "Grix fine silk braid")
        silk = mix(stripe, silk, (.78,.52,.10,1), "Grix muted bronze embroidery")
        # A restrained horizontal gold thread accent reads as a tie-bar at
        # the news desk, but is genuinely a flat textile detail, not a floating
        # prop. The atlas tie mask clips it to the silk boundaries.
        offset = binary("ADD", axes.outputs[2], .13, "Grix tie accent height")
        dist = unary("ABSOLUTE", offset, "Grix tie accent distance")
        band = ramp(dist, .0015, .0035, .72, 0., "Grix narrow brass ribbon")
        silk = mix(band, silk, (.88,.62,.16,1), "Grix woven gold signature")
    palette = mix(tie, collar, silk, _PALETTE_NODE)
    nt.links.new(palette, base)
    # Shading remains matte over cloth; silk has a slightly tighter highlight.
    # No glossy plastic shirt and no metallic jacket. Preserve bump maps.
    for key, val in (("Roughness", mix(tie, (.73,.73,.73,1), (.53,.53,.53,1), "Grix textile roughness")),
                     ("Metallic", 0.), ("Specular IOR Level", .23),
                     ("Coat Weight", 0.), ("Sheen Weight", .14)):
        socket = bsdf.inputs.get(key)
        if socket is not None:
            for link in list(socket.links): nt.links.remove(link)
            _set_socket(nt, socket, val)
    return True


def _cloth_material(mat, patterned=True):
    """Subtle original woven fabric texture; retain existing suit atlas and normals."""
    if not mat.use_nodes:
        return False
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return False
    _palette_finish(mat, bsdf, patterned)
    # Restrict to the suit materials; the original atlas contains charcoal
    # lapels, shirt and gold tie. Matte satin is a compromise on shared UVs.
    # Keep existing texture-driven roughness if present.
    for key, value in (("Roughness", 0.64), ("Specular IOR Level", 0.23),
                       ("Metallic", 0.0), ("Sheen Weight", 0.14),
                       ("Sheen Roughness", 0.72), ("Coat Weight", 0.0)):
        sock = bsdf.inputs.get(key)
        if sock is not None and not sock.is_linked:
            sock.default_value = value
    if nt.nodes.get("Grix micro-weave bump"):
        return True
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.name = "Grix cloth coordinates"
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.name = "Grix original micro-weave"
    noise.inputs["Scale"].default_value = 320.0
    noise.inputs["Detail"].default_value = 2.0
    noise.inputs["Roughness"].default_value = 0.65
    bump = nt.nodes.new("ShaderNodeBump")
    bump.name = "Grix micro-weave bump"
    bump.inputs["Strength"].default_value = 0.14
    bump.inputs["Distance"].default_value = 0.00025
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    normal = bsdf.inputs["Normal"]
    if normal.is_linked:
        prior = normal.links[0].from_socket
        nt.links.new(prior, bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], normal)
    return True


def finish_wardrobe(base, rig, objects=None):
    """Apply original static art pass and emit diagnostics for pipeline review."""
    if rig is None:
        print("GRIX WARDROBE skipped: missing MPFB rig", flush=True)
        return {"hands": {}, "garments": [], "materials": 0}
    face_before = tuple(k.name for k in base.data.shape_keys.key_blocks)
    bones_before = tuple(b.name for b in rig.data.bones)
    hands = rest_hands(rig)
    garments, materials = [], set()
    for obj in list(objects if objects is not None else bpy.data.objects):
        if obj == base or not _is_suit(obj):
            continue
        if not any(m.type == "ARMATURE" and m.object == rig for m in obj.modifiers):
            continue
        garments.append(tailor_shoulders(obj, rig))
        patterned = _tailor_coordinates(obj, rig)
        for slot in obj.material_slots:
            if slot.material is not None and slot.material not in materials:
                if _cloth_material(slot.material, patterned):
                    materials.add(slot.material)
    if face_before != tuple(k.name for k in base.data.shape_keys.key_blocks):
        raise RuntimeError("Wardrobe may not modify facial controls")
    if bones_before != tuple(b.name for b in rig.data.bones):
        raise RuntimeError("Wardrobe may not modify the MPFB skeleton")
    report = {"hands": hands, "garments": garments, "materials": len(materials),
              "face_keys_preserved": len(face_before), "bones_preserved": len(bones_before)}
    print("GRIX WARDROBE", report, flush=True)
    return report
