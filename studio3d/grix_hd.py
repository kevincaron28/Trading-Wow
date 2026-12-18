"""Render-time high definition for Grix (Claude, Dec 17-18 2026).

Kevin: "can we make a lot more high definition? he seems pretty squarish". The MPFB/MakeHuman
meshes ChatGPT builds are game-resolution, so straight edges show on the jaw, ears, nose and
suit. This module leaves ChatGPT's mesh, shape keys and rig exactly as they are and only adds,
at the END of each Grix modifier stack (after the armature and corrective smooth):

  * a Subdivision Surface modifier named "GC HD subdivision (render)", viewport level 0 so the
    file stays light to edit, render level 2 (1 on very dense or thin parts), limit surface on;
  * smooth shading on every face of those meshes.

Shape-key lip sync, blinks and the armature keep driving the base mesh; subdivision follows.
Eyebrows and eyelashes (thin alpha cards) are skipped because subdivision shrinks them.
It also sets cleaner Cycles denoising (albedo + normal guides, accurate prefilter).
Everything here is free Blender functionality. Safe to call twice.
"""
import bpy

NAME = "GC HD subdivision (render)"
SKIP = ("eyebrow", "eyelash", "lash", "brow", "short02", "round_glasses")  # v11: alpha-card hair and thin frames


def grix_meshes():
    out = []
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        rigged = any(m.type == "ARMATURE" for m in o.modifiers) or (o.parent is not None and o.parent.type == "ARMATURE")
        if rigged and not any(s in o.name.lower() for s in SKIP):
            out.append(o)
    return out


def subdivide(o):
    polys = len(o.data.polygons)
    level = 2 if polys < 40000 else 1
    for p in o.data.polygons:
        p.use_smooth = True
    existing = [m for m in o.modifiers if m.type == "SUBSURF"]
    if existing:
        for m in existing:
            m.render_levels = max(m.render_levels, level)
        return f"{o.name}: kept {len(existing)} subdivision, render {existing[0].render_levels} ({polys} faces)"
    m = o.modifiers.new(NAME, "SUBSURF")
    m.levels = 0
    m.render_levels = level
    m.quality = 3
    m.use_limit_surface = True
    m.uv_smooth = "PRESERVE_BOUNDARIES"
    m.boundary_smooth = "ALL"
    m.use_creases = True
    m.use_custom_normals = False
    return f"{o.name}: subdivision render {level} ({polys} faces)"


def cycles(scene):
    c = scene.cycles
    c.use_denoising = True
    for k, v in (("denoiser", "OPENIMAGEDENOISE"), ("denoising_input_passes", "RGB_ALBEDO_NORMAL"),
                 ("denoising_prefilter", "ACCURATE"), ("use_adaptive_sampling", True),
                 ("adaptive_threshold", 0.02)):
        try:
            setattr(c, k, v)
        except Exception:
            pass
    scene.render.filter_size = 1.2  # a little crisper than the 1.5 px default at full HD
    scene.render.use_simplify = False


def apply(scene=None):
    scene = scene or bpy.context.scene
    done = []
    for o in grix_meshes():
        try:
            done.append(subdivide(o))
        except Exception as e:
            done.append(f"{o.name}: FAILED {e}")
    try:
        cycles(scene)
        done.append("cycles: OIDN albedo+normal, accurate prefilter, adaptive sampling")
    except Exception as e:
        done.append(f"cycles: FAILED {e}")
    for line in done:
        print("HD", line, flush=True)
    return done
