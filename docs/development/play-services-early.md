# Comparing the Android 16 launch before the app loads

**Experimental, off by default.** The authenticated Play services and Store packages both declare custom component factories. Android can invoke [factory code](https://developer.android.com/reference/android/app/AppComponentFactory#instantiateClassLoader(java.lang.ClassLoader,%20android.content.pm.ApplicationInfo)) before it creates an Application. Providers can run before [Application.onCreate](https://developer.android.com/reference/android/app/Application#onCreate()). The [first-resume review](play-services-first-resume.md) happens later than both. Installing a compatibility layer there would miss startup work.

A [disposable factory probe](../../scripts/play-merge/sdk-first-start/README.md#custom-factory-and-provider) measured the order on the phone. At every callback through activity creation the process still had FLAG_STOPPED after first launch and after force-stop. PackageManager reported the bit clear by the time the activity queried it. The stale bit persisted across the next warm launch. This rules out requiring a clear process-local bit for the initial observation. It does not justify ignoring live stopped state during identity checks.

## What the comparison can do

* Before `handleBindApplication` obtains the app's LoadedApk, [EarlyLaunch](../../scripts/play-merge/services-early/EarlyLaunch.java) checks an ordinary Owner main-process bind, signed-catalog layout expectations for pair 1011, factory and application names. It retains only the package name, UID, path and original stopped bit. It never queries PackageManager, reads APKs or retains a mutable ApplicationInfo.
* After application creation, compare both the bind and LoadedApk views to the original observation. A move to a new APK path in both views, an unexpected class, a changed bit or another layout mismatch prevents scheduling the later review. The comparison uses current process and application identity supplied by ActivityThread.
* A match only allows a later diagnostic. Class names and paths can be copied. These local checks cannot authenticate a signer, establish a trusted data source or tell whether the package was replaced after capture. A separate live check is required. The [peer](play-services-peer.md) still refuses connections. No compatibility flags are installed or changed.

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
