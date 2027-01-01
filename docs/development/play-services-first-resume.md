# First foreground review on Android 16

**Experimental and disabled.** [FirstResume](../../scripts/play-merge/services-first-resume/FirstResume.java) waits for a screen in the main Owner process of Play services or Store. It is a diagnostic for a disposable image. It cannot supply the synchronous initialization that upstream Play compatibility requires. It does not grant permission, set a flag or start a system service.

## Why this entry point

[Instrumentation.callApplicationOnCreate](https://developer.android.com/reference/android/app/Instrumentation#callApplicationOnCreate(android.app.Application)) calls the app's startup method. [Application.onCreate](https://developer.android.com/reference/android/app/Application#onCreate()) can run even if no screen will appear, and a provider can run earlier. The prospective insertion follows a successful return from that method. The existing earlier compatibility decision remains disabled. If the app overrides instrumentation, fails to start or never opens a screen, no result is expected.

In a private host build the first [post-resume callback](https://developer.android.com/reference/android/app/Application.ActivityLifecycleCallbacks#onActivityPostResumed(android.app.Activity)) queues work for the next main-loop turn. The lifecycle event is a timing signal only. It cannot prove focus, visibility, lock state, foreground duration, app identity or consent. A second resume, leaving that activity or missing the deadline cancels the observation. The activity reference is cleared on termination. The static claim contains no object reference and limits the proposed startup path to one attempt per process.

A five-second elapsed-time budget begins before callback registration. The [session](play-services-session.md) inherits the remaining time. Identity and [typed configuration](play-services-config-full.md) work stay off the main thread. The service binding and receiver are released before reporting a match. If cleanup throws, no match is reported. Timers rely on main-loop progress and may run late across sleep. The deadline prevents acceptance of stale results. It cannot interrupt an in-flight Binder call. The [peer pins](play-services-peer.md) remain empty. The installed app cannot opt into this path.

## Offline reproduction

Use the [full comparison inputs](play-services-config-full.md) plus the [source run](play-services-source.md) and frozen Android output used by the [framework compiler](play-services-boot.md).

```sh
umask 077
p=scripts/play-merge/services-first-resume
python3 -IB "$p/test.py" "$FROZEN" "$SDK_SYSTEM" "$JOINED" "$SESSION_SRC" \
    "$COMPANION_1011" "$DELIVERY" "$CACHE" "$OFFLINE_DEPS" "$PRIVATE_SCRATCH"
python3 -IB "$p/framework.py" "$OWNER_LAB" "$SERVICES_SOURCE_RUN" \
    "$JOINED" "$SESSION_SRC" "$DELIVERY"
```

* Public SDK 36 compilation, D8 and TraceReferences passed. The DEX digest was `3542b323ab5a204186af17c3d2748c7562087a76eab830f7bf8feae47ca9b74b`. The default Java entry point compiled to a return instruction.
* All 22 Android 16 host tests passed. Two drive an Android Activity through Robolectric. Others cover duplicate resumes, registration errors, a missing screen, cleanup exceptions, a blocked read, insufficient remaining time and the refusing peer. The Android process, PackageManager and remote service are simulated. The positive configuration check reads an actual signed v179 file.
* The framework check regenerates the redacted candidate header from frozen Android sources. It compiles the complete Instrumentation file with the captured Java 21 classpath, processors and options. The disabled insertion retained all 12 Instrumentation class disassemblies after normalizing constant-pool indices. The startup method retained three instructions. Compiling a temporary true branch in private scratch yielded five instructions with the call after app initialization. No such build was installed or booted.

The host checks discard the modified sources. The [platform source layer](play-services-platform.md) contains no foreground hook. The [two Core flag previews](play-services-startup-flags.md) are still independent. [Owner pilot requirements](play-owner-blockers.md) remain open.
