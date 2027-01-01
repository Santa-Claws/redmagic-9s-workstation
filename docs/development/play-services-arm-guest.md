# Android 16 ARM64 guest smoke test

This test runs stock LineageOS 23.2 ARM64 code inside a temporary Linux guest on an unprivileged Linux account. It complements the [host boot image replay](play-services-boot-art.md). The guest uses ART's interpreter and real framework JNI. It does not boot the phone OS.

## Reproduce

Use a trusted frozen source snapshot, its matching stock build output with flattened APEX files under `target/product/tiro/apex`, and an empty private scratch directory outside both trees and this repository. The runner expects the existing host QEMU system ARM64 binary in `/usr/bin` (tested with 11.1.3), Python 3, GNU readelf, the tree's JDK 21 and clang, and the build's D8. It does not download dependencies. Allow about 250 MiB of temporary disk and 4 GiB guest RAM plus host overhead.

```sh
runner=scripts/play-merge/services-boot-art/guest/test.py
python3 -IB "$runner" "$frozen" "$out" "$scratch" dalvik
python3 -IB "$runner" "$frozen" "$out" "$scratch" parcel
```

Each run makes its own directory below the caller-owned mode 0700 scratch root. Keep generated inputs, inventory and console private. The runner removes that run's temporary kernel and initramfs on exit. It checks the kernel, compiler, public SDK, D8 and a digest over sorted guest paths and SHA-256 values for all stock files before running the guest. The inventory covers 311 files for `dalvik` and 312 for `parcel`. Changes require review. These pins detect input drift and presume trusted source and host tools.

## Evidence

* `dalvik` executes a synthetic DEX on stock `dalvikvm64`. It looks up `ActivityThread` and `ApplicationInfo` on the boot class loader without initializing either.
* `parcel` starts stock `app_process64` and `RuntimeInit` with the framework native library registrations. It checks the synthetic SDK 36 environment and guest UID 10000, round-trips two `ApplicationInfo` objects through native Parcel and their real creator, and checks distinct object identity, both values of `FLAG_STOPPED`, UID, package, process, target SDK and complete consumption. Both controls returned zero with the exact ordered markers. This tests serialization. No system component made a package-state decision.
* The separate `receipt` entry requires a reviewed project-owned `startup.dex` pinned in the runner. Only that case appends the exact archive to the temporary guest boot class path. It repeats the parcel control and checks the boot class loader before invoking the public `android.app.StartupProbe.main` and checking its aggregate result and normal return. There is no general DEX loader, replacement framework or option to supply a digest at runtime.

## Startup receipt scenario

Build the [synthetic receipt probe](../../scripts/play-merge/services-early/receipt/guest/build.py) with its pinned delivery inputs. Use a fresh private build directory so the builder can exclusively create its output.

```sh
python3 -IB scripts/play-merge/services-early/receipt/guest/build.py \
    "$frozen" "$out" "$delivery" "$build"
python3 -IB "$runner" "$frozen" "$out" "$scratch" receipt --dex "$build/startup.dex"
```

The ARM64 run printed `TIRO_STARTUP_OK cases=16`, returned to the harness and exited normally. The project code ran against synthetic launch metadata with actual Parcel JNI in the fixture's framework class loader. No real package, Google code or launch grant was involved. This does not exercise ActivityThread's full bind sequence.

Host negative checks rejected a one-byte extension to the approved probe, a probe supplied to the parcel control, a missing receipt input and an unknown scenario before launching QEMU. Replaying edited console text through the result checker also rejected missing, repeated, changed or reversed markers, a missing normal return or wait result, a fatal exception and a kernel panic.

## Boundaries

QEMU runs a stock ARM64 6.12 kernel under TCG with no network device, host disk, shared drive, monitor or USB forwarding. A freestanding guest init mounts proc, sysfs and guest binderfs, collects guest logs and drops its child's GID and UID before exec. Filesystem writes stay in volatile guest memory. A small read-only bionic property area supplies build and ABI constants. The fixture uses a subset of boot jars and a dedicated linker configuration for the stock libraries. It reads the stock netbpfload version header without executing its init commands.

The console can report the absent boot image, unavailable tracing, lack of priority privileges, and Binder worker shutdown errors. A zero emulator exit alone cannot pass. The runner requires ordered unique scenario markers and a successful child wait status and rejects fatal exceptions and kernel panic. Each command has a 110-second timeout.

There is no normal Android init, loaded production SELinux policy, Zygote, ServiceManager, PackageManager, system server, app installation or cross-process Binder transaction here. These runs do not validate real app launch, Android isolation, signing, Play readiness, or the modified boot image. No live device, Android permissions or production security settings are involved.
