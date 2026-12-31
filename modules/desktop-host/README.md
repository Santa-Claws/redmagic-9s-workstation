# Tiro Desktop

An experimental local integration with [Trierarch 0.6.1](https://github.com/Beauty114514/trierarch-app/releases/tag/v0.6.1) and [Nubia Trigger Mapper](../trigger-mapper/). It has a separate Android app ID and a separate PRoot guest. Keep the original Trierarch installation available for fallback. Tiro Arch Terminal's restricted native chroot is another environment.

## Trust and build inputs

This repository contains the integration sources. It does not distribute a modified APK, desktop image, signing material or upstream libraries. See the [GPLv3 upstream source](https://github.com/Beauty114514/trierarch-app/tree/v0.6.1) and retain applicable notices and corresponding source if redistributing builds. The local APK is signed by its builder. It cannot receive upstream APK updates in place.

Set TRIERARCH_APK to the upstream release APK and ANDROID_JAR to the API 36 android.jar. Set MAPPER_KEYSTORE and MAPPER_PASSWORD_FILE to the same private development identity used by the mapper. Do not use a ROM platform key. With JDK 17 or newer, Android build tools and Python 3 on PATH, run `bash build.sh` here and in the mapper directory.

The build pins the release digest and signer, generates a separate manifest and adds a second DEX file and four guest scripts. It checks upstream resources, primary DEX and native libraries byte for byte. The release uses target API 28 and network access. Signature checks establish origin, not the safety of the prebuilt binaries. No root grant, Android storage permission, ADB daemon or input node is required by the host. PRoot is not a secure sandbox for untrusted code. Keep sensitive accounts and personal files out of this guest.

## Setup and removal

Install the local desktop APK before installing the matching mapper. At the first Tiro Desktop shell run `trierarch setup --runtime proot` over unmetered Wi-Fi. Wait for setup to return to the prompt. The download is approximately 1.7 GB before extraction. Return Home and launch again. The host creates separate rm9s and slider profiles and requests the slider profile via the bundled CLI.

The **Game Space switch** menu in Nubia Trigger Mapper provides original keys, direction messages or Tiro Desktop. The existing accessibility service must be enabled. The desktop icon also works independently of the switch. Use the floating Arch menu for the guest keyboard. Touch acts as a trackpad.

Starting with build 4, OFF moves the desktop task behind Android immediately. If a window is open, the guest keeps running and can use power. ON reopens that session if Android has kept it alive. To shut down, save work and close all guest windows before sliding OFF.

Only a matching signing identity may request idle exit. The guest checks for open clients twice before requesting compositor exit. Save your work first. Invalid replies or open windows block shutdown. Switch the mapper back to **Original keys** to disable integration. Back up guest work before uninstalling Tiro Desktop. Uninstalling removes this guest and its files.

## Verification

From this directory run `bash check-pair.sh` after both builds. Add `--usb` to compare both installed APKs with the local files and check the slider permission on one authorized USB phone. These checks do not change phone settings.

On an unlocked phone, start with the switch OFF. Slide ON and wait for the wallpaper. Open Kitty, then slide OFF. Verify that Android appears. Slide ON again and check that the same terminal returns. Close Kitty, slide OFF and wait for an idle exit. Verify that another ON produces a fresh desktop. Repeat with USB disconnected. Check separately after a normal reboot and unlock.

The profile can report running after the compositor exits. The host checks the private pipe and compositor before clearing a stale profile it started. If a launch stays black, record the transition and check only the host events with `adb -d logcat -d -s TiroDesktop:I`. Avoid force-stopping a session with unsaved work. Window checks cannot protect background jobs or prevent Android from reclaiming processes.

## Device results

On LineageOS 23.2 with build 4 and USB connected, two physical ON/OFF cycles resumed Hyprland and returned to Android Home. Hyprland and Kitty retained their process IDs. A separate direct idle request closed an empty desktop in 1.39 seconds. The latter test bypassed the switch. Background retention can vary with memory pressure.

With USB disconnected and wireless debugging disabled, two physical ON/OFF cycles each started a fresh desktop and returned to Android Home. No windows were opened. The host logged idle exit after 1.36 and 1.52 seconds from OFF handling. These are shutdown times. The Android foreground transition happens separately. After reconnection Hyprland was absent.

After a normal reboot the mapper reconnected automatically on first unlock. The desktop process stayed off until requested.

The first physical ON/OFF cycle after unlock also passed with USB connected. ON issued a desktop launch request. OFF moved the task to the background and the host logged idle exit after 1.36 seconds. Android Home had focus and Hyprland was no longer running. The launch log measures the request only. Time to the first visible frame remains unmeasured.
