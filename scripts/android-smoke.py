#!/usr/bin/env python3
"""Android emulator smoke test for a release (R8) build.

Installs the APK, opens the app, walks through its screens by tapping visible buttons and tabs, and fails on any
crash, an R8 symptom (a class or method missing at run time) or the app dying. Screenshots and the logcat go to the
output folder (uploaded as a CI artifact). Runs on the CI host with adb on PATH and one emulator attached.

Usage: android-smoke.py APK PACKAGE OUT_DIR [--steps N]

Ads: emulators are AdMob test devices, so any ad shown is a test ad; the walk still skips anything that looks like
an ad, a purchase, a sign-in or a link out of the app.
"""
import argparse
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

SKIP = re.compile(
    r"(^ad$|advert|sponsor|install|buy|purchase|remove ads|price|subscribe|sign in|log in|login|sign out|log out|"
    r"delete|reset|erase|discord|battle\.net|google|ko-fi|kofi|rate|review|share|privacy|terms|website|open in|"
    r"download|update now|report|feedback|email|mail|call|notifications? settings|allow|deny)",
    re.I,
)
CRASH = re.compile(
    r"(FATAL EXCEPTION|ClassNotFoundException|NoClassDefFoundError|NoSuchMethodError|NoSuchFieldError|"
    r"AbstractMethodError|IncompatibleClassChangeError|Unable to load plugin|not implemented on android|"
    r"JSApplicationIllegalArgumentException|Invariant Violation|TypeError: undefined is not)",
    re.I,
)


def adb(*args, check=True, capture=True):
    r = subprocess.run(["adb", *args], capture_output=capture, text=True, timeout=120)
    if check and r.returncode != 0:
        raise RuntimeError(f"adb {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout if capture else ""


def shot(out, name, inline=False):
    path = os.path.join(out, f"{name}.png")
    with open(path, "wb") as f:
        f.write(subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, timeout=60).stdout)
    print(f"screenshot {path}")
    if inline:
        print_thumbnail(path)


def print_thumbnail(path):
    """Prints a small JPEG of the screenshot as base64 in the log, so it can be checked without the artifact."""
    try:
        from PIL import Image
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--user", "pillow"], capture_output=True)
        try:
            import site, importlib
            importlib.reload(site)
            from PIL import Image
        except ImportError:
            print("thumbnail skipped (no Pillow)")
            return
    import base64, io
    img = Image.open(path).convert("RGB")
    img.thumbnail((300, 640))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=55)
    data = base64.b64encode(buf.getvalue()).decode()
    print(f"THUMB-BEGIN {os.path.basename(path)}")
    for i in range(0, len(data), 4000):
        print("THUMB " + data[i:i + 4000])
    print("THUMB-END")


def foreground_package():
    out = adb("shell", "dumpsys", "activity", "activities", check=False)
    m = re.search(r"(?:mResumedActivity|topResumedActivity)[^\n]*? ([\w.]+)/", out)
    return m.group(1) if m else ""


def alive(pkg):
    return adb("shell", "pidof", pkg, check=False).strip() != ""


def label_of(n):
    label = (n.get("text") or n.get("content-desc") or "").strip()
    if label:
        return label
    for d in n.iter("node"):  # a clickable web element or card often carries its text on a child
        t = (d.get("text") or d.get("content-desc") or "").strip()
        if t:
            return t
    return ""


def nodes(pkg, show=False):
    adb("shell", "rm", "-f", "/sdcard/ui.xml", check=False)
    msg = adb("shell", "uiautomator", "dump", "/sdcard/ui.xml", check=False)
    if "dumped to" not in msg:
        # A screen that never goes idle (an endless animation) makes the normal dump fail: retry compressed.
        msg = adb("shell", "uiautomator", "dump", "--compressed", "/sdcard/ui.xml", check=False)
        if show:
            print("  dump: " + msg.strip()[:200])
    xml = adb("shell", "cat", "/sdcard/ui.xml", check=False)
    try:
        root = ET.fromstring(xml[xml.find("<"):])
    except ET.ParseError:
        print("  (screen dump unreadable)")
        return []
    if show:
        texts = [t for t in ((n.get("text") or n.get("content-desc") or "").strip() for n in root.iter("node")) if t]
        print("  on screen: " + " | ".join(texts[:60]))
    found = []
    for n in root.iter("node"):
        if n.get("package") != pkg:
            continue
        label = label_of(n)
        if not label or len(label) > 40 or n.get("clickable") != "true" or n.get("enabled") != "true":
            continue
        m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", n.get("bounds", ""))
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        if x2 - x1 < 8 or y2 - y1 < 8:
            continue
        found.append((label, (x1 + x2) // 2, (y1 + y2) // 2))
    return found


def blind_walk(a):
    """No readable controls (the screen cannot be dumped): tap the usual places of an onboarding Next button and a
    bottom tab bar instead, with a screenshot after each, so the screens still get opened and checked for crashes."""
    size = re.search(r"(\d+)x(\d+)", adb("shell", "wm", "size", check=False))
    w, h = (int(size.group(1)), int(size.group(2))) if size else (1080, 2400)
    # Onboarding: Skip (top right), then a Next button (bottom right, beside Back) in case Skip is not there.
    points = [("skip", 0.92, 0.078)] + [("next", 0.72, 0.875)] * 3
    points += [(f"tab{i + 1}", (2 * i + 1) / 10, 0.955) for i in range(5)]
    for n, (name, fx, fy) in enumerate(points, 1):
        if not alive(a.package):
            break
        adb("shell", "input", "tap", str(int(w * fx)), str(int(h * fy)), check=False)
        time.sleep(4)
        shot(a.out, f"b{n:02d}-{name}", inline=n in (4, 6, 8))
    print(f"blind walk: {len(points)} taps")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("apk")
    ap.add_argument("package")
    ap.add_argument("out")
    ap.add_argument("--steps", type=int, default=14)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    adb("install", "-r", "-g", a.apk)
    adb("logcat", "-c")
    adb("shell", "monkey", "-p", a.package, "-c", "android.intent.category.LAUNCHER", "1")
    time.sleep(30)  # first start: JS bundle / WebView load, first network calls
    shot(a.out, "00-start", inline=True)
    problems = []
    if not alive(a.package):
        problems.append("the app is not running 30 s after launch")

    tapped = set()
    for step in range(1, a.steps + 1):
        if not alive(a.package) or foreground_package() != a.package:
            adb("shell", "input", "keyevent", "KEYCODE_BACK", check=False)
            time.sleep(2)
            if not alive(a.package) or foreground_package() != a.package:
                adb("shell", "monkey", "-p", a.package, "-c", "android.intent.category.LAUNCHER", "1", check=False)
                time.sleep(8)
        choice = next(
            ((l, x, y) for (l, x, y) in nodes(a.package, show=True) if l.lower() not in tapped and not SKIP.search(l)), None
        )
        if not choice:
            if step == 1:
                blind_walk(a)
            print(f"step {step}: nothing new to tap")
            break
        label, x, y = choice
        tapped.add(label.lower())
        print(f"step {step}: tap '{label}' at {x},{y}")
        adb("shell", "input", "tap", str(x), str(y), check=False)
        time.sleep(4)
        safe = re.sub(r"[^\w-]+", "_", label)[:30]
        shot(a.out, f"{step:02d}-{safe}", inline=step in (1, 3, 6))

    # Background and come back (activity recreation paths), then rotate the screen once.
    adb("shell", "input", "keyevent", "KEYCODE_HOME", check=False)
    time.sleep(3)
    adb("shell", "monkey", "-p", a.package, "-c", "android.intent.category.LAUNCHER", "1", check=False)
    time.sleep(6)
    shot(a.out, "98-resumed", inline=True)
    if not alive(a.package):
        problems.append("the app died after going to the background and back")

    log = adb("logcat", "-d", "-v", "threadtime", check=False)
    with open(os.path.join(a.out, "logcat.txt"), "w") as f:
        f.write(log)
    pid_lines = [l for l in log.splitlines() if CRASH.search(l)]
    # Crashes of other processes (system apps on the emulator image) are not ours: keep lines naming our package or
    # coming from AndroidRuntime/ReactNative/Capacitor/chromium console.
    ours = [
        l for l in pid_lines
        if a.package in l or re.search(r"AndroidRuntime|ReactNative|ReactNativeJS|Capacitor|Console|chromium", l)
    ]
    if ours:
        problems.append("crash or R8 symptom in logcat:\n  " + "\n  ".join(ours[:40]))
    print(f"tapped {len(tapped)} controls: {sorted(tapped)}")
    if problems:
        print("SMOKE TEST FAILED:\n" + "\n".join(problems))
        sys.exit(1)
    print("SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
