# Nubia Trigger Mapper

**Experimental.** This companion app uses an optional Android accessibility service. Building or installing the app leaves the service disabled. No root or platform signing key is needed. See [Trigger Check](../trigger-check/) for the separate input tester.

## What it does

- Select Trigger Check or a launchable app marked as a game by Android. Profiles start disabled. App categorization can omit games.
- Set each shoulder to original key, single tap, Back, Home or ignore. The [shared input matcher](../trigger-input/Shoulder.java) supports the individual Nubia sensors and their grouped goodix_fp input device. Holds do not auto-repeat.
- Save the profile, or use **Save & position targets in app** for a tap action. Drag the translucent L and R squares until their centers cover the desired controls. Save the targets within 45 seconds. The editor temporarily blocks app touches. Cancel discards target changes, leaving the saved actions in place.
- Positions are separate per app, display size and rotation. Reopen the editor after rotating. A missing target passes the original key through.

## Safety and limits

The Android [accessibility key filter](https://developer.android.com/reference/android/accessibilityservice/AccessibilityServiceInfo#FLAG_REQUEST_FILTER_KEY_EVENTS) can receive key events across apps. Other key filters can conflict. The service checks window package changes, filters the shoulder devices and requests gesture capability. It does not request screen content access, storage permissions or Internet access. No input history is written. Profiles use app-private local preferences.

Window events can lag focus changes. Use only on a test device with harmless targets. Avoid multi-window, external displays, sensitive apps and purchase buttons. Disable the service after testing. The service cannot guarantee a tap stays in a game during a focus change. Android's [dispatchGesture](https://developer.android.com/reference/android/accessibilityservice/AccessibilityService#dispatchGesture(android.accessibilityservice.GestureDescription,%20android.accessibilityservice.AccessibilityService.GestureResultCallback,%20android.os.Handler)) can cancel active touches. Simultaneous aiming, rapid fire, held taps and drag gestures are unsupported. Check the game's input rules.

## On-device results

On LineageOS 23.2 for tiro, Settings → Nubia → Trigger mappings opened the companion. In Trigger Check, the right shoulder retained F8 and the left tapped Reset Counts. This proves a single tap in the tester. In-game multitouch, other apps and other rotations still need physical testing.

The portrait overlay started 93 pixels below the display origin. Target positions are stored in screen coordinates. Subtract the overlay location for both initial layout and drag updates. The corrected marker had identical bounds before saving and after reopening. The host regression test covers ten save/restore cycles.

## Build and test

Follow the [tester build requirements](../trigger-check/README.md#build), running this directory's build.sh instead. It creates out/TriggerMapper.apk using a fresh disposable test key. Keep this APK separate from Settings. Reinstalling with a new key requires removing the old test build and loses profiles.

1. Verify both counters in Trigger Check with the mapper disconnected.
2. If comfortable with the capabilities, enable Nubia Trigger Mapper in Android Accessibility. Leave the phone's security protections intact. Stop if Android blocks activation.
3. Pick Trigger Check. Enable its profile, set left to Ignore and leave right on Original key. Save and reopen Trigger Check. Only the right card should increment.
4. Change left to Tap screen. Use the editor to place L over Reset Counts. Increment the right counter, release, then press left. Expect both counts to reset.
5. Reset the profile. Disable the accessibility service in Android Settings and verify both counters again. Uninstalling the mapper removes its local profiles. The separately built Settings shortcut hides when the companion is absent.

Record physical test results separately from build success. No action is guaranteed on a different input layout or OS version.

## Troubleshooting a missed mapping

With the tester visible and an authorized USB connection, inspect the service without opening an Android UI automation session.

```sh
adb -d shell dumpsys activity service org.redmagicworkstation.triggermapper/.MappingService | grep 'Mapper status'
```

The service reports current routing state and one volatile outcome code. It retains no key history, package names or target coordinates in this diagnostic. A completed gesture means Android finished dispatch. Verify the intended effect on screen too. If focus is unavailable the service passes through input. Switch away and reopen the intended app so Android can report a fresh window event.

After the first rooted boot both keys twice passed through in the tester. After updating the service and relaunching the tester, the left tap reset both counts and Android reported completion. Running uiautomator dump during testing caused the service to reconnect with focus waiting. Avoid it during trigger tests. The original misses remain unexplained.

## Game Space switch

Choose **Original keys** for pass-through, **Show ON and OFF** for a diagnostic toast, or **Tiro Desktop** for the [matching desktop app](../desktop-host/). The mapper checks the internal gpio-keys_nubia device, scan codes 398 and 399 and the corresponding Android PROG_RED and PROG_GREEN keys. It ignores external keyboards and repeat presses. The service keeps only the most recent handled direction, age and routing result in memory. The desktop mode checks the host signature and can request an idle exit with a signature permission. No network permission is added to the mapper.

For repeatable in-place development updates, supply MAPPER_KEYSTORE and MAPPER_PASSWORD_FILE outside the repository. The default disposable identity is suitable only for an isolated test installation. Android requires the same signing identity for an update that retains profiles.


### Diagnosing an unresponsive switch

Run `adb -d shell dumpsys activity service org.redmagicworkstation.triggermapper/.MappingService` after moving the switch on an unlocked phone. Check `sliderAgeMs` to distinguish a new event from an earlier one. A value of -1 means no eligible event since service creation. `sliderResult=exit-requested` indicates the mapper sent OFF. Check `adb -d logcat -d -s TiroDesktop:I` for delivery and backgrounding. The on-screen buttons do not update the physical switch result. No event history is stored.
