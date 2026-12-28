# Trigger Check

A foreground input test for the REDMAGIC 9S Pro on LineageOS 23.2. The app requests no permissions, writes no logs and runs no service. It accepts F7 from nubia_tgk_aw_sar0_ch0 and F8 from nubia_tgk_aw_sar1_ch0. Other keys follow Android's usual handling. A different firmware mapping can cause a false negative.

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
