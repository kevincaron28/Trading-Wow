#!/usr/bin/env bash
# Starts an Android emulator on a GitHub Linux runner and runs scripts/android-smoke.py against an APK.
# Usage: android-emulator-smoke.sh APK PACKAGE OUT_DIR
# (The android-emulator-runner action broke on the December 2026 runner images: its cmdline-tools install fails
# because the image already has that folder, so this uses the SDK tools that are already on the runner.)
set -euo pipefail
apk=$1 pkg=$2 out=$3
here=$(cd "$(dirname "$0")" && pwd)
image="system-images;android-35;google_apis;x86_64"
sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-/usr/local/lib/android/sdk}}
# avdmanager and the emulator must agree on where AVDs live.
export ANDROID_USER_HOME="$HOME/.android" ANDROID_AVD_HOME="$HOME/.android/avd"
mkdir -p "$ANDROID_AVD_HOME"
export PATH="$sdk/cmdline-tools/latest/bin:$sdk/platform-tools:$sdk/emulator:$PATH"

# Hardware acceleration (KVM) makes the emulator usable on these runners.
echo 'KERNEL=="kvm", GROUP="kvm", MODE="0666", OPTIONS+="static_node=kvm"' | sudo tee /etc/udev/rules.d/99-kvm4all.rules >/dev/null
sudo udevadm control --reload-rules
sudo udevadm trigger --name-match=kvm
ls -l /dev/kvm

# The emulator links PulseAudio and libGL even with -noaudio; the runner image no longer ships them.
sudo apt-get update -qq >/dev/null && sudo apt-get install -y -qq libpulse0 libgl1 libnss3 libxcomposite1 libxcursor1 libxi6 libxtst6 >/dev/null
yes | sdkmanager --licenses >/dev/null || true
sdkmanager --install "platform-tools" "emulator" "$image" | tr "\r" "\n" | grep -v "%" | tail -3
emulator -version | head -1 || true
emulator -accel-check || true
echo no | avdmanager create avd -n smoke -k "$image" --force -p "$ANDROID_AVD_HOME/smoke.avd"
emulator -list-avds
nohup emulator -avd smoke -no-window -gpu swiftshader_indirect -noaudio -no-boot-anim -camera-back none \
  -no-snapshot -accel on >"$RUNNER_TEMP/emulator.log" 2>&1 &
fail() { echo "::error::$1"; echo "--- emulator log"; tail -80 "$RUNNER_TEMP/emulator.log"; exit 1; }
timeout 300 adb wait-for-device || fail "The emulator did not start within 5 minutes"
for i in $(seq 1 120); do
  [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = "1" ] && break
  sleep 5
done
[ "$(adb shell getprop sys.boot_completed | tr -d '\r')" = "1" ] || fail "The emulator did not finish booting"
for s in window_animation_scale transition_animation_scale animator_duration_scale; do adb shell settings put global $s 0; done
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard || true
status=0
python3 -u "$here/${WALK:-android-smoke.py}" "$apk" "$pkg" "$out" || status=$?
adb emu kill || true
exit $status
