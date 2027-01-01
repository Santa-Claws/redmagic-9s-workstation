# Comparing the Android 16 launch before the app loads

**Experimental, off by default.** The authenticated Play services and Store packages both declare custom component factories. Android can invoke [factory code](https://developer.android.com/reference/android/app/AppComponentFactory#instantiateClassLoader(java.lang.ClassLoader,%20android.content.pm.ApplicationInfo)) before it creates an Application. Providers can run before [Application.onCreate](https://developer.android.com/reference/android/app/Application#onCreate()). The [first-resume review](play-services-first-resume.md) happens later than both. Installing a compatibility layer there would miss startup work.

A [disposable factory probe](../../scripts/play-merge/sdk-first-start/README.md#custom-factory-and-provider) measured the order on the phone. At every callback through activity creation the process still had FLAG_STOPPED after first launch and after force-stop. PackageManager reported the bit clear by the time the activity queried it. The stale bit persisted across the next warm launch. This rules out requiring a clear process-local bit for the initial observation. It does not justify ignoring live stopped state during identity checks.

## What the comparison can do

* Before `handleBindApplication` obtains the app's LoadedApk, [EarlyLaunch](../../scripts/play-merge/services-early/EarlyLaunch.java) checks an ordinary Owner main-process bind, signed-catalog layout expectations for pair 1011, factory and application names. It retains only the package name, UID, path and original stopped bit. It never queries PackageManager, reads APKs or retains a mutable ApplicationInfo.
* After application creation, compare both the bind and LoadedApk views to the original observation. A move to a new APK path in both views, an unexpected class, a changed bit or another layout mismatch prevents scheduling the later review. The comparison uses current process and application identity supplied by ActivityThread.
* A match only allows a later diagnostic. Class names and paths can be copied. These local checks cannot authenticate a signer, establish a trusted data source or tell whether the package was replaced after capture. A separate live check is required. The [peer](play-services-peer.md) still refuses connections. No compatibility flags are installed or changed.

## A second view from PackageManager

The [paired comparison](../../scripts/play-merge/services-early/receipt/) builds on the local check above. During this experiment the first reply precedes the call to getPackageInfo. The second comes from the ordinary ActivityThreadHooks.onBind after creating the app context. Both calls use the existing private method getExtraAppBindArgs. A [custom factory](https://developer.android.com/reference/android/app/AppComponentFactory#instantiateClassLoader(java.lang.ClassLoader,%20android.content.pm.ApplicationInfo)) can run between them. The second reply is **not** a fresh lookup after application creation.

* On the server, keep the caller, installed-user and package checks and filtered package state. An ordinary, running Owner candidate must pass [the package checks](play-sdk-bound-server.md) against the current, disabled-system and shared-user maps of one Computer snapshot, including its parsed and committed signing history. An unavailable or rejected comparison adds nothing.
* A successful comparison adds only the calling app’s package name, UID, version, base path and last update time to its own reply. The client checks both replies against immutable launch fields, then checks the bound and loaded views again after application creation. The stale stopped bit in the initial bind is allowed only with matching local views. Live stopped state rejects the comparison.
* The early reply never applies scope flags, grants permissions or loads app code. A successful match only reaches the [foreground review](play-services-first-resume.md). The caller controls its own process and can fabricate or replay local data. Timestamps cannot prove continuity, and package reinstallations or changes may occur between checks. Never authorize access based on this result.
* This is a host-only experiment. Both branches ship disabled in the sources and neither edit is part of the normal ROM build. The extra synchronous IPC, map scans, cold-start latency, update races, external process behavior and service availability need a disposable system before considering use. No Play binaries were executed.

## Reproduce offline

Use the frozen Android tree and output, the [bound-state inputs](play-sdk-bound-state.md), authenticated catalog, host test dependencies and the private paths from the [foreground trial build](play-services-first-resume.md#offline-reproduction).

```sh
umask 077
p=scripts/play-merge/services-early
python3 -IB "$p/test.py" "$FROZEN" "$STOCK_OUT" "$OVERLAY_TREE" \
    "$CATALOG" "$HOST_DEPS" "$PRIVATE_SCRATCH"
python3 -IB "$p/framework.py" "$OWNER_LAB" "$SERVICES_SOURCE_RUN" \
    "$JOINED" "$SESSION_SRC" "$DELIVERY"
```

All 12 Android 16 host cases passed, including simultaneous changes to both paths, field changes and atypical binds. The host reads real parsed package data. It simulates launching the process. The second check compiles the complete ActivityThread against the redacted platform header in private scratch. It adds no Instrumentation hook. With the switch off, 34 class disassemblies match after normalizing constant pool references and the expected 91 local references shifted by one slot in the bind method. No branch targets, handlers or instructions changed apart from the local indices. This comparison says nothing about binary reproducibility of a complete system image.

The temporary enabled compilation puts capture before getPackageInfo, then application construction, provider installation, application creation callback, the second check and finally the foreground observer, in that order. Only the synthetic APK was installed on the phone. No modified framework or Google package was installed. [Owner activation requirements](play-owner-blockers.md) remain open.

### PackageManager comparison

With the same paths, run the following two checks.

```sh
python3 -IB "$p/receipt/test.py" "$FROZEN" "$STOCK_OUT" "$OVERLAY_TREE" \
    "$CATALOG" "$HOST_DEPS" "$PRIVATE_SCRATCH"
python3 -IB "$p/receipt/framework.py" "$OWNER_LAB" "$SERVICES_SOURCE_RUN" \
    "$JOINED" "$SESSION_SRC" "$DELIVERY"
```

All 22 Android 16 host cases passed. The test harness supplies three snapshot maps through a Computer proxy and round-trips both replies through Android Parcel. Cases include changed install time, changed path, current or historical signer mismatch, duplicate UIDs, disabled and shared packages, existing unrelated fields, malformed replies and unavailable data. This exercises the comparison with Android package classes. It does not simulate a live Binder caller identity.

The source replay rebuilt 2,082 ordinary and 517 generated service sources into 7,200 implementation classes before compiling the two PackageManager variants against the generated services header. The inactive PackageManagerHooks disassembly matched after exactly 51 constant-pool references moved by two. The 34 ActivityThread disassemblies matched with the same 91 local moves as the earlier check. Private comparison builds checked method order on both sides. The service processor warned that it targets Java 17 on a Java 21 build. No production image, hardware boot or DEX comparison for this experiment is implied.

### Core handoff across application creation

The optional `--startup` check joins the two observations to a [single-use handoff](../../scripts/play-merge/services-early/receipt/PreparedLaunch.java). It is restricted to the main process of Play services 264032035. The first observation precedes component loading. The existing onBind reply arrives **after** the custom factory can run. At that point the temporary build prepares the two unconditional false values from the pinned [v179 model](play-services-startup-flags.md). This precedes makeApplicationInner, providers and Application.onCreate. The handoff is consumed after creation, even on failure. It never changes a value visible to the app.

A foreground comparison shares the same five-second elapsed-time deadline. Delayed creation or resume cannot renew the deadline. In the private branch the peer checks the caller’s current package, path, UID, version, update time and stopped state. The [independent typed reader](play-services-config-full.md) compares the signed holder with the projected response before comparing both prepared values again. There is no trusted live peer. The successful host scenario uses a simulated connection and caller with the real signed holder. A local comparison alone provides no authority.

```sh
p=scripts/play-merge/services-early
python3 -IB "$p/receipt/test.py" --startup "$DELIVERY" "$FROZEN" "$STOCK_OUT" "$OVERLAY_TREE" \
    "$CATALOG" "$HOST_DEPS" "$PRIVATE_SCRATCH"
python3 -IB "$p/receipt/framework.py" --startup "$OWNER_LAB" "$SERVICES_SOURCE_RUN" \
    "$JOINED" "$SESSION_SRC" "$DELIVERY"
python3 -IB "$p/../services-first-resume/test.py" --startup "$FROZEN" "$SDK_SYSTEM" \
    "$JOINED" "$SESSION_SRC" "$COMPANION_1011" "$DELIVERY" "$CACHE" "$OFFLINE_DEPS" "$PRIVATE_SCRATCH"
```

* The host package suite passed 23 tests. Twelve handoff cases include duplicate preparation, stale code and factory, missing preparation, wrong user, changes during creation, expiry and replay. The harness first parses packages from read-only mounts and models Android installation paths only in the package records.
* The foreground suite passed 26 tests including success with signed data, mismatched identities, expiry before registration and no renewal on resume. The unmodified scenarios passed separately with 22 tests for each suite.
* SDK 36 compilation, D8 and reference tracing passed. The extra client DEX SHA-256 is `d71eb94529f7d8baeddfc6af0f7d3f8490667339c85c56943f3f716cb4137e80`. The disabled entry compiles to a return. The augmented framework and service replay passed the same inactive comparisons as above. Private disassembly checks the order of calls on the enabled path.

A separate [Android 16 ARM64 guest run](play-services-arm-guest.md#startup-receipt-scenario) passed all 16 synthetic launch cases with native Parcel serialization. This exercises the same client classes without a live system server.

The handoff starts too late to handle anything required in the component factory. It also lacks live package continuity, permission-dependent rules, provider behavior and process retirement. It does not enable Play, configure permissions or authorize installation.
