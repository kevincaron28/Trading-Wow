#!/usr/bin/env python3
"""The 1.9.0 phone test (seven points) on an Android emulator, driven by what the screen says (uiautomator).

Usage: android-phone-test.py APK PACKAGE OUT_DIR   (called by android-emulator-smoke.sh, like android-smoke.py)

Never taps an ad: taps only the app's own controls, found by their label, and refuses a tap inside the banner.
Emulators are AdMob test devices, so the banner is Google's "Test Ad".
"""
import base64, importlib.util, io, os, re, subprocess, sys, time
import xml.etree.ElementTree as ET

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("smoke", os.path.join(here, "android-smoke.py"))
smoke = importlib.util.module_from_spec(spec); spec.loader.exec_module(smoke)
adb = smoke.adb
apk, pkg, out = sys.argv[1:4]
W, H = 1080, 2340
results, n = [], [0]


def picture(name):
    from PIL import Image
    n[0] += 1
    raw = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, timeout=60).stdout
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    base = f"{n[0]:02d}-{name}.jpg"
    img.save(os.path.join(out, base), "JPEG", quality=88)
    small = img.resize((540, img.height * 540 // img.width)); b = io.BytesIO(); small.save(b, "JPEG", quality=72)
    data = base64.b64encode(b.getvalue()).decode()
    print(f"SHOT-BEGIN {base}")
    for i in range(0, len(data), 4000): print("SHOT " + data[i:i + 4000])
    print("SHOT-END")
    return img


def tree():
    for extra in ([], ["--compressed"], []):
        adb("shell", "rm", "-f", "/sdcard/ui.xml", check=False)
        adb("shell", "uiautomator", "dump", *extra, "/sdcard/ui.xml", check=False)
        xml = adb("shell", "cat", "/sdcard/ui.xml", check=False)
        try: return ET.fromstring(xml[xml.find("<"):])
        except ET.ParseError: time.sleep(2)
    return ET.Element("none")


def box(e):
    m = re.match(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", e.get("bounds", ""))
    return tuple(map(int, m.groups())) if m else (0, 0, 0, 0)


def name_of(e): return (e.get("text") or e.get("content-desc") or "").strip()


def all_text(root): return [t for t in (name_of(e) for e in root.iter("node") if e.get("package") == pkg) if t]


def banner(root):
    """The ad's box: the largest view that holds the words "Test Ad" and starts below the middle of the screen."""
    found = None
    def walk(e, chain):
        nonlocal found
        chain = chain + [e]
        if name_of(e) == "Test Ad" or "Test Ad" in name_of(e):
            for c in chain:
                b = box(c)
                if b[1] > H // 2 and b[3] - b[1] < 500 and b[2] > b[0]: found = b; return
        for k in e:
            if found is None: walk(k, chain)
    walk(root, [])
    return found


def bar_top(root):
    ys = [box(e)[1] for e in root.iter("node") if name_of(e) in ("Watchlist", "Alerts", "Settings") and box(e)[1] > H * 0.8]
    return min(ys) if ys else H - 200


def find(root, label, exact=True, low=140, high=None, cls=None):
    high = high or H
    for e in root.iter("node"):
        t = name_of(e)
        if e.get("package") != pkg or not (t == label if exact else re.search(label, t)): continue
        if cls and cls not in e.get("class", ""): continue
        b = box(e)
        if b[2] - b[0] > 8 and b[3] - b[1] > 8 and low <= (b[1] + b[3]) // 2 <= high: return b
    return None


def tap_box(b, why):
    ad = banner(tree_last[0])
    x, y = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
    if ad and ad[1] <= y <= ad[3]: raise RuntimeError(f"'{why}' is under the ad at {ad}")
    print(f"tap '{why}' at {x},{y}"); adb("shell", "input", "tap", str(x), str(y)); time.sleep(3)


tree_last = [ET.Element("none")]


def screen():
    tree_last[0] = tree(); return tree_last[0]


def swipe(up=True, dist=900):
    dist = min(dist, int(H * 0.42)); y = int(H * 0.72) if up else int(H * 0.3)
    adb("shell", "input", "swipe", str(W // 2), str(y), str(W // 2), str(y - dist if up else y + dist), "700"); time.sleep(1.5)


def to_top():
    for _ in range(14): adb("shell", "input", "swipe", str(W // 2), str(int(H * 0.3)), str(W // 2), str(int(H * 0.75)), "120")
    time.sleep(3)


def seek(label, exact=True, swipes=14, margin=60, cls=None):
    for i in range(swipes + 1):
        r = screen(); ad = banner(r); high = (ad[1] if ad else bar_top(r)) - margin
        b = find(r, label, exact, int(H * 0.14), high, cls)
        if b: return b
        if i < swipes: swipe(dist=700)
    raise RuntimeError(f"'{label}' not found; on screen: {' | '.join(all_text(tree_last[0]))[:900]}")


def tab(label):
    r = screen(); b = find(r, label, True, int(H * 0.85))
    if not b: raise RuntimeError(f"tab {label} not found")
    tap_box(b, "tab " + label); time.sleep(3)


def say(title): print(f"  on screen ({title}): " + " | ".join(all_text(tree_last[0]))[:3500])


def note(text): print("NOTE " + text)


def point(no, title):
    def deco(f):
        if str(no) not in os.environ.get("POINTS", "1,2,3,3b,4,5,6,7").split(","): return
        print(f"=== POINT {no}: {title}")
        try: r = f(); results.append((no, title, "PASSED", r or ""))
        except Exception as e:
            print(f"!! {type(e).__name__}: {e}")
            try: picture(f"point{no}-problem"); say("problem")
            except Exception: pass
            results.append((no, title, "CHECK", str(e)[:600]))
    return deco


def explore(view):
    tab("Explore"); to_top()
    b = seek("Markets", swipes=1); tap_box(b, "Markets")
    b = seek(view, swipes=2); tap_box(b, view); time.sleep(7)


def cut_off(root):
    """Text that leaves the screen on the right."""
    return [name_of(e)[:60] for e in root.iter("node") if name_of(e) and e.get("package") == pkg and box(e)[2] > W]


os.makedirs(out, exist_ok=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--user", "--break-system-packages", "pillow"], capture_output=True)
import site; sys.path.append(site.getusersitepackages())
adb("shell", "wm", "size", f"{W}x{H}"); adb("shell", "wm", "density", "420")
adb("shell", "settings", "put", "system", "time_12_24", "12", check=False)
adb("install", "-r", "-g", apk)
print(adb("shell", "dumpsys", "package", pkg, check=False)[:0] + "\n".join(l.strip() for l in adb("shell", "dumpsys", "package", pkg, check=False).splitlines() if "version" in l.lower()))
adb("logcat", "-c")
adb("shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"); time.sleep(30)
first = picture("start"); W, H = first.size
print(adb("shell", "wm", "size"), adb("shell", "wm", "density"), "picture", first.size)
for _ in range(8):
    r = screen(); b = find(r, "Skip", True, 0)
    print("skip at", b, "of", len(list(r.iter("node"))), "nodes")
    if b: tap_box(b, "Skip"); time.sleep(12)
    elif find(r, "Settings", True, int(H * 0.8)): break
    else: time.sleep(5)
r = screen()
if find(r, "Retry"): note("the first price load failed; pressing Retry"); tap_box(find(r, "Retry"), "Retry"); time.sleep(12)
screen(); say("market"); picture("market")


@point(1, "Settings shows 1.9.0")
def p1():
    tab("Settings")
    b = seek(r"GoldCandle 1\.9\.0", exact=False, swipes=14); r = tree_last[0]
    picture("settings-version")
    if banner(r): note("a banner shows in Settings")
    return [t for t in all_text(r) if "GoldCandle 1.9.0" in t][0]


@point(2, "Level up: crafts, cost and buying list, nothing cut off")
def p2():
    explore("Level up")
    b = seek("Tailoring", swipes=3); tap_box(b, "Tailoring"); time.sleep(4)
    edits = lambda r: [e for e in r.iter("node") if "EditText" in e.get("class", "") and e.get("package") == pkg]
    for _ in range(4):
        r = screen(); fields = [box(e) for e in edits(r)]
        if len(fields) >= 2 and fields[1][3] < (banner(r) or (0, bar_top(r)))[1] - 40: break
        swipe(dist=350)
    for i, v in enumerate(("25", "150")):
        r = screen(); fields = [box(e) for e in edits(r)]
        tap_box(fields[i], f"field {i + 1}")
        adb("shell", "input", "keyevent", "KEYCODE_MOVE_END")
        for _ in range(4): adb("shell", "input", "keyevent", "KEYCODE_DEL")
        adb("shell", "input", "text", v)
        if i == 0: picture("typing")
        adb("shell", "input", "keyevent", "KEYCODE_ENTER"); time.sleep(4)
    r = screen(); vals = [(e.get("text") or "").split(",")[0] for e in edits(r)]
    note(f"skill and goal read {vals}"); picture("levelup-choices")
    cut, seen = [], []
    for i in range(24):
        r = screen(); cut += cut_off(r); seen += all_text(r)
        if i: picture(f"levelup-{i}")
        if find(r, "Copy for the GoldCandle addon", True, int(H * 0.14), (banner(r) or (0, bar_top(r)))[1]): break
        swipe(dist=700)
    say("list"); text = " | ".join(seen)
    missing = [w for w in ("Materials", "Shopping list") if w.lower() not in text.lower()]
    if vals[:2] != ["25", "150"]: raise RuntimeError(f"skill and goal are {vals}")
    if missing: raise RuntimeError(f"not seen: {missing}")
    if cut: raise RuntimeError(f"cut on the right: {sorted(set(cut))[:8]}")
    return "Tailoring 25 to 150"


@point(3, "Copy for the GoldCandle addon")
def p3():
    b = seek("Copy for the GoldCandle addon", swipes=20); tap_box(b, "Copy for the GoldCandle addon")
    r = screen(); picture("copied"); said = [t for t in all_text(r) if t.startswith("Copied.")]
    if not said: raise RuntimeError("no Copied message")
    return said[0]


@point("3b", "The copied line itself, pasted into the app's search box")
def p3b():
    time.sleep(8); tab("Watchlist"); r = screen(); b = find(r, "Search items", True, 60)
    tap_box(b, "Search items"); time.sleep(2); adb("shell", "input", "keyevent", "279"); time.sleep(2)
    r = screen(); vals = [e.get("text") for e in r.iter("node") if "EditText" in e.get("class", "")]
    print("PASTED " + str(vals)); picture("pasted")
    adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(1); adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(2)
    if smoke.foreground_package() != pkg: adb("shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"); time.sleep(8)
    if not any((v or "").startswith("GC1;") for v in vals): raise RuntimeError(f"the box holds {vals}")
    return next(v for v in vals if v.startswith("GC1;"))[:160]


@point(4, "Mining and Fishing show a guide")
def p4():
    got = []
    for prof, word in (("Mining", "Copper Ore"), ("Fishing", r"\d+ . \d+|to fish there")):
        explore("Level up"); b = seek(prof, swipes=4); tap_box(b, prof); time.sleep(4); picture(prof.lower())
        cut = []
        for i in range(5):
            swipe(dist=1000); r = screen(); cut += cut_off(r)
            if i in (0, 2): picture(f"{prof.lower()}-guide-{i}")
            if i == 2: say(prof)
            if any(re.search(word, t) for t in all_text(r)) and prof not in got: got.append(prof)
        if cut: raise RuntimeError(f"{prof}: cut on the right: {sorted(set(cut))[:8]}")
    if len(got) < 2: raise RuntimeError(f"guide seen only for {got}")
    return ", ".join(got)


@point(5, "Camp and Raid night open with prices")
def p5():
    got = []
    for view in ("Camp", "Raid night"):
        explore(view); r = screen(); say(view); picture(view.replace(" ", "-").lower()); swipe(dist=900); r = screen(); say(view + " lower"); picture(view.replace(" ", "-").lower() + "-lower")
        prices = [t for t in all_text(r) if re.search(r"\d+\s*[gsc]\b", t)]
        note(f"{view}: {len(prices)} texts with a price, such as {prices[:4]}")
        if len(prices) < 3: raise RuntimeError(f"{view}: prices {prices}")
        got.append(view)
    return ", ".join(got)


@point(6, "The banner fills the width and covers no button")
def p6():
    rows = []
    for t in ("Market", "Watchlist", "Chart", "Explore", "Alerts"):
        tab(t); ad = None
        for _ in range(8):
            r = screen(); ad = banner(r)
            if ad: break
            time.sleep(8)
        if not ad: rows.append((t, None)); picture(f"ad-{t.lower()}"); continue
        picture(f"ad-{t.lower()}")
        for _ in range(12): adb("shell", "input", "swipe", str(W // 2), str(int(H * 0.7)), str(W // 2), str(int(H * 0.2)), "120")
        time.sleep(3); r = screen(); ad = banner(r) or ad; under = []
        for e in r.iter("node"):
            if e.get("package") != pkg or e.get("clickable") != "true" or smoke.label_of(e) in ("", "Advertisement"): continue
            b = box(e); inside_ad = b[0] >= ad[0] and b[1] >= ad[1] and b[2] <= ad[2] and b[3] <= ad[3]
            if not inside_ad and b[1] < ad[3] and b[3] > ad[1] and b[3] - b[1] < H // 2: under.append((smoke.label_of(e)[:40], b))
        rows.append((t, ad, bar_top(r) - ad[3], under)); picture(f"ad-{t.lower()}-end")
    for row in rows: note(f"banner {row}")
    shown = [x for x in rows if x[1]]
    if not shown: raise RuntimeError("no ad loaded")
    if any(x[3] for x in shown): raise RuntimeError(f"controls overlap the banner: {[x[3] for x in shown if x[3]][:4]}")
    return f"shown on {[x[0] for x in shown]}, box {shown[0][1]} of {W} wide"


@point(7, "An episode plays, with no banner over it")
def p7():
    from PIL import ImageChops
    tab("Market"); to_top(); b = seek("See all episodes", exact=False, swipes=12); tap_box(b, "See all episodes"); time.sleep(6)
    r = screen(); say("episodes"); picture("episodes"); note(f"banner on the list: {banner(r)}")
    b = seek(r"^Play", exact=False, swipes=2); tap_box(b, "first episode"); time.sleep(15)
    r = screen(); say("player"); a = picture("episode-1"); ad = banner(r)
    time.sleep(6); c = picture("episode-2"); time.sleep(6); d = picture("episode-3")
    area = (0, int(H * 0.1), W, int(H * 0.8))
    moved = [sum(ImageChops.difference(x.crop(area), y.crop(area)).convert("L").point(lambda v: 255 if v > 40 else 0).histogram()[255:]) for x, y in ((a, c), (c, d))]
    note(f"changed pixels between pictures: {moved}; banner while open: {ad}")
    if ad: raise RuntimeError(f"a banner shows while the episode is open: {ad}")
    words = " ".join(all_text(r))
    if re.search(r"not a bot|unavailable|error", words, re.I): raise RuntimeError("YouTube's player says: " + words[-400:])
    if min(moved) < 5000: raise RuntimeError(f"the picture did not move ({moved})")
    return f"picture moves ({moved} pixels), no banner"


log = adb("logcat", "-d", "-v", "threadtime", check=False)
open(os.path.join(out, "logcat.txt"), "w").write(log)
ours = [l for l in log.splitlines() if smoke.CRASH.search(l) and (pkg in l or re.search(r"AndroidRuntime|Capacitor|Console|chromium", l))]
print("CRASH LINES: " + (" // ".join(ours[:10]) or "none"))
for x in results: print("RESULT " + " | ".join(map(str, x)))
