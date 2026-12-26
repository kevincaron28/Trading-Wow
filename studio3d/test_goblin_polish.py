"""Pure checks for goblin_polish.py (no Blender): ears keep their root and tip height and grow at mid-length,
teeth taper toward the tip, the switch exists."""
import numpy as np
import goblin_polish as GP


def _ear(side=1, n=400, seed=1):
    r = np.random.default_rng(seed)
    t = r.uniform(0, 1, n)
    x = side * (.07 + .10 * t); z = 1.6 + .03 * t + r.uniform(-.015, .015, n) * (1 - .7 * t); y = r.uniform(-.004, .004, n)
    return np.stack([x, y, z], 1), t


def test_ear_grows_at_mid_length_and_keeps_root():
    p, t = _ear()
    d, n = GP.ear_delta(p, np.ones(len(p), bool), 1, broad=1.4, long=1.0, tilt_deg=0.0)
    assert n == len(p)
    root = np.abs(p[:, 0]) <= np.percentile(np.abs(p[:, 0]), 30)
    assert np.abs(d[root]).max() < 1e-3
    mid = (t > .4) & (t < .6)
    before = np.ptp(p[mid, 2]); after = np.ptp((p + d)[mid, 2])
    assert after > before * 1.2


def test_ear_longer_and_tilt_lowers_the_tip():
    p, t = _ear(-1)
    d, _ = GP.ear_delta(p, np.ones(len(p), bool), -1, broad=1.0, long=1.1, tilt_deg=-10)
    tip = t > .9
    assert (np.abs((p + d)[tip, 0]) > np.abs(p[tip, 0])).all()
    assert (p + d)[tip, 2].mean() < p[tip, 2].mean()


def test_other_side_untouched():
    p, _ = _ear(1)
    d, n = GP.ear_delta(p, np.ones(len(p), bool), -1)
    assert n == 0 and not d.any()


def test_teeth_taper_to_a_point():
    # 8 box teeth along x, upper row (z 0..1 above mid) pointing down
    co, lab = [], []
    for i in range(8):
        for zz in np.linspace(0, 1, 5):
            for xx in (-.4, .4):
                for yy in (-.3, .3):
                    co.append((i * 2 + xx, yy, 2 + zz)); lab.append(i)
                    co.append((i * 2 + xx, yy, -2 - zz)); lab.append(100 + i)
    co = np.array(co, float); lab = np.array(lab)
    d, done = GP.teeth_delta(co, lab, .6)
    assert done == 16
    up = (lab < 100); tip = up & (co[:, 2] == 2)
    assert np.abs((co + d)[tip, 0] - np.round(co[tip, 0] / 2) * 2).max() < .4 * .5
    root = up & (co[:, 2] == 3)
    assert np.abs(d[root]).max() == 0


def test_islands():
    lab = GP.islands(5, np.array([[0, 1], [1, 2], [3, 4]]))
    assert lab[0] == lab[2] and lab[3] == lab[4] and lab[0] != lab[3]


def test_specs_and_switch():
    assert GP.spec_for("nobody") == GP.SPEC["grix"]
    assert "legs" in GP.SPEC["zip"] and "legs" not in GP.SPEC["grix"]


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
