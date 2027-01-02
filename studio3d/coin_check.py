"""Grix's coin never plays without his hand (Kevin, Jan 1 2027: "Fix both", the coin that hung by his ear on the Jan 1 daily).

The coin's path is baked along his right hand when he is performed (grix_motion._coin). Whatever keys that arm later, in
the shared newsroom, leaves the coin where it was. On Jan 1 the sign-off left him alone for 2.0 s: just enough for
grix_motion to key the flip (2.0), too short for show_habits to call it the show's habit (2.1), so show_emotes keyed a
salute over the same seconds and the coin flew by itself. Now:

* show_habits.perform() keeps the flip only when it is the show's habit, so one rule decides;
* show_emotes never keys a move over the seconds the coin is up (windows());
* grix_motion bakes the coin after the hand's way home is keyed, so it rides down in the hand instead of staying up;
* and after every arm key is in, apply() measures the coin against the hand on every frame it shows. If they are apart on
  any of them, the coin is not rendered in that show: his hand moves alone, never the coin.

apart() is plain Python (test_coin_check.py). Render cost: none. Never stops a show.
"""
NAME = "GoldCandle flip coin"
NEAR = .6       # hand lengths: how far beside the thumb the coin may be (it is baked on the thumbnail, breathing moves it a little)
RISE = 2.5      # hand lengths: how far above the thumb a toss may take it
UNDER = .45     # hand lengths: how far below it
REST = .8       # hand lengths: coin to thumb, all ways, on the first and last frames it shows (it starts and ends in the hand)
FPS = 30


def apart(samples):
    """Frames where the coin is not with the hand. samples: [(frame, (dx, dy, dz) from the thumb to the coin, hand length)]
    in show order, for the frames the coin shows."""
    bad = []
    for k, (f, (dx, dy, dz), hand) in enumerate(samples):
        h = max(1e-6, hand); side = (dx * dx + dy * dy) ** .5 / h; up = dz / h
        ends = k == 0 or k == len(samples) - 1
        if side > NEAR or up > RISE or up < -UNDER or (ends and (side * side + up * up) ** .5 > REST): bad.append(f)
    return bad


# ----------------------------------------------------------------------------- Blender

def coins():
    import bpy
    return [o for o in bpy.data.objects if o.name.split(".")[0] == NAME]


def shown(coin, end):
    """Frames the coin is rendered on: not hidden, and not shrunk away."""
    import show_habits as SH
    fcs = SH._fcurves(coin)
    if fcs is None: return []
    hide, size = fcs.find("hide_render"), fcs.find("scale", index=0)
    if hide is None: return []
    top = max((k.co.y for k in size.keyframe_points), default=1.0) if size else 1.0
    return [f for f in range(1, end + 1) if hide.evaluate(f) < .5 and (size is None or size.evaluate(f) > .3 * top)]


def windows(scene):
    """[(start, end, "grix")] seconds his coin is up and the half second his hand takes to get there, for show_emotes' avoid list."""
    out = []
    for c in coins():
        fr = shown(c, scene.frame_end)
        if fr: out.append(((fr[0] - 1) / FPS - .5, (fr[-1] - 1) / FPS, "grix"))
    return out


def measure(scene, rig, coin):
    sc = []
    pb = rig.pose.bones; th, wr, f3 = pb.get("finger1-3.R"), pb.get("wrist.R"), pb.get("finger3-1.R")
    if not th or not wr or not f3: return sc
    for f in shown(coin, scene.frame_end):
        scene.frame_set(f); m = rig.matrix_world
        d = coin.matrix_world.translation - m @ th.tail
        sc.append((f, tuple(d), (m @ f3.head - m @ wr.head).length * 2))   # wrist to knuckle is half a hand
    return sc


def apply(scene, rigs):
    """In show_stage.py, after the last arm key: take the coin out of the show when it is not with his hand."""
    rig = (rigs.get("grix") or (None,))[0]; out = []
    for coin in coins():
        s = measure(scene, rig, coin) if rig is not None else []
        if not s: continue
        bad = apart(s)
        far = max((dx * dx + dy * dy) ** .5 / h for _, (dx, dy, _), h in s); up = max(d[2] / h for _, d, h in s)
        if bad:
            coin.animation_data_clear(); coin.hide_render = True; coin.hide_viewport = True
        out.append(dict(frames=(s[0][0], s[-1][0]), apart=len(bad), beside=round(far, 2), up=round(up, 2), hidden=bool(bad)))
        print("STAGE coin: frames %d-%d, at most %.2f hand beside and %.2f above his thumb, %s" % (
            s[0][0], s[-1][0], far, up, "NOT WITH HIS HAND on %d frames, left out" % len(bad) if bad else "with his hand"), flush=True)
    scene.frame_set(1)
    return out
