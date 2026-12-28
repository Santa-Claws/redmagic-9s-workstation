# Trigger Check

A foreground input test for the REDMAGIC 9S Pro on LineageOS 23.2. The app requests no permissions, writes no logs and runs no service. Android InputReader grouped both shoulder nodes with goodix_fp on the tested kernel. Filtering by individual node names alone dropped all events. The [shared matcher](../trigger-input/Shoulder.java) accepts this internal group or the original Nubia sensors, requires matching F7/65 or F8/66 key and scan codes, and rejects external and virtual devices. No fingerprint data is accessed. Other keys follow Android's usual handling. A different firmware mapping can cause a false negative.

## Build

Use a Linux host with JDK 17 or newer, zip and Android SDK Build Tools 36 on PATH. From this directory, with ANDROID_HOME pointing at the SDK, run

```sh
export ANDROID_JAR="$ANDROID_HOME/platforms/android-36/android.jar"
bash build.sh
```

The script creates out/TriggerCheck.apk with a new disposable test key on every build. It never uses ROM keys or installs anything. A new build needs the previous test package removed first because the signatures differ.

## Test

1. Install the APK on your own test device and enable Settings → Nubia → Trigger buttons.
2. Open Trigger Check. With both sensors released, tap Reset Counts.
3. Tap the F7 shoulder twice and F8 three times. The cards should show 2 and 3 and return to READY. Hold both together to check simultaneous events. Each count should increase only once while held.
4. Disable Trigger buttons, return to the app, reset and repeat. Check whether the counters stay at zero. Restore the original setting.

A pass confirms foreground key delivery. Each game or desktop still needs a binding. If a card stays idle, compare the device name, key layout and key codes on that firmware before changing the mapping. Uninstall Trigger Check from Android app settings when finished.

Verified on LineageOS 23.2 with both sensors enabled. Two left and three right taps followed by a simultaneous hold and release produced 3 left and 4 right with both cards READY. The kernel event counts matched.
