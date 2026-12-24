"""Grix's hair at the ears (media/ROADMAP.md item A7), a stage step run by grix_wow_look after it swings the ears up.

Grix's look files (grix_look.py on studio3d-continue) fit the short04 hair to the ears he had before; with the ears
swung up by grix_wow_look three things showed at each ear root:

* dark grey smudges: the skin's 'grix_scalp' paint (painted hair-dark so gaps between hair cards read as hair)
  reached onto the ear root, which the swing now turns toward the camera;
* the lowest side hair cards (silver, half faded) sat right on the raised ear root as grey wisps;
* the gold glasses' temple arms ran back through the hair to the ear.

So, on the stage scene only (the look files stay as they are):

1. the scalp paint fades out over the part of the ear that swings (and a few mm round it);
2. the hair cards fade out near the swung ear ('grix_hair_fade', which the hair shader reads as alpha), and the lowest
   side cards fade a little higher;
3. each temple arm ends where it meets the hair line (the first point along it that sits under visible hair or under
   hair-painted skin), a few mm tucked in, and its open end is capped.

GOLDCANDLE_GRIX_HAIR_EARS=0 turns this step off (GOLDCANDLE_WOW_LOOK=0 turns off the whole look, this step included).
"""
import os
import numpy as np

HAIR = dict(
    zone=(1e-4, .0015),      # an ear vertex that the swing moves this far (mesh units, ~metres) counts as ear
    scalp_reach=.012,        # the scalp paint also fades this far round the swung ear
    bare=.05,                # within this distance of the ear, scalp paint with no visible hair card over it fades
    clear=(.006, .012),      # hair cards fade out from this distance to the swung ear, over this width
    low_side=(.045, .020),   # side cards this far below the top of the ear root fade too, over this width
    side_x=.055,             # |x| past which a hair card counts as a side card
    tuck=.004,               # the temple arm runs this far under the hair line before it ends
    min_arm=.25,             # never cut a temple arm to less than this share of its length
    tip_start=.55,           # Dec 24: from this share of a cut arm's length the wire bends toward the skin...
    tip_depth=.002,          # ...and its tip ends this far under it
)


DONE = "gc_hair_ears"


def on():
    return os.environ.get("GOLDCANDLE_GRIX_HAIR_EARS", "1") != "0"


def smoothstep(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / max(b - a, 1e-9), 0, 1)
    return t * t * (3 - 2 * t)


def nearest_dist(p, q, chunk=2048):
    """Distance from each point of p (n, 3) to the nearest point of q (m, 3); brute force, plain numpy."""
    p = np.asarray(p, float); q = np.asarray(q, float)
    if not len(q): return np.full(len(p), np.inf)
    out = np.empty(len(p)); qq = (q * q).sum(1)
    for i in range(0, len(p), chunk):
        a = p[i:i + chunk]
        d2 = (a * a).sum(1)[:, None] - 2 * a @ q.T + qq[None, :]
        out[i:i + chunk] = np.sqrt(np.maximum(d2.min(1), 0))
    return out


def ear_zone(move, zone=None):
    """0..1 per vertex: how much of it is swinging ear, from how far grix_wow_look's ear key moves it."""
    lo, hi = zone or HAIR["zone"]
    return smoothstep(np.linalg.norm(np.asarray(move, float).reshape(-1, 3), axis=1), lo, hi)


def smooth_scalar(v, edges, rounds=2):
    v = np.array(v, float); edges = np.asarray(edges, int).reshape(-1, 2)
    for _ in range(rounds):
        acc = np.zeros_like(v); cnt = np.zeros_like(v)
        np.add.at(acc, edges[:, 0], v[edges[:, 1]]); np.add.at(acc, edges[:, 1], v[edges[:, 0]])
        np.add.at(cnt, edges[:, 0], 1); np.add.at(cnt, edges[:, 1], 1)
        v = np.where(cnt > 0, .5 * v + .5 * acc / np.maximum(cnt, 1), v)
    return v


def scalp_keep(pts, zone, reach=None, edges=None):
    """Multiplier for the skin's scalp paint: 0 on the swinging ear, back to 1 `reach` away from it."""
    reach = HAIR["scalp_reach"] if reach is None else reach
    pts = np.asarray(pts, float); zone = np.asarray(zone, float)
    core = zone > .5
    d = nearest_dist(pts, pts[core]) if core.any() else np.full(len(pts), np.inf)
    keep = np.minimum(1 - zone, smoothstep(d, 0, reach))
    if edges is not None: keep = np.minimum(keep, smooth_scalar(keep, edges))   # only ever fades more (no new paint)
    return np.clip(keep, 0, 1)


def bare_keep(covered, dist, near=None, edges=None, rounds=3):
    """Multiplier for the scalp paint near the ears: paint that no visible hair card stands over reads as a dark
    smudge, so it fades; covered: bool per vertex (a card over it), dist: distance to the swung ear."""
    near = HAIR["bare"] if near is None else near
    k = np.where(np.asarray(covered, bool), 1.0, 0.0)
    if edges is not None: k = smooth_scalar(k, edges, rounds)
    w = smoothstep(dist, .6 * near, near)          # far from the ears the paint stays as it was
    return np.clip(w + (1 - w) * k, 0, 1)


def hair_keep(hair, ear_pts, root_top, clear=None, low_side=None, side_x=None):
    """Multiplier for the hair cards' fade: out near the swung ear, and the lowest side cards out below the ear root.
    hair (n, 3), ear_pts (m, 3) the swung ear (where it is now); root_top: per side (+x, -x) z of the top of the root."""
    c0, cw = clear or HAIR["clear"]; low, lw = low_side or HAIR["low_side"]
    side_x = HAIR["side_x"] if side_x is None else side_x
    hair = np.asarray(hair, float)
    keep = smoothstep(nearest_dist(hair, ear_pts), c0, c0 + cw)
    for k, s in enumerate((1, -1)):
        sel = (np.sign(hair[:, 0]) == s) & (np.abs(hair[:, 0]) > side_x)
        if root_top[k] is None or not sel.any(): continue
        z0 = root_top[k] - low
        keep[sel] *= smoothstep(hair[sel, 2], z0, z0 + lw)
    return keep


def tri_cover(pts2, tris2):
    """True for each 2-D point that lies inside any of the 2-D triangles (k, 3, 2)."""
    pts2 = np.asarray(pts2, float); tris2 = np.asarray(tris2, float)
    out = np.zeros(len(pts2), bool)
    if not len(tris2): return out
    a, b, c = tris2[:, 0], tris2[:, 1], tris2[:, 2]
    v0 = c - a; v1 = b - a
    d00 = (v0 * v0).sum(1); d01 = (v0 * v1).sum(1); d11 = (v1 * v1).sum(1)
    den = d00 * d11 - d01 * d01; ok = np.abs(den) > 1e-14
    for i, p in enumerate(pts2):
        v2 = p - a; d02 = (v0 * v2).sum(1); d12 = (v1 * v2).sum(1)
        u = np.where(ok, (d11 * d02 - d01 * d12) / np.where(ok, den, 1), -1)
        v = np.where(ok, (d00 * d12 - d01 * d02) / np.where(ok, den, 1), -1)
        out[i] = bool(np.any(ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)))
    return out


def temple_cut(arm, covered, tuck=None, min_arm=None):
    """Where one temple arm should end, as a y (mesh +y points back from the face). arm: (n, 3) the arm's vertices;
    covered(stations) -> bool per station, True where the station sits under the hair line. None: leave the arm whole."""
    tuck = HAIR["tuck"] if tuck is None else tuck; min_arm = HAIR["min_arm"] if min_arm is None else min_arm
    arm = np.asarray(arm, float)
    y0, y1 = arm[:, 1].min(), arm[:, 1].max()
    ys = np.linspace(y0, y1, 41)
    st = []
    for y in ys:   # the arm's centre line, one station per step along it
        near = arm[np.abs(arm[:, 1] - y) <= (y1 - y0) / 40 + 1e-6]
        st.append(near.mean(0) if len(near) else (np.nan, y, np.nan))
    st = np.array(st); good = np.isfinite(st).all(1)
    cov = np.zeros(len(st), bool); cov[good] = covered(st[good])
    first = np.nonzero(cov & (ys >= y0 + min_arm * (y1 - y0)))[0]
    if not len(first): return None
    cut = ys[first[0]] + tuck
    return None if cut >= y1 else float(cut)


def arm_param(A):
    """0..1 along one arm's own long axis, 0 at the hinge (the end nearer the middle of the face)."""
    A = np.asarray(A, float); c = A.mean(0)
    u = np.linalg.svd(A - c, full_matrices=False)[2][0]
    t = (A - c) @ u
    if np.abs(A[np.argmin(t), 0]) > np.abs(A[np.argmax(t), 0]): t = -t
    return (t - t.min()) / max(np.ptp(t), 1e-9)


def tip_sink(P, arm, skin, start=None, depth=None, bins=30):
    """Displacements (n, 3) that bend the end of one temple arm down into the skin.

    Dec 24 polish: after the hair-line cut each arm ended a centimetre off the skin over the raised ear root, so in
    close-ups it read as a gold wire hanging in the air beside Grix's face. Now the last part of the arm (from `start`
    of its length on, measured from the hinge along the arm) eases toward the nearest skin and its tip ends `depth`
    under it, as if it ran on behind the ear root. Works on the arm's centre line, one station per bin, so the wire
    keeps its round section. P: (n, 3) glasses points in the head's space; arm: bool mask; skin: (m, 3)."""
    start = HAIR["tip_start"] if start is None else start; depth = HAIR["tip_depth"] if depth is None else depth
    P = np.asarray(P, float); out = np.zeros_like(P)
    a_idx = np.nonzero(arm)[0]
    if len(a_idx) < 8 or not len(skin): return out
    A = P[a_idx]; t = arm_param(A)
    edges = np.linspace(0, 1, bins + 1); mids = (edges[:-1] + edges[1:]) / 2
    disp = np.zeros((bins, 3)); have = np.zeros(bins, bool)
    skin = np.asarray(skin, float)
    for i in range(bins):
        sel = (t >= edges[i]) & (t <= edges[i + 1])
        if not sel.any() or mids[i] < start: continue
        cl = A[sel].mean(0)
        q = skin[np.argmin(((skin - cl) ** 2).sum(1))]
        d = q - cl; L = np.linalg.norm(d)
        if L < 1e-9: continue
        w = smoothstep(mids[i], start, 1.0)
        disp[i] = w * (d + d / L * depth); have[i] = True
    if not have.any(): return out
    for k in range(3):
        disp[:, k] = np.convolve(np.pad(disp[:, k], 1, mode="edge"), np.ones(3) / 3, mode="valid")
    for k in range(3): out[a_idx, k] = np.interp(t, mids, disp[:, k])
    return out


# ---- Blender part ----
def _pts(o, M):
    a = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", a); a = a.reshape(-1, 3)
    return a @ np.array(M)[:3, :3].T + np.array(M)[:3, 3]


def _attr(me, name):
    at = me.attributes.get(name)
    if at is None or at.domain != "POINT": return None, None
    v = np.empty(len(me.vertices), np.float32); at.data.foreach_get("value", v)
    return at, v.astype(float)


def _sink_tips(g, M, skin):
    """Bends the end of each (cut) temple arm into the skin (tip_sink); GOLDCANDLE_GRIX_ARM_TIPS=0 off. Returns the
    largest move per side in mm."""
    if os.environ.get("GOLDCANDLE_GRIX_ARM_TIPS", "1") == "0": return {}
    P = _pts(g, M)
    front = P[:, 1].min()
    arm_all = (np.abs(P[:, 0]) > .35 * np.abs(P[:, 0]).max()) & (P[:, 1] > front + .02 * max(np.ptp(P[:, 1]), 1e-6) + .01)
    D = np.zeros_like(P); out = {}
    for s in (1, -1):
        arm = arm_all & (np.sign(P[:, 0]) == s)
        d = tip_sink(P, arm, skin)
        D += d; m = float(np.linalg.norm(d, axis=1).max()) if len(d) else 0.0
        if m > 1e-5: out["L" if s > 0 else "R"] = round(m * 1000, 1)
    if not out: return {}
    Mi = np.linalg.inv(np.array(M))
    L = (P + D) @ Mi[:3, :3].T + Mi[:3, 3]
    g.data.vertices.foreach_set("co", L.astype(np.float32).ravel()); g.data.update()
    return out


def _cut_arms(g, M, hair, hair_fade, hair_tris, skin, scalp):
    """Delete each temple arm's vertices past its hair line and cap the open end."""
    import bmesh
    P = _pts(g, M)
    front = P[:, 1].min()
    arm_all = (np.abs(P[:, 0]) > .35 * np.abs(P[:, 0]).max()) & (P[:, 1] > front + .02 * max(np.ptp(P[:, 1]), 1e-6) + .01)
    vis = hair_fade[hair_tris].mean(1) > .5 if hair_tris is not None and len(hair_tris) else np.zeros(0, bool)
    cuts = {}
    for s in (1, -1):
        arm = arm_all & (np.sign(P[:, 0]) == s)
        if arm.sum() < 8: continue
        tris = hair[hair_tris[vis]] if len(vis) else np.zeros((0, 3, 3))
        if len(tris): tris = tris[(np.sign(tris[:, :, 0].mean(1)) == s)]

        def covered(st, tris=tris, s=s):
            out = np.zeros(len(st), bool)
            if len(tris):   # under a visible hair card standing at least as far out as the arm
                outer = tris[np.abs(tris[:, :, 0]).max(1) >= np.abs(st[:, 0]).min() - .002]
                out |= tri_cover(st[:, 1:], outer[:, :, 1:])
            if scalp is not None:   # or on hair-painted skin (the scalp paint reads as hair)
                side = np.sign(skin[:, 0]) == s
                idx = np.nonzero(side)[0]
                d = ((st[:, None, :] - skin[idx][None, :, :]) ** 2).sum(2)
                out |= scalp[idx[np.argmin(d, 1)]] > .5
            return out
        cut = temple_cut(P[arm], covered)
        if cut is not None: cuts[s] = cut
    if not cuts: return {}
    gone = np.zeros(len(P), bool)
    for s, cut in cuts.items(): gone |= arm_all & (np.sign(P[:, 0]) == s) & (P[:, 1] > cut)
    bm = bmesh.new(); bm.from_mesh(g.data); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.nonzero(gone)[0]], context="VERTS")
    rim = [e for e in bm.edges if e.is_boundary]
    if rim: bmesh.ops.holes_fill(bm, edges=rim, sides=0)
    bm.to_mesh(g.data); bm.free(); g.data.update()
    return {("L" if s > 0 else "R"): round(c, 4) for s, c in cuts.items()} | {"verts": int(gone.sum())}


def _under_hair(pts, hair, tris, reach=.09):
    """True for each skin point that has a visible hair card straight out from the head (away from its middle)."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    if not len(tris): return np.zeros(len(pts), bool)
    bvh = BVHTree.FromPolygons([Vector(v) for v in hair], [list(map(int, t)) for t in tris])
    mid = np.array([0.0, np.median(hair[:, 1]), np.median(hair[:, 2])])
    out = np.zeros(len(pts), bool)
    for i, p in enumerate(pts):
        n = p - mid; n[1] *= .3; ln = np.linalg.norm(n)
        if ln < 1e-6: continue
        hit = bvh.ray_cast(Vector(p), Vector(n / ln), reach)
        out[i] = hit[0] is not None
    return out


def apply(body, key_name="gc-wow-ears"):
    """body: Grix's face mesh after grix_wow_look added its ear key. Returns a small summary dict."""
    import bpy
    if not on(): print("HAIR EARS off", flush=True); return {}
    me = body.data; kb = me.shape_keys.key_blocks if me.shape_keys else {}
    if key_name not in kb: print("HAIR EARS skipped: no ear key", flush=True); return {}
    if body.get(DONE): return {}   # once per scene: the fades multiply and the arms would be cut again
    import grix_wow_look as W
    base = W._co(me, kb[0]); mixed = base.copy()
    for k in kb[1:]:
        if k.name == key_name: continue
        if k.value and not k.mute: mixed += k.value * (W._co(me, k) - W._co(me, k.relative_key))
    move = (W._co(me, kb[key_name]) - base) * kb[key_name].value
    zone = ear_zone(move); now = mixed + move
    ed = np.empty(len(me.edges) * 2, int); me.edges.foreach_get("vertices", ed)
    out = {}
    ear_now = now[zone > .05]
    root_top = []
    for s in (1, -1):   # top of the ear root: highest point of the lightly moving band next to the head
        r = now[(zone > .05) & (zone < .6) & (np.sign(now[:, 0]) == s)]
        root_top.append(float(np.percentile(r[:, 2], 90)) if len(r) > 4 else None)
    inv = np.array(body.matrix_world.inverted())
    hair_obj = next((o for o in bpy.data.objects if o.type == "MESH" and o.parent == body.parent
                     and "short04" in o.name and "grix_hair_fade" in o.data.attributes), None)
    hair = fade = tris = None
    if hair_obj is not None:
        hair = _pts(hair_obj, inv @ np.array(hair_obj.matrix_world))
        fat, fade = _attr(hair_obj.data, "grix_hair_fade")
        new = fade * hair_keep(hair, ear_now, root_top)
        fat.data.foreach_set("value", new.astype(np.float32)); hair_obj.data.update()
        out["hair"] = int(((fade > .5) & (new < .5)).sum()); fade = new
        hm = hair_obj.data; hm.calc_loop_triangles()
        tris = np.empty(len(hm.loop_triangles) * 3, int); hm.loop_triangles.foreach_get("vertices", tris); tris = tris.reshape(-1, 3)
    at, scalp = _attr(me, "grix_scalp")
    if at is not None:
        keep = scalp_keep(now, zone, edges=ed)
        if tris is not None:
            near = (nearest_dist(now, ear_now) < HAIR["bare"]) & (scalp > .05)
            cov = np.ones(len(now), bool); cov[near] = _under_hair(now[near], hair, tris[fade[tris].mean(1) > .5])
            keep = np.minimum(keep, bare_keep(cov, nearest_dist(now, ear_now), edges=ed))
        new = scalp * keep
        at.data.foreach_set("value", new.astype(np.float32)); out["scalp"] = int(((scalp > .3) & (new < .3)).sum()); scalp = new
    glasses = next((o for o in bpy.data.objects if o.type == "MESH" and o.parent == body.parent
                    and "glasses" in o.name.lower()), None)
    if glasses is not None:
        out["temples"] = _cut_arms(glasses, inv @ np.array(glasses.matrix_world), hair, fade, tris, now, scalp)
        out["tips"] = _sink_tips(glasses, inv @ np.array(glasses.matrix_world), now)
    body[DONE] = True; me.update()
    print("HAIR EARS", out, flush=True)
    return out
