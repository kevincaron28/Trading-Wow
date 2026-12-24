"""Colour grade and soft focus for GoldCandle show frames (media/ROADMAP.md Phase 10, V2; Kevin, Dec 22: "the color grade
and soft focus i like").

Applied by render_ranges.py just before a show's frames render, so every frame of every shot gets the same finish and
the 2D graphics (show3d.compose) stay crisp on top.

  grade   Blender's compositor: slightly cooler shadows and warmer highlights (lift, gamma, gain), a soft bloom on
          lanterns, screens and gold, and a light vignette. No new lights, no extra samples.
  focus   single-anchor cameras (close-up, three-quarter, tight, over the shoulder: f-stop under 4) open up by FOCUS_SCALE,
          so the screen wall behind a face softens. Team, room and establishing shots (f-stop 4 and over) stay sharp.

Switches: GOLDCANDLE_GRADE=0 turns the grade off, GOLDCANDLE_SOFT_FOCUS=0 keeps the cameras' own f-stops.
plan() and focus_stop() are pure Python for the tests; apply() needs bpy.
"""
import os

FOCUS_SCALE = 0.55     # f/2.4 close-up -> f/1.3, f/3.2 three-quarter -> f/1.8
FOCUS_MIN = 1.2
FOCUS_MAX_SHARP = 4.0  # at or above this the shot holds more than one goblin or the room: leave it sharp
LIFT = (0.985, 1.0, 1.025)    # shadows a touch cooler
GAMMA = (1.0, 1.0, 0.99)
GAIN = (1.03, 1.01, 0.97)     # highlights a touch warmer
SATURATION = 1.08
BLOOM_THRESHOLD = 1.0         # what every show has rendered with since Dec 22 (Blender 4.5 kept its own 1.0)
BLOOM_MIX = -0.65             # Glare node mix: -1 is only the picture, 0 is half and half
VIGNETTE = 0.22               # how much the corners darken
VIGNETTE_SIZE = (0.95, 0.88)  # the bright oval's width and height, as parts of the frame's width and height
VIGNETTE_SOFT = 0.25          # blur of the oval's edge, as a part of the frame's size
FRAME_LEVEL = 0.78            # brightness of the frame inside the oval: the level every show has had outside the old
                              # small oval since Dec 22, so removing the oval keeps the look Kevin likes


def on(name, env=None):
    env = os.environ if env is None else env
    return str(env.get(name, "1")).strip().lower() not in ("0", "off", "false", "no")


def focus_stop(fstop):
    """The f-stop a camera renders with under soft focus, or None to leave the camera as it is."""
    if fstop is None or fstop <= 0 or fstop >= FOCUS_MAX_SHARP:
        return None
    return round(max(FOCUS_MIN, fstop * FOCUS_SCALE), 2)


def plan(env=None):
    return dict(grade=on("GOLDCANDLE_GRADE", env), focus=on("GOLDCANDLE_SOFT_FOCUS", env))


def soften(scene, tag="GRADE"):
    import bpy
    done = []
    for ob in bpy.data.objects:
        if ob.type != "CAMERA" or not ob.data.dof.use_dof or ob.data.get("gc_soft_focus"):
            continue
        new = focus_stop(ob.data.dof.aperture_fstop)
        if new is None:
            continue
        done.append(f"{ob.name} f/{ob.data.dof.aperture_fstop:g}->f/{new:g}")
        ob.data.dof.aperture_fstop = new; ob.data["gc_soft_focus"] = True
    print(f"{tag}: soft focus on {len(done)} cameras", ", ".join(done)[:600], flush=True)


def _set(node, val, *names):
    """Set a compositor setting by input socket or by property. Blender 4.5 moved settings to input sockets and kept
    some old properties that no longer do anything (an Ellipse Mask's "width" is now the node box's width), so a
    socket wins over a property of the same name."""
    ins = getattr(node, "inputs", None)
    for n in names:
        s = None
        if ins is not None:
            s = ins.get(n) or (ins.get(n.replace("_", " ").title()) if "_" in n else None)
        if s is not None and hasattr(s, "default_value"):
            try: s.default_value = val; return True
            except Exception: pass
    for n in names:
        if hasattr(node, n) and n not in ("width", "height"):
            try: setattr(node, n, val); return True
            except Exception: pass
    return False


def vignette_size(res_x, res_y):
    """Ellipse Mask size for the vignette. Blender measures both the mask's width and height against the frame's
    width, so a tall 9:16 frame needs the height scaled by 16/9 to cover the frame."""
    w, h = VIGNETTE_SIZE
    return (w, round(h * res_y / max(1, res_x), 4))


def vignette_blur(res_x, res_y):
    """Blur size in pixels for the oval's edge."""
    return (max(1, round(res_x * VIGNETTE_SOFT)), max(1, round(res_y * VIGNETTE_SOFT)))


def grade(scene, tag="GRADE"):
    import bpy
    scene.use_nodes = True
    nt = scene.node_tree
    rl = next((n for n in nt.nodes if n.type == "R_LAYERS"), None) or nt.nodes.new("CompositorNodeRLayers")
    comp = next((n for n in nt.nodes if n.type == "COMPOSITE"), None) or nt.nodes.new("CompositorNodeComposite")
    for n in [n for n in nt.nodes if n not in (rl, comp)]:
        nt.nodes.remove(n)
    L = nt.links.new
    cb = nt.nodes.new("CompositorNodeColorBalance")
    _set(cb, "LIFT_GAMMA_GAIN", "correction_method")
    _set(cb, (*LIFT, 1.0), "lift", "Lift"); _set(cb, (*GAMMA, 1.0), "gamma", "Gamma"); _set(cb, (*GAIN, 1.0), "gain", "Gain")
    hs = nt.nodes.new("CompositorNodeHueSat"); _set(hs, SATURATION, "Saturation")
    gl = nt.nodes.new("CompositorNodeGlare")
    kind = "BLOOM" if _set(gl, "BLOOM", "glare_type", "Type") else ("FOG_GLOW" if _set(gl, "FOG_GLOW", "glare_type", "Type") else "?")
    _set(gl, BLOOM_THRESHOLD, "threshold", "Threshold"); _set(gl, BLOOM_MIX, "mix"); _set(gl, 0.35, "Strength")
    _set(gl, "MEDIUM", "quality", "Quality"); _set(gl, 8, "size"); _set(gl, 0.5, "Size")
    # Dec 24 (Kevin: "a lighter oval near the centre ... especially when on grix face"): the oval's size and blur
    # never reached Blender 4.5, so the vignette was the mask's default 20% x 10% oval, hard-edged, brighter than the
    # rest of the frame. Size and blur now go to the node's sockets (and old properties where they still work).
    rx = scene.render.resolution_x * scene.render.resolution_percentage // 100
    ry = scene.render.resolution_y * scene.render.resolution_percentage // 100
    vw, vh = vignette_size(rx, ry)
    em = nt.nodes.new("CompositorNodeEllipseMask")
    if not _set(em, (vw, vh), "Size"):
        _set(em, vw, "mask_width"); _set(em, vh, "mask_height")
    bl = nt.nodes.new("CompositorNodeBlur"); _set(bl, "FAST_GAUSS", "filter_type")
    bx, by = vignette_blur(rx, ry)
    if not _set(bl, (bx, by), "Size"):
        _set(bl, True, "use_relative"); _set(bl, VIGNETTE_SOFT, "factor_x"); _set(bl, VIGNETTE_SOFT, "factor_y")
    mr = nt.nodes.new("CompositorNodeMapRange")
    mr.inputs["To Min"].default_value = FRAME_LEVEL * (1 - VIGNETTE); mr.inputs["To Max"].default_value = FRAME_LEVEL
    mx = nt.nodes.new("CompositorNodeMixRGB"); _set(mx, "MULTIPLY", "blend_type"); mx.inputs[0].default_value = 1.0
    L(rl.outputs["Image"], cb.inputs["Image"]); L(cb.outputs["Image"], hs.inputs["Image"]); L(hs.outputs["Image"], gl.inputs["Image"])
    L(em.outputs["Mask"], bl.inputs["Image"]); L(bl.outputs["Image"], mr.inputs["Value"])
    L(gl.outputs["Image"], mx.inputs[1]); L(mr.outputs["Value"], mx.inputs[2]); L(mx.outputs["Image"], comp.inputs["Image"])
    if "Alpha" in rl.outputs and "Alpha" in comp.inputs:
        L(rl.outputs["Alpha"], comp.inputs["Alpha"])
    scene.render.use_compositing = True
    print(f"{tag}: grade on (glare {kind}, vignette {VIGNETTE})", flush=True)


def apply(scene, tag="GRADE", env=None):
    p = plan(env)
    if p["focus"]:
        try: soften(scene, tag)
        except Exception as e: print(f"{tag}: soft focus skipped ({e})", flush=True)
    if p["grade"]:
        try: grade(scene, tag)
        except Exception as e:
            print(f"{tag}: grade skipped ({e})", flush=True)
            try: scene.use_nodes = False
            except Exception: pass
    return p
