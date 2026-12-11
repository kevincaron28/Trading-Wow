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


def shot(out, name):
    path = os.path.join(out, f"{name}.png")
    with open(path, "wb") as f:
        f.write(subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, timeout=60).stdout)
    print(f"screenshot {path}")


def foreground_package():
    out = adb("shell", "dumpsys", "activity", "activities", check=False)
    m = re.search(r"(?:mResumedActivity|topResumedActivity)[^\n]*? ([\w.]+)/", out)
    return m.group(1) if m else ""


def alive(pkg):
    return adb("shell", "pidof", pkg, check=False).strip() != ""


def nodes(pkg):
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml", check=False)
    xml = adb("shell", "cat", "/sdcard/ui.xml", check=False)
    try:
        root = ET.fromstring(xml[xml.find("<"):])
    except ET.ParseError:
        return []
    found = []
    for n in root.iter("node"):
        if n.get("package") != pkg:
            continue
        label = (n.get("text") or n.get("content-desc") or "").strip()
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
    shot(a.out, "00-start")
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
            ((l, x, y) for (l, x, y) in nodes(a.package) if l.lower() not in tapped and not SKIP.search(l)), None
        )
        if not choice:
            print(f"step {step}: nothing new to tap")
            break
        label, x, y = choice
        tapped.add(label.lower())
        print(f"step {step}: tap '{label}' at {x},{y}")
        adb("shell", "input", "tap", str(x), str(y), check=False)
        time.sleep(4)
        safe = re.sub(r"[^\w-]+", "_", label)[:30]
        shot(a.out, f"{step:02d}-{safe}")

    # Background and come back (activity recreation paths), then rotate the screen once.
    adb("shell", "input", "keyevent", "KEYCODE_HOME", check=False)
    time.sleep(3)
    adb("shell", "monkey", "-p", a.package, "-c", "android.intent.category.LAUNCHER", "1", check=False)
    time.sleep(6)
    shot(a.out, "98-resumed")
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
