# Rehearsing a Tiro Desktop upgrade

This is a disposable host experiment for the Trierarch PRoot desktop. Keep the working phone on its current overlays. The separate Arch chroot has a different package inventory and a [different procedure](README.md).

## Reproduce the December 31 snapshot

Use an ordinary Arch x86_64 account with the [staging prerequisites](README.md), sufficient RAM for a 16 GiB tmpfs and about 11 GiB of free disk. Use a new private WORK directory outside Git. Set RING as in the staging instructions and ARCHIVE to the [0.6.0 rootfs distributed with Trierarch 0.6.1](https://github.com/Beauty114514/trierarch-app/releases/tag/v0.6.1). Its release SHA-256 is pinned in the script. That checksum alone cannot authenticate the publisher.

Populate WORK/sync with the four databases using just the curl loop in the staging instructions. The mirror rolls forward. The solver output must match the exact reviewed digest in desktop_cache.py. If it changes, stop and review packages, trust anchors, conflict paths, hooks and runtime changes again. Retain the private sync and package caches for repeat runs.

```bash
umask 077
chmod 700 "$WORK"
bash desktop-lab.sh extract "$ARCHIVE" "$WORK"
bash desktop-lab.sh plan "$ARCHIVE" "$WORK" > "$WORK/plan"
python3 -B desktop_cache.py "$WORK/plan" "$RING" "$WORK/packages" --fetch > "$WORK/checks"
RING="$RING" bash desktop-lab.sh trial "$ARCHIVE" "$WORK"
```

Only extract checks the original archive. Keep the extracted tree private and unchanged. Trial regenerates the plan and verifies packages offline. The unsigned databases supply dependency metadata. Each package must match the planned digest, the pinned Arch Linux ARM signer and signed package metadata. Pacman checks local signatures again. No Android transport is involved.

## What the copy revealed

The 839-package image fails the initial dependency check because extra-cmake-modules requires cmake. An unregistered CMake binary already exists and the ARM loader reports missing librhash.so.1. An unmodified trial stopped at 4,679 filesystem conflicts, all CMake. The repair matches the signed CMake file list against the installed file records and requires the exact sorted path digest before moving any files aside. No blanket overwrite is used.

The original image also has 1,494 links under usr pointing at the upstream app's private directory. The lab checks the entire chain to a regular file under usr before converting those links to relative paths in tmpfs. This models relocation only. PRoot may handle emulated hardlinks differently on Android.

The full plan contained 303 packages (805,466,120 compressed bytes). The temporary tree finished with 843 packages and passed the dependency check. The four additions were cppdap, libuv, rhash and cmake. The working tree and its quarantine disappear on exit. Only the extracted source image, external logs and caches remain.

## Limits

Hooks, scriptlets and ldconfig are skipped. Pacman reported ownership, capability and directory mode warnings in the user namespace. Three pacnew files need review (mirrorlist and two TPM profiles). The image includes a Firefox profile script that disables several sandboxes. Continue using Android Jelly for local preview. Do not assume a Firefox package update changes that script.

Before a phone trial, use an independent guest path with a verified way back to the existing desktop. Test PRoot link handling, the actual graphics shims, Kitty, input, audio, suspend and slider exit. Do not copy this temporary tree over a live guest.

## ARM64 smoke tests

For an opt-in host test with qemu-aarch64 installed, run the trial with `SMOKE=1` in the environment. This executes ARM binaries inside the offline sandbox. Keep the input image trusted and private. The host test succeeded on the reviewed snapshot.

- All 303 package versions matched and Pacman reported no missing files for those packages. This checks presence only.
- CMake and CTest reported 4.5.2. GCC and G++ reported 16.1.1. The ARM C compiler backend, assembler and linker produced a small executable that printed the expected message under QEMU. The lab invokes each tool explicitly so it needs no binfmt registration.
- With the sample profile's Mesa search path and libaquamarine-compat.so preload, the ARM loader resolved Hyprland, EGL, the Freedreno Vulkan driver and Zink. Hyprland used the updated system Aquamarine with libdisplay-info.so.4. The loader also resolved Kitty. This cannot demonstrate rendering or accelerated performance.
- A separate test deliberately selects the old library in opt/trierarch/compat/aquamarine. Its bytes match the original system package. Expect a missing libdisplay-info.so.3 diagnostic for that test. Providing the original .3 file privately to the loader resolved it. Leave that directory out of the normal launch path. Never alias .4 to .3.

The [base comparison helper](../../../configs/tiro-desktop/basecheck) can run against the extracted tree with `bash ../../../configs/tiro-desktop/basecheck "$WORK/image"`. Compare the phone separately before relying on this snapshot. Local overlays, home files and the running process environment are outside its scope.

## Optional separate phone trial

The working slider guest matched the 839-package inventory and six graphics file digests on the test phone. The slider profile uses the Mesa 26 path and preload shim checked above. Only proceed with a fresh extraction from the verified archive and a private work directory. Keep the existing desktop, profile and mapper settings intact. Both guests share an Android UID, so the second path protects against an accidental in-place upgrade but provides no security boundary.

From this directory, after the host checks above, with SMOKE unset and enough local space for another compressed image, run

```sh
EXPORT=1 RING="$RING" bash desktop-lab.sh trial "$ARCHIVE" "$WORK"
python3 -B send_trial.py "$WORK"
```

The export runs separately from QEMU. It restores the updated package database, copies the frozen sync data, omits upstream home histories and the inherited pacman keyring, removes the Firefox profile fragment and strips setuid/setgid file bits. It keeps a small selection of desktop settings and wallpaper. Do not use this image for privileged execution, browsing, storing secrets or installing packages. Bootstrapping independent guest package trust and reviewing skipped hooks remain future work. Keep the archive local. The D-Bus launch helper receives owner read permission for archiving, with no setuid bit. The upstream PRoot environment still disables Glycin sandboxing for image loading. Use only trusted local inputs.

Use one USB device. Paste the printed one-time command in Tiro Desktop's Android shell within 90 seconds. It uses an ADB reverse tunnel to host loopback. Check for `tirolab.tar.xz: OK`. A failed transfer can leave a partial file. Never import after an error. Verify the app has no existing tirolab guest or profile, then stop the empty slider desktop before launching another session.

```sh
cd ~
(test ! -e rootfs/tirolab && test ! -L rootfs/tirolab &&
 test ! -e config/profiles/tirolab.toml && test ! -L config/profiles/tirolab.toml &&
 trierarch import "$HOME/tirolab.tar.xz" --name tirolab)
```

Confirm the printed path and check for `rootfs/tirolab/root/trialcheck`. For the project's slider profile only, review [trial-profile.sh](trial-profile.sh) and send it with `python3 -B send_trial.py "$WORK" --profile`. After the second checksum passes run `sh trial-profile.sh` in the app's Android shell. The helper checks for the trial marker, verifies the source path and PRoot launcher, and refuses to overwrite another profile. Inspect `config/profiles/tirolab.toml`.

Check the runtime is proot, the new rootfs ends in /tirolab and the command runs dbus-run-session directly without the slider wrapper. Install the session controller below before first launch. In Kitty run `bash /root/trialcheck` to compare the installed inventory, check dependencies, build and run C with CMake, query the display and report the GL renderer. Inspect the renderer manually for software fallback. Exit Kitty and follow the guarded stop procedure below.

## Phone results on December 31

Two starts of the separate PRoot image passed the inventory check for 843 packages, Pacman dependency checks and the CMake 4.5.2 C build and execution. Hyprland 0.57.2 and Aquamarine 0.16.0 displayed WAYLAND-1. Kitty accepted input. GLX reported Zink over Vulkan 1.4 on Turnip Adreno 750. Two five-second glxgears samples gave 24.238 and 22.925 FPS in a tiled portrait session with the keyboard up. These are rendering checks, not estimates of game performance.

The audio server reported a PipeWire AAudio sink. Audible playback on this image remains untested. Noctalia onboarding and a partially clipped Hyprland welcome dialog appeared on the small display. Escape dismissed onboarding. The original slider guest still has the mobile overlays.

Use `run` for a stopped profile and `open` only for a running profile. The version 5 Android host attempted a second launch on return from Home during a trial. Version 6 detected the running trial, kept Kitty usable and passed the checks again. After stopping tirolab, launching the app loaded the original slider desktop. Both profiles reported stopped after cleanup. The physical slider does not control the trial. Stop the trial explicitly before using the switch. On version 6 the physical switch returned to Android Home, but Hyprland stayed alive until a second guarded request. See the [desktop host tests](../../../modules/desktop-host/README.md) for version 7.

## Guarded trial sessions

A direct `trierarch stop tirolab` left a live Hyprland process even though status said stopped. The next launch created a second instance. The first control socket was unreachable. After closing the only test window, stopping the Android app cleared both. An app stop can lose work across profiles. Never automate it.

With both profiles stopped, no Hyprland process, and the original Tiro Desktop slider scripts installed, transfer [trialctl](trialctl) with `python3 -B send_trial.py "$WORK" --ctl`. Use the internal Android shell and check the download digest as above. Repeat with `--lab` for [labcheck](labcheck). Use one controller at a time. Avoid launching profiles directly or toggling the switch during these steps.

```sh
sh trialctl setup
(set -eC; cd "$HOME"; test -f rootfs/tirolab/root/trialcheck
 cat labcheck > rootfs/tirolab/root/labcheck
 cmp labcheck rootfs/tirolab/root/labcheck)
sh trialctl run
```

Setup backs up the trial profile to `tirolab.toml.before` and installs a copy of the pinned slider listener inside the trial only. It runs for the duration of the PRoot session. In Kitty use `bash /root/labcheck` for silent playback or append `notes` for an audible test. A successful player exit alone does not establish audible output.

Close guest windows and use `sh trialctl stop` in the internal Android shell. The listener checks the window list twice before requesting Hyprland exit. The controller checks process absence before clearing the profile. Wait for **Trial stopped** before returning to the slider. On failure inspect both profile states and `pidof Hyprland`. If the trial is running, use `trierarch open tirolab` to revisit it. Never start another session while a process remains. To undo setup with both profiles stopped and no compositor, compare the profile with its backup, then restore the backup if the only difference is the listener command. The unused script and FIFO can remain inert.

### Phone layout and time

The trial uses its own copy of Noctalia settings. After initial setup and a clean exit, follow the [mobile helper transfer instructions](../../../configs/tiro-desktop/README.md) and scope the helper to the trial. Use the same prefix for `check` or `restore`.

```sh
TIRO_TEST_TREE="$HOME/rootfs/tirolab/root" sh mobile.sh apply
```

For a guest missing localtime, the following links its installed zone data to the Android zone at setup time. This does not track later Android timezone changes. To undo, remove only the link you created after verifying its target.

```sh
(set -e
 cd "$HOME/rootfs/tirolab"
 test -f root/trialcheck
 test ! -L etc
 cd etc
 z=$(getprop persist.sys.timezone)
 echo "$z" | grep -Eq '^[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+)*$'
 f=../usr/share/zoneinfo/$z
 test -f "$f"
 test ! -L localtime
 test ! -e localtime
 ln -s "$f" localtime
 cmp localtime "$f")
```

### Follow-up checks

The trial clock matched Android after restart. The layout survived a session, Kitty accepted input, the schema cache matched a fresh strict build, a text handler was registered, and the monospace font resolved. Both silent and two-note streams completed on the AAudio sink. The listener confirmed hearing both notes on replay. A duplicate start was refused. Two empty sessions exited with no Hyprland process. A separate stop attempt with Kitty open preserved both process IDs. This is still a manual experiment. Package trust and skipped installation actions remain unresolved.

### Offline trust and maintenance review

Run from this directory against the previously verified private export and cache. Keep the generated keyproof file private. It contains a package and detached signature.

```sh
python3 audit_actions.py "$WORK/plan" "$WORK/tirolab.tar.xz"
bash compare_tls.sh "$WORK/tirolab.tar.xz" "$WORK"/packages/ca-certificates-mozilla-*.xz
python3 proof.py "$WORK" "$RING"
python3 send_trial.py "$WORK" --proof
```

The audit reads the final package database without running guest code. Of 37 hooks, 19 matched possible install or upgrade targets. Counts can include excluded paths and unchanged directories. Removed paths, previous hook versions and ordering are outside its scope. Nine updated packages contain scripts. Leave systemd, udev, polkit, service enablement, git-shell registration and GStreamer file capabilities alone. Check font configuration, desktop entries, icons and MIME caches in disposable copies before promotion. The schema comparison and text handler check cover only part of this.

The TLS check used an isolated host p11-kit with Mozilla 3.135-1 as its source. All 113 server trust anchors matched the exported PEM bundle by DER content. This does not check other stores, distrust metadata, live TLS or mirror freshness.

After verifying the transfer checksum in the Tiro Android shell, with both guests stopped, use the following once.

```sh
(set -eC
 cat keyproof > rootfs/tirolab/root/keyproof
 cmp keyproof rootfs/tirolab/root/keyproof)
```

Start the trial with the controller above. Run `bash /root/keyproof` in Kitty. It creates a disposable GnuPG directory, checks the bundled Arch ARM public keyring against the pinned digest and verifies the exact signer of the base metapackage. It requires a bad signature after appending a byte to a scratch copy. Both checks passed on the phone. Close Kitty and stop the trial before removing the two matching keyproof files. The host also verified all 303 packages against the dearmored guest ring. No package was installed. Pacman's own trust database remains uninitialized. Keep general installation disabled until persistent trust and maintenance are reviewed.

### Pacman policy check

Run `bash pacman-proof.sh "$RING" "$WORK/packages"` for a disposable host rehearsal. The generated keyproof now runs the same transaction check inside the trial. Both passed on the December snapshot. Expect a missing signature error, an invalid PGP signature error, then `base 3-4`. Each rejection must leave the temporary database empty of that package. Only the original can register there. This deliberately skips dependencies for a single metapackage in an empty scratch database. It uses database-only mode, suppresses scriptlets and keeps the trust database, root, config and log in a new temporary directory. Never use these transaction options for a real installation. After the on-device test the full guest inventory digest still matched.
