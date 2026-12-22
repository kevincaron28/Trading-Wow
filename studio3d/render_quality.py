"""Render quality for GoldCandle 3D frames: full-quality finals, fast previews for tests and samples (Dec 18 2026).

Kevin, Dec 18: "Set up fast previews". Rendering the 3D frames is the slow part, so test and sample renders use a
lighter setting and only the episodes that get posted keep the full look.

  final    Cycles, the size and samples the caller asks for (1080 wide, 20 samples), Grix's HD denoise settings.
           Exactly what episodes used before this module.
  preview  Cycles at 720 wide, 8 samples, fewer light bounces and one level of Grix's HD subdivision. Same lights,
           materials and cameras, so it looks like the final, a little softer. About 6 times faster: 18.6 s a frame
           against 112 s for final on a GitHub runner (Dec 18 bench, three close-ups of the Dec 18 alert).
  eevee    Blender's real-time engine at 720 wide. Only worth it on a machine with a working GPU: GitHub's runners
           have none, so Eevee runs in software there and took 289 s a frame against preview's 19 s (Dec 18 bench).
           Skin and hair also shade differently from Cycles. If Eevee can't start it falls back to preview.

  light    (Dec 22, for Kevin's look check, not used by any show until he picks it) the final look with lighter Cycles
           settings: adaptive noise threshold 0.05 instead of 0.02, the fast denoise prefilter, capped light bounces,
           no caustics, and one level of subdivision on wide and medium shots (close-ups keep two: render_ranges.py).
           Same size, samples, lights, materials, grade and soft focus.

Pick with --quality or GOLDCANDLE_RENDER_QUALITY. Anything unknown or unset means final, so a missing setting
can never lower the quality of a posted episode. plan() is pure Python for the tests; apply() needs bpy.
"""
import os

QUALITIES = ("final", "preview", "eevee", "light")
LIGHT_BOUNCES = dict(max_bounces=6, diffuse_bounces=3, glossy_bounces=3, transmission_bounces=6,
                     transparent_max_bounces=16, volume_bounces=0)
PREVIEW_SIZE = 720


def pick(arg=None):
    q = str(arg or os.environ.get("GOLDCANDLE_RENDER_QUALITY") or "final").strip().lower()
    return q if q in QUALITIES else "final"


def plan(quality, size=1080, samples=20):
    """The settings one quality uses, as plain values."""
    q = pick(quality)
    if q == "final":
        return dict(quality=q, engine="CYCLES", size=size, samples=samples, hd=True, simplify=None, bounces=None)
    if q == "light":
        return dict(quality=q, engine="CYCLES", size=size, samples=samples, hd=True, simplify=None, bounces=dict(LIGHT_BOUNCES),
                    light=True)
    small = min(size, PREVIEW_SIZE)
    if q == "eevee":
        return dict(quality=q, engine="BLENDER_EEVEE_NEXT", size=small, samples=16, hd=False, simplify=None, bounces=None)
    return dict(quality=q, engine="CYCLES", size=small, samples=min(samples, 8), hd=False,
                simplify=1, bounces=dict(max_bounces=4, diffuse_bounces=2, glossy_bounces=2,
                                         transmission_bounces=4, transparent_max_bounces=8, volume_bounces=0))


def _gpu(scene, tag):
    # Kevin's PC runner sets GOLDCANDLE_CYCLES_DEVICE=CUDA (its GTX 1060 through WSL2) in the runner's .env file.
    # GitHub's runners leave it unset and render on the CPU; any GPU problem also falls back to the CPU.
    import bpy
    gpu = os.environ.get("GOLDCANDLE_CYCLES_DEVICE", "").upper()
    if gpu not in ("CUDA", "OPTIX"):
        return
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = gpu; prefs.get_devices()
        for d in prefs.devices: d.use = d.type == gpu
        if any(d.use for d in prefs.devices):
            scene.cycles.device = "GPU"; print(f"{tag}: rendering on {gpu}", [d.name for d in prefs.devices if d.use], flush=True)
        else:
            print(f"{tag}: no {gpu} device found, CPU render", flush=True)
    except Exception as e:
        print(f"{tag}: GPU setup failed ({e}), CPU render", flush=True)


def _cycles(scene, p, tag):
    s = scene
    s.render.engine = "CYCLES"; s.cycles.device = "CPU"; s.cycles.samples = p["samples"]; s.cycles.use_denoising = True
    if p["hd"]:
        try:
            import grix_hd; grix_hd.cycles(s)  # same denoise settings as the look-dev stills
        except Exception as e:
            print("HD cycles settings skipped", e, flush=True)
        if p.get("light"):
            c = s.cycles
            for k, v in (("denoising_prefilter", "FAST"), ("adaptive_threshold", 0.05),
                         ("caustics_reflective", False), ("caustics_refractive", False), *p["bounces"].items()):
                if hasattr(c, k):
                    setattr(c, k, v)
    else:
        c = s.cycles
        for k, v in (("denoiser", "OPENIMAGEDENOISE"), ("denoising_input_passes", "RGB_ALBEDO_NORMAL"),
                     ("denoising_prefilter", "FAST"), ("use_adaptive_sampling", True), ("adaptive_threshold", 0.05),
                     ("caustics_reflective", False), ("caustics_refractive", False), ("blur_glossy", 1.0),
                     *(p["bounces"] or {}).items()):
            if hasattr(c, k):
                setattr(c, k, v)
    if p["simplify"] is not None:
        # Grix's HD subdivision renders at level 2; one level keeps his face smooth at 720 and costs much less.
        s.render.use_simplify = True; s.render.simplify_subdivision_render = p["simplify"]
    _gpu(s, tag)


def apply(scene, quality=None, size=1080, samples=20, tag="RENDER"):
    """Set up the scene for one quality and return the plan used. eevee may later fall back with fallback()."""
    p = plan(quality, size, samples)
    s = scene
    s.render.resolution_x = p["size"]; s.render.resolution_y = round(p["size"] * 16 / 9); s.render.resolution_percentage = 100
    if p["engine"] == "CYCLES":
        _cycles(s, p, tag)
    else:
        try:
            s.render.engine = p["engine"]; s.eevee.taa_render_samples = p["samples"]
            for k, v in (("use_raytracing", False), ("use_shadows", True)):
                if hasattr(s.eevee, k):
                    setattr(s.eevee, k, v)
        except Exception as e:
            print(f"{tag}: Eevee not available ({e}), preview Cycles instead", flush=True)
            return fallback(s, size, samples, tag)
    print(f"{tag}: quality {p['quality']} ({p['engine']}, {s.render.resolution_x}x{s.render.resolution_y}, {p['samples']} samples)", flush=True)
    return p


def fallback(scene, size=1080, samples=20, tag="RENDER"):
    """Eevee failed to render here (no OpenGL), so switch to preview Cycles."""
    return apply(scene, "preview", size, samples, tag)


def render_still(scene, path, p, size=1080, samples=20, tag="RENDER"):
    """Render one frame to path; on an Eevee failure switch to preview Cycles once and retry. Returns the plan."""
    import bpy
    scene.render.filepath = str(path)
    try:
        bpy.ops.render.render(write_still=True)
    except RuntimeError as e:
        if p["engine"] == "CYCLES":
            raise
        print(f"{tag}: Eevee render failed ({e}), preview Cycles instead", flush=True)
        p = fallback(scene, size, samples, tag)
        bpy.ops.render.render(write_still=True)
    return p
