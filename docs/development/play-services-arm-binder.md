# Cross-process Binder on Android 16 ARM64

The [Binder regression](../../scripts/play-merge/services-boot-art/binder/test.py) passed twice on the reviewed LineageOS 23.2 artifacts. Two ART processes exchanged framework objects through the AOSP kernel Binder driver. The startup checks accepted two consistent synthetic cases and rejected the other fourteen. This tests the transport and comparison logic inside a disposable guest. Play remains disabled.

## Replay

Use the same trusted frozen sources, matching stock output and host QEMU as the [ARM guest smoke test](play-services-arm-guest.md). Supply the preexisting delivery directory containing the pinned `179` and `Caps.java` inputs for the [receipt model](../../scripts/play-merge/services-early/receipt/policy.py). Run from the repository root as an ordinary user, with room for a 4 GiB guest and about 250 MiB of temporary disk space.

```sh
scratch=$(mktemp -d)
python3 -IB scripts/play-merge/services-boot-art/binder/test.py \
    "$frozen" "$out" "$delivery" "$scratch"
```

The runner creates a fresh subdirectory, checks the boot inputs, compiles the project fixture, verifies its DEX, native shim and guest init, then starts a RAM-only machine. It checks the same stock Android file inventory as the JNI smoke test. The guest has no NIC, disk, shared drive, USB forwarding or monitor. No adb, signing key, APK or physical device is involved. The runner removes its transient kernel and initramfs after the run. Private compilation outputs, inventory and console log stay under scratch.

## What crossed Binder

* Guest init starts two copies of stock `app_process64` after dropping to separate UIDs and GIDs. The first process registers a fixed test object in the guest's empty binderfs instance via a small JNI shim and stock libbinder. The second retrieves a remote handle, verifies refusal of an incorrect interface and a false PID claim, then sends a typed ApplicationInfo and a callback handle.
* A nested synchronous transaction checks peer UIDs and PIDs in both directions. The server changes a field on its local copy and returns it. The client checks that its original remains unchanged.
* The [startup probe](../../scripts/play-merge/services-early/receipt/guest/StartupProbe.java) runs in the client with only its synthetic input transport, factory visibility and expected guest UID adapted. The server derives the subject from Binder's caller UID. It supplies 16 ApplicationInfo objects, 16 initial Bundles and 13 follow-up Bundles over 45 synchronous transactions. Three cases terminate before the second reply. The client constructs AppBindData locally and retains the previous loaded-copy simulation.
* OwnerObservation and PreparedLaunch stay local. The existing assertions cover stopped and ordinary startup, system and backup targets, wrong UID, malformed fields, identity drift, a changed update generation, stale or repeated use and the wrong user. The two successful cases also check the projected identity and generation. The guest applies no policy.
* The client requires a death notification after the server exits and checks the proxy is no longer alive. Guest init waits for two zero exit statuses. The host requires the complete ordered trace, including `TIRO_STARTUP_OK cases=16`, `GUEST OBSERVATION OK requests=45`, `GUEST DEATH OK` and `ART-SMOKE child-ok`. Seven altered traces failed verification, covering missing controls, duplicate or reversed markers, early termination, fatal exception and kernel panic.

## Limits

The test fixture runs on the guest boot class path with real framework JNI in interpreted mode. Guest logs show ART falling back to imageless execution and denial of a thread priority adjustment. Both processes still finished normally. A synthetic endpoint supplies fixed data. No real Android service manager, system server, PackageManager database, installed app identity, application sandbox, production SELinux policy or ActivityThread bind sequence was exercised. The two controlled UIDs only establish kernel-mediated caller identity in this test. A successful projection confers no authority and says nothing about granting permissions or running Google code.
