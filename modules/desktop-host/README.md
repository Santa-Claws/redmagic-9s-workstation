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

## Desktop measurements on LineageOS 23.2

Run `python3 scripts/diagnostics/desktop-start.py` from the repository root with Pillow installed and USB debugging authorized. Start unlocked at Lineage Home with the guest stopped. Keep the display clear of personal content and notifications for ten seconds. This launches the desktop, samples raw screen images in memory and prints differences between the center region and the final sample. It leaves the guest running. Screen transfer adds load. A stable image alone cannot establish input readiness.

With the Android host retained and a fresh guest, the first close match to the settled wallpaper was captured in the 3.96–4.59 second interval after the ADB launch command. The mean absolute channel difference was 0.10 out of 255, down from 18.19 in the previous sample. This single run measures neither first presentation nor switch latency.

In Kitty, `pactl info` showed PipeWire 1.4.9 and trierarch-aaudio-sink. The owner heard three pairs of rising notes clearly over the phone speaker at Android media volume 5/15. The test used the WAV from `scripts/linux/audio-check.py` repeated with pauses and played through `paplay` in the slider guest. The temporary USB reverse port was removed afterward.

Run `python3 scripts/diagnostics/desktop-cpu.py --seconds 30` with USB connected to compare app CPU time across two Android process snapshots. The script counts processes under the host UID present at both endpoints. Short-lived workers can be missed. Android process accounting has limited precision. Use `desktop-health.py` to distinguish an Android host retained in memory from a running compositor. RSS includes shared pages.

With Android Home in front and Kitty open in the background, 31 processes consumed 1.54 CPU seconds over 30.09 seconds, about 5.1% of one core. After closing the test terminal, the mapper's Request idle exit action stopped the empty guest in 1.51 seconds.

With Home in front after shutdown, four remaining processes consumed 0.02 CPU seconds over 30.08 seconds, about 0.07% of one core. The Android host still occupied about 226 MiB RSS. These short USB-connected samples do not establish overnight battery drain.

## Per-app routing

Long-press or hover over **+T** for a routing hint. Choose **Tiro Desktop** in your VPN client's app list for both slider and tirolab. Both PRoot sessions run through the same Android app. The choice applies across guest programs. Tiro Arch Terminal and Termux have separate app settings. This hint does not detect a VPN or verify traffic. See the [Arch network audit](../../docs/development/arch-network.md).

## Phone keyboard in build 5

Tap **>_** at the upper left of the guest to toggle the code keyboard. Tap **+T** to open Kitty. Run `cd` to start working in your home directory. The keyboard requests plain input without suggestions or personalized learning. Keyboards may handle these hints differently. Input is visible. Avoid typing secrets.

On LineageOS the phone entered lowercase commands correctly, completed `unam` with Tab, recalled history with ↑ and cancelled input with ^C. In Nano, press Esc twice followed by O to save, confirm the filename with Enter, then press Esc twice followed by X to exit. This was tested with lowercase letters. See the [mobile layout, compiler fixes and development test](../../configs/tiro-desktop/).

The buttons use the pinned Wayland bridge and appear only over the guest surface. Recheck them after any upstream update. The new row was tested in portrait. The mapper's idle exit stopped the empty guest twice. Physical switch results above refer to build 4.

### Optional second guest

Version code 6 checks for the [manual tirolab profile](../../scripts/linux/arch-stage/desktop.md) before cold-starting slider. A running trial keeps its surface on Android resume. The host never starts tirolab automatically. Stop the manual session in the internal Android shell before testing slider controls. A stale trial status can prevent a slider cold start. Check both profiles with `trierarch status` before starting another session.

### Background shutdown on builds 6 and 7

On build 6 the physical switch returned to Home. Hyprland remained active for over 30 seconds. A later guarded request stopped it. The cause of the first missed shutdown is unknown.

Build 7 retries once after about 1.5 seconds if the listener remains available, the app stays backgrounded, the device is interactive and unlocked, and no newer request or resume has occurred. Both attempts use the guest's existing window checks. An active desktop can still use power in the background.

On-device tests used the mapper's **Request idle exit** button. With Kitty open, both requests ran and Kitty and Hyprland kept their process IDs. After closing Kitty and on two more cold starts, the empty desktop exited in 1596, 1506 and 1507 ms respectively. All three exited on the first request.

A physical ON/OFF cycle on build 7 with USB attached returned to Android Home. The host reported moving its task to the background in 13 ms and completing idle exit in 1442 ms from OFF handling. ADB confirmed Hyprland was absent. The first request succeeded, so recovery from a transient veto remains unverified.
