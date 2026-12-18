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

def _landmark(obj, key, p, mask, cutoff=0.23):
    """Find a weighted target centroid in the current morphological mesh."""
    w = _weights(obj, key)
    if w is None: return None
    sel = (w > cutoff) & mask
    if int(sel.sum()) < 12: return None
    return np.average(p[sel], axis=0, weights=w[sel])


def _facial_masks(obj, p):
    """Anatomical nose/lip proxies based on the installed CC0 target supports.

    These are conservative surface samples, not a semantic lip segmentation.
    They are useful for non-destructive clearance diagnostics and art tuning.
    """
    top = p[:, 2].max()
    height = max(np.ptp(p[:, 2]), 1e-6)
    head = p[:, 2] > top - 0.15 * height
    nose_w = _weights(obj, "nose-scale-depth-incr")
    mouth_w = _weights(obj, "mouth-scale-horiz-incr")
    if nose_w is None or mouth_w is None: return None
    ns = (nose_w > .17) & head
    ms = (mouth_w > .17) & head
    if ns.sum() < 12 or ms.sum() < 12: return None
    # Ignore shared target support, where motion would otherwise create
    # false nose/lip distances of zero.
    nose = ns & (nose_w >= mouth_w)
    lip = ms & (mouth_w > nose_w)
    if nose.sum() < 12 or lip.sum() < 12: return None
    center_x = np.median(p[lip, 0])
    xwidth = max(np.percentile(np.abs(p[lip, 0]-center_x), 72), .006)
    # Central lower nose and central upper lip, excluding extrema/outliers.
    central = np.abs(p[:, 0]-center_x) <= xwidth
    nz = p[nose, 2]
    lz = p[lip, 2]
    low_nose = nose & central & (p[:, 2] <= np.percentile(nz, 45))
    upper_lip = lip & central & (p[:, 2] >= np.percentile(lz, 60))
    if not low_nose.any() or not upper_lip.any(): return None
    return low_nose, upper_lip


import os as _os
# v11 (Kevin, Dec 18 9 AM: "the chin looks like a small point, not a chin"): a broad, round goblin chin
# and fuller jowls like ChatGPT's sheet. One try per look-dev variant; "a" is the default build.
CHIN = {
    # Round 2 (Kevin 9:28 AM: "all three chins are shit, make it more goblin"). Goblin jaws read from three
    # things: a chin that juts FORWARD (WoW goblins: long hooked chin curling up), heavy jowls that widen the
    # lower face (ChatGPT's sheet), or a pushed-out lower jaw (underbite). One per variant.
    "a": dict(wide=0, fwd=0, down=0, jaw=0, u=0, blunt=0, hook=.055, curl=.020, jowl=0, under=0),   # WoW-style hooked chin (Kevin picked, Dec 18 10:04 AM; pushed further)
    "b": dict(wide=0, fwd=0, down=0, jaw=0, u=0, blunt=0, hook=.016, curl=.003, jowl=.020, under=0),  # ChatGPT jowls
    "c": dict(wide=0, fwd=0, down=0, jaw=0, u=0, blunt=0, hook=.012, curl=.004, jowl=.008, under=.016), # underbite jaw
}
CH = CHIN.get(_os.environ.get("GRIX_VARIANT", "a"), CHIN["a"])


def goblin_shape(obj, ears=1.0, nose=1.0):
    """Create an original angular goblin shape without modifying expression keys."""
    p = mixed(obj); delta = np.zeros_like(p)
    top = p[:, 2].max(); H = max(top - p[:, 2].min(), 1e-6)
    head = p[:, 2] > top - 0.15 * H
    x, y, z = p.T
    # Meter-scale offsets, adapt modestly if the MPFB scale changes.
    unit = np.clip(H / 1.75, .80, 1.20)
    # Ears: keep roots stable, sweep a narrow pointed rim out/back/up.
    w = None
    for n in ("l-ear-shape-pointed", "r-ear-shape-pointed", "l-ear-scale-incr", "r-ear-scale-incr"):
        wn = _weights(obj, n)
        if wn is not None: w = wn if w is None else np.maximum(w, wn)
    if w is not None:
        cand = (w > 0.04) & head
        for s in (1, -1):
            sel = cand & (np.sign(x) == s)
            if sel.sum() < 20: continue
            ax = np.abs(x[sel]); x0 = np.percentile(ax, 30); x1 = ax.max()
            t = np.clip((ax-x0)/max(x1-x0, 1e-6), 0, 1)**1.25
            ez = z[sel]; zc = np.percentile(ez, 40); z1 = ez.max()
            tip = np.clip((ez-zc)/max(z1-zc, 1e-6), 0, 1)
            d = np.zeros((int(sel.sum()), 3))
            # v8: longer and swept UP and back at the tip (a sideways, drooping ear reads as another
            # famous green character; an up-swept spike reads as a market goblin).
            d[:, 0] = s * 0.112 * ears * t * (0.33 + 0.67 * tip)
            d[:, 2] = ears*t*(0.055*tip - .006*(1-tip)) + ears*t**2.2*.020
            # Narrow the broad paddle silhouette towards the tip, retaining the ear root.
            d[:, 2] -= ears * t**1.35 * (ez - zc) * .08  # v11: broad leaf ears like ChatGPT's sheet
            d[:, 1] = 0.040*ears*t*(0.25 + 0.75*tip)  # v11: less swept back, read broad from the front
            delta[sel] += unit*d
            print(f"GOBLIN ear side {s}: {int(sel.sum())} vertices, skull x {x0:.3f}, tip x {x1:.3f}", flush=True)
    # Keep the nose long and hooked in profile, but turn the tip UP instead
    # of extending towards the lip. Lower nose gets less forward displacement.
    w = _weights(obj, "nose-scale-depth-incr")
    if w is not None:
        sel = (w > .02) & head
        if sel.sum() >= 12:
            fwd = -y[sel]; f = np.clip((fwd - fwd.min()) / max(np.ptp(fwd), 1e-6), 0, 1)**1.55
            q = z[sel]; nz = np.clip((q - np.percentile(q, 10))/max(np.percentile(q,90)-np.percentile(q,10),1e-6),0,1)
            low = 1-nz
            strength = f*np.sqrt(w[sel])
            delta[sel, 1] -= unit * nose * strength * (.022 + .008*nz)  # audit: a little shorter, so the droop reads
            delta[sel, 2] += unit * nose * strength * (.007 + .010*low)
            # v10: a proper hooked goblin nose: the forward-most third droops at the tip.
            tipw = np.clip((f-.55)/.45, 0, 1)**1.5
            delta[sel, 2] -= unit * nose * tipw * .0320  # audit: tip droops down like ChatGPT's sheet (was a straight beak)
            delta[sel, 1] -= unit * nose * tipw * .0050
            delta[sel, 0] += unit * nose * np.sign(x[sel]) * tipw * .0030  # v11: rounder, bulbous tip
            # Broader alae and a narrower raised bridge create a distinctive
            # nose without moving the central upper-lip target.
            delta[sel, 0] += unit * nose * np.sign(x[sel]) * np.sqrt(w[sel]) * (-.0010*low - .0020*nz)  # v10.1: fuller, less pinched (v8 was too thin)
    # Derive orbital and lip anchors from real local morph supports rather
    # than hardcoding the PC mesh's absolute coordinates.
    mouth = _landmark(obj, "mouth-scale-horiz-incr", p, head, .17)
    lip_w = _weights(obj, "mouth-scale-horiz-incr")
    # Smoothly protect the mouth from orbital and jaw sculpt offsets.
    protection = np.ones(len(p)) if lip_w is None else 1-np.clip(lip_w/.22,0,1)
    # Enlarge the native eye target by a fraction of its exact delta rather
    # than editing eyelid vertices or changing the rig. MPFB refits its eye
    # proxies and assets to this key before speech targets are loaded.
    # Keep this association intact: a raw eyeball scale would mismatch lids.
    keys = obj.data.shape_keys.key_blocks
    for name in ("l-eye-scale-incr", "r-eye-scale-incr"):
        if name in keys:
            k = keys[name]
            delta += 1.40 * (_coords(obj.data, name) - _coords(obj.data, k.relative_key.name))  # v9: big, lively eyes
    for side in ("l", "r"):
        eye = _landmark(obj, side+"-eye-scale-incr", p, head)
        if eye is None: continue
        ex, ey, ez = eye
        sx = 1 if ex >= 0 else -1
        front = np.clip((ey+.014*unit-y)/(.026*unit),0,1)*head
        # A brow overhang with a stern inner end and rising outer edge.
        slope = .10*sx*(x-ex)
        brow = np.exp(-((x-ex)/(.038*unit))**2-((z-(ez+.026*unit+slope))/(.012*unit))**2)*front*protection
        rim_protection = 1-np.exp(-((x-ex)/(.024*unit))**2-((z-ez)/(.015*unit))**2)
        brow *= rim_protection
        # Angular cheek bone and tapered lower-jaw flank, localized away
        # from eyelids and mouth so facial targets remain additive.
        cheek = np.exp(-((x-ex*1.55)/(.030*unit))**2-((z-(ez-.030*unit))/(.019*unit))**2)*front*protection*rim_protection
        hollow = np.exp(-((x-ex*1.58)/(.024*unit))**2-((z-(ez-.062*unit))/(.022*unit))**2)*front*protection
        temple = np.exp(-((x-ex*1.72)/(.025*unit))**2-((z-(ez+.019*unit))/(.029*unit))**2)*front
        delta[:, 1] += unit*(-.017*brow-.026*cheek+.012*hollow+.008*temple)
        delta[:, 2] += unit*(.004*brow+.006*cheek)
        delta[:, 0] += unit*sx*(.017*cheek-.010*hollow-.004*temple)
        if mouth is not None:
            mx,my,mz=mouth
            jaw = np.exp(-((x-(mx+sx*.047*unit))/(.031*unit))**2-((z-(mz-.027*unit))/(.023*unit))**2)*front*protection
            delta[:, 0] += unit*sx*CH["jaw"]*jaw  # v11: fuller jowls (was tapered in, which made a point)
        # v10 (Kevin: still sloppy, eyes too small/human): scale the whole orbit (lids + socket) out from
        # the eye centre BEFORE the eyeball proxy is fitted, so MPFB refits a bigger eyeball into a bigger,
        # rounder lid opening. Mouth and nose are protected; strength fades to zero by ~3 cm.
        de = np.sqrt((x-ex)**2 + ((z-ez)*1.05)**2)
        R0, R1 = .011*unit, .031*unit
        tt = np.clip((de-R0)/(R1-R0), 0, 1); fall = (1 - tt*tt*(3-2*tt))
        fall *= head*np.clip((ey+.022*unit-y)/(.020*unit), 0, 1)*protection
        grow = .34
        delta[:, 0] += (x-ex)*grow*fall
        delta[:, 2] += (z-ez)*grow*fall*1.08
        delta[:, 1] -= unit*.0025*fall  # a touch of bulge so the eyes catch light
        print(f"ART V6 {side} eye landmark {eye.tolist()}", flush=True)
    if mouth is not None:
        mx,my,mz=mouth
        # A smaller, slightly projected chin lends a goblin silhouette;
        # the center of the mouth and its animated rim remain untouched.
        # v11: broad and round, not pinched: widen in proportion to the distance from the centre line.
        chin = np.exp(-((x-mx)/(.042*unit))**2-((z-(mz-.050*unit))/(.026*unit))**2)
        chin *= head*np.clip((my+.025*unit-y)/(.035*unit),0,1)*protection
        delta[:, 1] -= unit*CH["fwd"]*chin
        delta[:, 0] += unit*CH["wide"]*np.clip((x-mx)/(.030*unit), -1.5, 1.5)*chin
        delta[:, 2] -= unit*CH["down"]*chin
        # v11b: turn the lower face's V into a U: below the mouth, spread vertices away from the centre
        # line, more the lower they sit, and lift the very tip so it reads as a blunt chin, not a point.
        below = np.clip(((mz-.022*unit)-z)/(.060*unit), 0, 1)
        spread = below*np.exp(-((x-mx)/(.075*unit))**2)*head*np.clip((my+.030*unit-y)/(.045*unit),0,1)*protection
        delta[:, 0] += (x-mx)*CH["u"]*spread
        tip = np.exp(-((x-mx)/(.022*unit))**2)*below**2*head*np.clip((my+.030*unit-y)/(.045*unit),0,1)*protection
        delta[:, 2] += unit*CH["blunt"]*tip
        # Round 2 masks: own lip guard (the lips stay where the visemes expect them), front surface only.
        gx = (x-mx)/unit; gz = (mz-z)/unit
        lipguard = 1-np.exp(-(gz/.013)**2)*np.exp(-(gx/.040)**2)
        fm = head*np.clip((my+.050*unit-y)/(.035*unit),0,1)
        def sstep(a, b, t): t = np.clip((t-a)/(b-a), 0, 1); return t*t*(3-2*t)
        # Hooked chin: the front of the chin pushes forward, most at its lower tip, and the tip curls up.
        hook = np.exp(-(gx/.034)**2)*sstep(.015, .070, gz)*np.exp(-((gz-.075)/.045)**2)*fm*lipguard
        delta[:, 1] -= unit*CH.get("hook", 0)*hook
        delta[:, 2] += unit*CH.get("curl", 0)*hook*sstep(.05, .10, gz)
        # Jowls: the lower cheeks bulge out sideways and a little forward, beside and below the mouth corners.
        for sgn in (1, -1):
            jw = np.exp(-((gx-sgn*.050)/.028)**2-((gz-.030)/.030)**2)*fm*lipguard
            delta[:, 0] += unit*sgn*CH.get("jowl", 0)*jw
            delta[:, 1] -= unit*.35*CH.get("jowl", 0)*jw
        # Underbite: the whole lower jaw below the lower lip pushes forward as one block.
        ub = np.exp(-(gx/.060)**2)*sstep(.012, .035, gz)*fm*np.clip(1-(gz-.10)/.04, 0, 1)
        delta[:, 1] -= unit*CH.get("under", 0)*ub
        print(f"ART V11 chin {CH}", flush=True)
        # Subtle upward corner bias produces an engaged resting expression,
        # not a baked open mouth: both lips move together in this region.
        # Do not alter animated relative mouth key coordinates.
        corner = np.exp(-((np.abs(x-mx)-.032*unit)/(.013*unit))**2-((z-mz)/(.016*unit))**2)
        corner *= head*np.clip((my+.018*unit-y)/(.028*unit),0,1)
        # v9: a sly built-in grin, his left corner a touch higher (a trader's smirk).
        smirk = 1.0 + .35*np.clip(np.sign(x-mx), 0, 1)
        delta[:, 2] += unit*.0115*corner*smirk
        delta[:, 0] += unit*.009*corner*np.sign(x-mx)
        # v10: a toothy grin. Find the lip seam (largest vertical gap in the central lip column) and part
        # the lips a few mm, upper lip up, lower lip down, so the teeth show at rest. The base mesh's lips
        # are not edge-connected across the seam, so the topology smoothing below keeps them apart.
        lw = _weights(obj, "mouth-scale-horiz-incr")
        if lw is not None:
            col = head & (lw > .08) & (np.abs(x-mx) < .010*unit) & (y < my + .010*unit)
            zz = np.sort(z[col])
            zz = zz[np.abs(zz-mz) < .020*unit]
            print(f"ART V10 lip column: {int(col.sum())} vertices, {len(zz)} near the mouth", flush=True)
            if len(zz) > 4:
                gaps = np.diff(zz); k = int(np.argmax(gaps)); seam = .5*(zz[k]+zz[k+1])
                lips = np.exp(-((x-mx)/(.024*unit))**2) * np.exp(-((z-seam)/(.010*unit))**2)
                lips *= head*np.clip((my+.012*unit-y)/(.016*unit), 0, 1)
                up = (z > seam).astype(float)
                delta[:, 2] += unit*lips*(.0026*up - .0034*(1-up))
                print(f"ART V10 lip seam z {seam:.4f} (gap {gaps[k]*1000:.2f} mm), parted", flush=True)
    delta = _smooth(obj.data, delta, 4)
    # Ensure this new art key is not a cause of a reduced gap between the
    # sampled lower nose and upper lip. If the lower nose does move down,
    # lift its affected region smoothly, never adjusting facial animation.
    masks = _facial_masks(obj, p)
    if masks is not None:
        n,l=masks
        gap0 = np.percentile(z[n], 10)-np.percentile(z[l], 90)
        gap1 = np.percentile((z+delta[:, 2])[n], 10)-np.percentile((z+delta[:, 2])[l], 90)
        # Allow an additional 4 mm margin for compressed E/RR vowels.
        # This is a support proxy, not actual mesh collision detection.
        minimum = max(gap0+.001*unit, .0065*unit)
        if gap1 < minimum and w is not None and lip_w is not None:
            correction = min(.010*unit, minimum-gap1)
            # Lift the nasal region, taper back into philtrum/cheeks;
            # exclude any stronger upper-lip influence.
            nasal = np.clip(w/.25,0,1) * np.clip((w-lip_w)/.18,0,1) * head
            delta[:, 2] += correction*nasal
        print(f"ART V6 sampled neutral clearance before {gap0*1000:.2f} mm, after {(np.percentile((z+delta[:,2])[n],10)-np.percentile((z+delta[:,2])[l],90))*1000:.2f} mm", flush=True)
    me = obj.data
    if "grix-goblin" in me.shape_keys.key_blocks:
        obj.shape_key_remove(me.shape_keys.key_blocks["grix-goblin"])
    kb = obj.shape_key_add(name="grix-goblin", from_mix=False)
    base = _coords(me, me.shape_keys.key_blocks[0].name)
    if not np.isfinite(delta).all(): raise RuntimeError("Nonfinite facial sculpt data")
    kb.data.foreach_set("co", (base + delta).ravel())
    kb.value = 1.0
    moved = int((np.linalg.norm(delta, axis=1) > 1e-5).sum())
    print(f"GOBLIN shape: {moved} vertices moved, max {np.linalg.norm(delta, axis=1).max():.4f} m", flush=True)
    return moved


def face_clearance_report(obj):
    """Non-destructive geometric QA in neutral + every full viseme + jawOpen.

    Distances sample disjoint target-support patches. A projected negative gap
    flags an inspection candidate, not a proven 3-D mesh collision. This does
    not certify the lip sync or edit Claude's animation driver.
    """
    p = mixed(obj)
    masks = _facial_masks(obj, p)
    if masks is None:
        return {"status": "unavailable", "reason": "insufficient target-support samples"}
    n,l=masks; keys=obj.data.shape_keys.key_blocks
    states=[("neutral", None)]+[(k.name,k) for k in keys if k.name.startswith("viseme_") or k.name=="jawOpen"]
    report={"status":"sampled", "nose_points":int(n.sum()), "lip_points":int(l.sum()),
            "note":"Support-patch geometric proxies only; inspect actual moving mouth and fitted teeth.",
            "states":[]}
    for name,k in states:
        q=p
        if k is not None:
            q=p+(1-float(k.value))*(_coords(obj.data,k.name)-_coords(obj.data,k.relative_key.name))
        gap=np.percentile(q[n,2],10)-np.percentile(q[l,2],90)
        distances=np.linalg.norm(q[n,None,:]-q[None,l,:],axis=-1)
        report["states"].append({"key":name,"projected_gap_mm":round(float(gap)*1000,3),
                                 "nearest_surface_sample_mm":round(float(distances.min())*1000,3),
                                 "inspect":bool(gap<.002 or distances.min()<.002)})
    report["min_sample_distance_mm"]=min(s["nearest_surface_sample_mm"] for s in report["states"])
    report["min_projected_gap_mm"]=min(s["projected_gap_mm"] for s in report["states"])
    print("ART V6 CLEARANCE", report, flush=True)
    return report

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

HEAD_SCALE = 1.48  # v10 (was 1.14): goblins are big-headed with small bodies

def anchor_pose(rig):
    """Seated news-anchor pose: arms down along the body, forearms forward onto the desk."""
    if rig is None: return []
    names = [b.name for b in rig.pose.bones]
    print("BONES", names[:80], flush=True)
    done = []
    # v10: round the upper back before the arms are placed (arms are aimed in armature space after).
    for bone, d in (("spine02", (0, -0.10, 1.0)), ("spine01", (0, -0.24, 1.0))):
        if _aim(rig, bone, d): done.append(bone)
    for side, s in (("L", 1), ("R", -1)):
        # MakeHuman default rig: +x is the character's left in Blender after MPFB import.
        for bone, d in ((f"upperarm01.{side}", (0.18 * s, -0.10, -1.0)),
                        (f"lowerarm01.{side}", (0.10 * s, -1.0, -0.12)),
                        (f"wrist.{side}", (-0.20 * s, -1.0, -0.05))):
            if _aim(rig, bone, d): done.append(bone)
    # v10: hunched goblin: neck juts forward, head tilts back up to look at camera.
    for bone, d in (("neck01", (0, -0.34, 1.0)), ("head", (0, 0.04, 1.0))):
        if _aim(rig, bone, d): done.append(bone)
    # Goblin proportions (v10, Kevin: still sloppy): a much bigger head on narrow, small shoulders.
    hb = rig.pose.bones.get("head")
    if hb: hb.scale = (HEAD_SCALE,) * 3; done.append(f"head-scale {HEAD_SCALE}")
    for side in ("L", "R"):
        cb = rig.pose.bones.get(f"clavicle.{side}")
        if cb: cb.scale = (0.84, 0.84, 0.84); done.append(cb.name)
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

def _pigment_face(obj):
    """Original ear/nose/cheek/under-eye/lip colour field on the CC0 base.

    It follows the same skin mesh and existing rig; it does not add UV
    textures or painted objects that can float away during speech.
    """
    p=mixed(obj)
    x,y,z=p.T
    H=max(np.ptp(z), 1e-6)
    unit=np.clip(H/1.75,.80,1.20)
    head=z>z.max()-.15*H
    rgb=np.tile((.230,.300,.032),(len(p),1))  # v11: ChatGPT's yellow-olive goblin skin
    strength=np.zeros(len(p))  # alpha: how strongly the pigment overrides the procedural skin
    def wash(f, colour):
        f=np.clip(f,0,1)[:,None]
        rgb[:] = rgb*(1-f)+np.array(colour)[None,:]*f
    ew=None
    for k in ("l-ear-shape-pointed","r-ear-shape-pointed","l-ear-scale-incr","r-ear-scale-incr"):
        w=_weights(obj,k)
        if w is not None: ew=w if ew is None else np.maximum(ew,w)
    if ew is not None:
        # Ear folds are warmer than olive facial skin, tips remain green.
        shade=np.clip(ew/.38,0,1)*head
        wash(.15*shade,(.30,.32,.04))  # v11: ear outer stays goblin green
        # v11: pink-orange inner ear (faces forward), green rim and back.
        me=obj.data
        vn=np.zeros_like(p); start=np.empty(len(me.polygons),np.int64); tot=np.empty(len(me.polygons),np.int64)
        me.polygons.foreach_get("loop_start",start); me.polygons.foreach_get("loop_total",tot)
        lv=np.empty(len(me.loops),np.int64); me.loops.foreach_get("vertex_index",lv)
        for s0,t0 in zip(start,tot):
            f=lv[s0:s0+t0]; q=p[f]; vn[f]+=np.cross(q[1]-q[0],q[2]-q[0])
        vn/=np.maximum(np.linalg.norm(vn,axis=1),1e-12)[:,None]
        ax=np.abs(x); inner=np.zeros(len(p))
        for sg in (1,-1):
            sel=(ew>.04)&head&(np.sign(x)==sg)
            if sel.sum()<20: continue
            x0=np.percentile(ax[sel],25); x1=ax[sel].max(); t=np.clip((ax-x0)/max(x1-x0,1e-6),0,1)
            inner+=sel*np.clip((-vn[:,1]-.45)/.30,0,1)*np.clip((t-.18)/.15,0,1)*np.clip((.85-t)/.15,0,1)  # inner bowl only
        inner=np.clip(inner,0,1)*np.clip(ew/.15,0,1)
        wash(.85*inner,(.58,.17,.10)); strength[:]=np.maximum(strength,.85*inner)
    nw=_weights(obj,"nose-scale-depth-incr")
    if nw is not None:
        nose_f=np.clip(nw/.30,0,1)**.8*head
        wash(.90*nose_f,(.66,.25,.11)); strength[:]=np.maximum(strength,.80*nose_f)  # v11: peach goblin nose
    for side in ("l","r"):
        eye=_landmark(obj,side+"-eye-scale-incr",p,head)
        if eye is None: continue
        ex,ey,ez=eye
        front=np.clip((ey+.012*unit-y)/(.023*unit),0,1)*head
        cheek=np.exp(-((x-ex*1.45)/(.027*unit))**2-((z-ez+.035*unit)/(.019*unit))**2)*front
        bag=np.exp(-((x-ex)/(.024*unit))**2-((z-ez+.017*unit)/(.008*unit))**2)*front
        wash(.50*cheek,(.36,.20,.05))  # v11: warm cheeks
        wash(.42*bag,(.10,.12,.02))
        # Original tapered brow pigment follows the same face topology and
        # brow blendshapes; no extra meshes or separate skin attachments.
        side_sign=1 if ex>=0 else -1
        u=(x-ex)/(.034*unit)
        arch=ez+.026*unit+.004*unit*(1-u*u)+.12*side_sign*(x-ex)
        brow_band=np.exp(-((z-arch)/(.0045*unit))**2-np.abs(u)**4)*front
        wash(.75*brow_band,(.018,.026,.011))
    mw=_weights(obj,"mouth-scale-horiz-incr")
    mouth=_landmark(obj,"mouth-scale-horiz-incr",p,head,.17)
    if mw is not None and mouth is not None:
        mx,my,mz=mouth
        core=np.exp(-((x-mx)/(.034*unit))**4-((z-mz)/(.009*unit))**2)
        core*=np.clip((my+.007*unit-y)/(.014*unit),0,1)*head
        wash(.74*core*np.clip(mw/.42,0,1),(.066,.053,.017))
    attr=obj.data.color_attributes.get("GC face pigment")
    if attr is None: attr=obj.data.color_attributes.new(name="GC face pigment",type="FLOAT_COLOR",domain="POINT")
    rgba=np.column_stack((rgb,strength)).astype(np.float32)
    attr.data.foreach_set("color",rgba.ravel())

def _style_hair(obj):
    """A small original swept crown deformation, roots and weights unchanged."""
    if not any(t in obj.name.lower() for t in ("short01","male_hair","hair01")): return
    v=_coords(obj.data)
    if len(v)<50: return
    top=float(v[:,2].max()); bottom=float(v[:,2].min()); height=top-bottom
    if height<.015: return
    # Crown silhouette: asymmetric, slightly peaked and swept across forehead.
    # Only the upper half moves, leaving scalp contact and temples fixed.
    # Use object-local coordinates, and scale offsets by fitted hair height.
    x,y,z=v.T
    cx=float((x.min()+x.max())*.5)
    wx=max(float(np.ptp(x))*.5,.001)
    upper=np.clip((z-bottom)/height-.48,0,.52)/.52
    crown=upper**1.5
    sx=np.clip((x-cx)/wx,-1,1)
    d=np.zeros_like(v)
    # Keep the original fitted coverage; an exaggerated sweep can uncover
    # the scalp on the opposite temple. Modest outward lift follows the
    # hair cap rather than shifting the full upper section sideways.
    cy=float((y.min()+y.max())*.5)
    d[:,0]=-.045*height*crown + .038*(x-cx)*upper
    d[:,2]=height*crown*(.045-.055*sx)
    d[:,1]=.022*height*crown + .035*(y-cy)*upper
    me=obj.data
    if me.shape_keys:
        for k in me.shape_keys.key_blocks:
            points=_coords(me,k.name)+d
            k.data.foreach_set("co",points.ravel())
    else:
        me.vertices.foreach_set("co",(v+d).ravel())
    me.update()
    print("ART V6 original swept crown",obj.name,"max delta",float(np.linalg.norm(d,axis=1).max()),flush=True)

def _skin_detail(m, bsdf):
    """Procedural (original, no textures) skin: mottled olive tones and fine pore bump."""
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 18.0; nz.inputs["Detail"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = .20
    ramp.color_ramp.elements[0].color = (.019, .056, .011, 1)
    ramp.color_ramp.elements[1].position = .80
    ramp.color_ramp.elements[1].color = (.080, .166, .039, 1)
    ramp.color_ramp.elements.new(.50).color = (.042, .105, .019, 1)
    pores = nt.nodes.new("ShaderNodeTexNoise"); pores.inputs["Scale"].default_value = 510.0; pores.inputs["Detail"].default_value = 2.0
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.26; bump.inputs["Distance"].default_value = 0.00042
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"]); nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    # Cavity shading from mesh curvature: darker creases (eye sockets, nostrils, mouth corners, ear folds)
    # and lighter ridges, so the face reads as sculpted goblin skin instead of flat plastic.
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    cav = nt.nodes.new("ShaderNodeValToRGB")
    cav.color_ramp.elements[0].position = 0.42; cav.color_ramp.elements[0].color = (0.35, 0.33, 0.30, 1)
    cav.color_ramp.elements[1].position = 0.56; cav.color_ramp.elements[1].color = (1.12, 1.12, 1.05, 1)
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 0.10
    nt.links.new(geo.outputs["Pointiness"], cav.inputs["Fac"])
    # The low-frequency spatial pigment field adds facial identity without
    # replacing fine procedural skin colour or altering the motion rig.
    attr=nt.nodes.new("ShaderNodeVertexColor"); attr.layer_name="GC face pigment"
    pigment=nt.nodes.new("ShaderNodeMixRGB"); pigment.blend_type="MIX"
    pigment.inputs[0].default_value=.68
    nt.links.new(ramp.outputs["Color"],pigment.inputs[1])
    nt.links.new(attr.outputs["Color"],pigment.inputs[2])
    nt.links.new(pigment.outputs["Color"],mul.inputs[6]); nt.links.new(cav.outputs["Color"], mul.inputs[7])
    nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(tc.outputs["Object"], pores.inputs["Vector"]); nt.links.new(pores.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

def _finish_surface(mat, bsdf, values):
    """Set physically restrained reflectance even when asset maps link sockets."""
    if bsdf is None: return
    for name, value in values.items():
        sock=bsdf.inputs.get(name)
        if sock is None: continue
        for link in list(sock.links): mat.node_tree.links.remove(link)
        sock.default_value=value


def dress(objects):
    """Grix's look: textured green skin, amber eyes, charcoal-navy suit, gold tie, dark hair."""
    log = []
    for o in objects:
        if o.type != "MESH": continue
        is_base = bool(o.data.shape_keys and "viseme_PP" in o.data.shape_keys.key_blocks)
        if is_base: _pigment_face(o)
        else: _style_hair(o)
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
                    _finish_surface(m, bsdf, {"Roughness": .68, "Specular IOR Level": .28,
                                                  "Metallic": 0., "Coat Weight": 0.})
                    if "Subsurface Weight" in bsdf.inputs: bsdf.inputs["Subsurface Weight"].default_value = 0.05
                    if "Subsurface Radius" in bsdf.inputs: bsdf.inputs["Subsurface Radius"].default_value = (0.35, 0.6, 0.2)
                log.append(("skin", m.name, n))
            elif kind == "eyes":
                n = _tint_textures(m, .53, 1.50, .84)  # preserve pupil/sclera, warmer brown iris
                _finish_surface(m, bsdf, {"Roughness": .25, "Metallic": 0.,
                                           "Specular IOR Level": .32, "Coat Weight": .035})
                log.append(("eyes", m.name, n))
            elif kind == "hair":
                n = _tint_textures(m, .50, .78, .40)
                if bsdf and not n: bsdf.inputs["Base Color"].default_value=(.025,.018,.012,1)
                # The rim lamp made the old hair look white/plastic. Leave
                # alpha and normal maps intact, but enforce restrained gloss.
                _finish_surface(m,bsdf,{"Roughness":.74,"Specular IOR Level":.18,
                                        "Metallic":0.,"Coat Weight":0.,"Sheen Weight":0.})
                log.append(("hair", m.name, n))
            elif kind == "teeth":
                n=_tint_textures(m,.50,.86,.93)
                if bsdf and not n and "tongue" not in mn:
                    bsdf.inputs["Base Color"].default_value=(.69,.61,.43,1)
                _finish_surface(m,bsdf,{"Roughness":.44,"Specular IOR Level":.30,
                                        "Metallic":0.,"Coat Weight":0.})
                log.append(("teeth",m.name,n))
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



# ---------- v8 gold accessories (Claude, Dec 18) ----------
def _gold_material():
    m = bpy.data.materials.get("Grix gold jewellery") or bpy.data.materials.new("Grix gold jewellery")
    m.use_nodes = True; b = _principled(m)
    b.inputs["Base Color"].default_value = (.92, .54, .11, 1)  # v11: warmer, richer gold (ChatGPT's sheet)
    b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = .22
    if "Anisotropic" in b.inputs: b.inputs["Anisotropic"].default_value = .25
    return m

def _glass_material():
    m = bpy.data.materials.get("Grix monocle lens") or bpy.data.materials.new("Grix monocle lens")
    m.use_nodes = True; b = _principled(m)
    b.inputs["Base Color"].default_value = (.95, .97, 1.0, 1)
    b.inputs["Roughness"].default_value = .02
    if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["IOR"].default_value = 1.45
    if "Alpha" in b.inputs: b.inputs["Alpha"].default_value = .35
    return m

def _ring(name, centre, radius, thick, normal, mat, rig, bone="head", lens=None):
    """A torus (and optional lens disc) at rest-pose world coordinates, skinned 100% to one bone."""
    bm_verts = []; faces = []
    nU, nV = 48, 12
    n = Vector(normal).normalized()
    a = n.orthogonal().normalized(); b = n.cross(a).normalized()
    for i in range(nU):
        u = 2 * math.pi * i / nU
        c = a * math.cos(u) + b * math.sin(u)
        for j in range(nV):
            v = 2 * math.pi * j / nV
            p = Vector(centre) + c * (radius + thick * math.cos(v)) + n * (thick * math.sin(v))
            bm_verts.append(p)
    for i in range(nU):
        for j in range(nV):
            i2 = (i + 1) % nU; j2 = (j + 1) % nV
            faces.append((i*nV+j, i2*nV+j, i2*nV+j2, i*nV+j2))
    mats = [mat]
    if lens is not None:
        start = len(bm_verts); bm_verts.append(Vector(centre))
        for i in range(nU):
            u = 2 * math.pi * i / nU
            bm_verts.append(Vector(centre) + (a * math.cos(u) + b * math.sin(u)) * radius)
        for i in range(nU):
            faces.append((start, start + 1 + i, start + 1 + (i + 1) % nU))
        mats.append(lens)
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in bm_verts], [], faces); me.update()
    for m in mats: me.materials.append(m)
    if lens is not None:
        for f in me.polygons: f.material_index = 1 if f.index >= nU * nV else 0
    for f in me.polygons: f.use_smooth = True
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if rig is not None:
        ob.parent = rig; ob.matrix_parent_inverse = rig.matrix_world.inverted()
        vg = ob.vertex_groups.new(name=bone); vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
        mod = ob.modifiers.new("Armature", "ARMATURE"); mod.object = rig
    ob["grix_accessory"] = True
    return ob

def gold_accessories(obj, rig):
    """Original trade-goblin bling: gold hoops in both ears (two on his left) and a gold monocle.

    Built in rest pose from the goblin head's own landmarks and skinned to the head bone, so they
    follow every head turn. Names avoid 'eye'/'suit' so later material passes leave them alone.
    """
    if rig is None or (rig.pose.bones.get("head") is None): print("ACCESSORIES skipped: no head bone"); return []
    p = mixed(obj); x, y, z = p.T; mw = obj.matrix_world
    top = z.max(); H = max(np.ptp(z), 1e-6); head = z > top - .15 * H
    ew = None
    for k in ("l-ear-shape-pointed", "r-ear-shape-pointed", "l-ear-scale-incr", "r-ear-scale-incr"):
        w = _weights(obj, k)
        if w is not None: ew = w if ew is None else np.maximum(ew, w)
    gold = _gold_material(); made = []
    if ew is not None:
        for s, rings in ((1, (.42, .62)), (-1, (.50,))):
            sel = (ew > .04) & head & (np.sign(x) == s)
            if sel.sum() < 20: continue
            ax = np.abs(x[sel]); x0 = np.percentile(ax, 30); x1 = ax.max(); P = p[sel]
            for k, f in enumerate(rings):
                xt = x0 + f * (x1 - x0)
                band = np.abs(ax - xt) < .06 * (x1 - x0) + .002
                if band.sum() < 3: continue
                q = P[band]; low = q[np.argmin(q[:, 2])]
                r = .0125 if k == 0 else .0095
                # v10: thread the hoop THROUGH the rim (top of the ring well inside the ear edge), and hang it
                # across the ear plane like a pierced hoop, angled so it still reads as a ring from the front.
                c = Vector((low[0], low[1], low[2] - r * .45))
                nrm = Vector((0.85 * s, -0.75, 0.0))
                made.append(_ring(f"Grix gold hoop {'L' if s > 0 else 'R'}{k+1}", mw @ c, r, .0024, (mw.to_3x3() @ nrm), gold, rig))
    eye = _landmark(obj, "r-eye-scale-incr", p, head)
    if eye is not None:
        ex, ey, ez = eye; r = .0175
        # Depth from the brow/cheek around the eye only (outer side, tight window), never the nose,
        # so the monocle sits on the face instead of floating at nose-tip depth in side views.
        sx = np.sign(ex) if ex != 0 else 1.0
        near = head & (np.abs(x - ex) < r * .9) & (sx * (x - ex) > -r * .35) & (np.abs(z - ez) < r * .9)
        front = float(np.percentile(y[near], 8)) if near.sum() > 8 else ey - .012
        c = Vector((ex, front - .0030, ez + .001))
        nrm = Vector((0.18 * sx, -1.0, 0.0))
        made.append(_ring("Grix gold monocle", mw @ c, r, .0026, mw.to_3x3() @ nrm, gold, rig, lens=_glass_material()))
    print("ACCESSORIES", [o.name for o in made], flush=True)
    return made
