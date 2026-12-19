"""Ears that act: two shape keys, Grix_EarDroop (bad news) and Grix_EarPerk (good news, or a word he likes).

The MPFB rig has no ear bones, so the keys are made from the finished head: each ear turns about its root, nothing at the
root and lobe (the earrings hang there) and the most at the tip. Made once per face, before the performance is keyed."""
import math
import bpy
import numpy as np

KEYS = dict(Grix_EarDroop=-30.0, Grix_EarPerk=15.0)      # degrees at the tip


def ensure(base):
    ks = base.data.shape_keys
    if ks is None or "Grix_EarDroop" in ks.key_blocks: return False
    n = len(base.data.vertices)
    def co(kb): a = np.empty(n * 3, np.float32); kb.data.foreach_get("co", a); return a.reshape(-1, 3)
    live = {fc.data_path.split('"')[1] for fc in (ks.animation_data.action.fcurves if ks.animation_data and ks.animation_data.action else []) if '"' in fc.data_path}
    ref = co(ks.reference_key); p = ref.copy()
    for kb in ks.key_blocks[1:]:
        if kb.value and kb.name not in live and not kb.mute: p += kb.value * (co(kb) - co(kb.relative_key))
    g = base.vertex_groups.get("head")
    if g is None: return False
    w = np.array([next((x.weight for x in v.groups if x.group == g.index), 0.0) for v in base.data.vertices]); head = w > .5
    if head.sum() < 100: return False
    cx = float(np.median(p[head, 0])); r = np.abs(p[:, 0] - cx); tip = r[head].max()
    # the skull is the wide band of points; the ear starts where the sideways reach leaves it
    root = float(np.quantile(r[head], .80)); root = min(max(root, .42 * tip), .58 * tip)
    s = np.clip((r - root) / (tip - root), 0, 1) * head; s = s * s * (3 - 2 * s)
    for name, deg in KEYS.items():
        d = np.zeros_like(p)
        for side in (-1, 1):
            m = (s > 0) & (np.sign(p[:, 0] - cx) == side)
            if not m.any(): continue
            near = m & (r < root + .18 * (tip - root)); piv = p[near].mean(0) if near.any() else p[m].mean(0)
            a = np.radians(deg) * s[m] * side; x, z = p[m, 0] - piv[0], p[m, 2] - piv[2]
            d[m, 0] = x * np.cos(a) - z * np.sin(a) - x; d[m, 2] = x * np.sin(a) + z * np.cos(a) - z
        kb = base.shape_key_add(name=name, from_mix=False); kb.data.foreach_set("co", (ref + d).astype(np.float32).ravel()); kb.value = 0
    print("EARS keys made: root %.3f tip %.3f, %d points" % (root, tip, int((s > 0).sum())), flush=True)
    return True
