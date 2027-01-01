# Companion service Binder contracts

**A matching Binder descriptor cannot identify the protocol generation.** Android 16's provider and the 1011 service pair reuse both descriptors. The generated transaction numbers and payloads differ. Never probe the generation by sending trial transactions. Verify the exact pair before binding and validate the caller on every method, including forwarded handles.

## Offline audit

The [audit](../../scripts/play-merge/services-contract/audit.py) uses Python 3.11+, frozen Android 16 sources, matching stock output and the existing joint7 output directory containing `classes/`. Use a private cache outside the repository. The optional fetch reads only the 22 [pinned source files](../../scripts/play-merge/services-contract/sources.sha256) from the named GrapheneOS commits via HTTPS. Skip the first two commands with an existing cache.

```sh
mkdir -m 700 "$CACHE"
python3 -IB scripts/play-merge/services-contract/audit.py "$CACHE" --fetch
python3 -IB scripts/play-merge/services-contract/audit.py "$CACHE" "$FROZEN" "$STOCK_OUT" "$JOINT7"
```

Two separate cache preparations produced identical offline reports, SHA-256 `53f07518335a1384d1c81602410a21b768ca0529ee75a79fcb05d5f2355a272a`. Android 16 AIDL generated six interfaces with 55 transactions, 31 synchronous and 24 one-way. The report lists every descriptor, code, direction, nullable argument and return type. All arguments are inputs. The audit reads the generated proxy flags and transaction offsets, checks the two service and legacy provider routes and compares 51 method signatures against the pinned Kotlin overrides. Six negative controls cover descriptor, transaction number, reply mode, direction, parameter type and nullable result drift.

SDK 36 alone rejected both generated Java sets. Both compiled after adding six exact class files from the disabled joint build and stock Android 16. They supply BinderDef, GmsCompatConfig, IContentObserver with its Stub, and StringParceledListSlice with its base. These are **compile-time references only**. Their presence cannot establish a compatible parcel layout, hidden API access or that ordinary apps could link these classes. No companion Kotlin implementation, Android service, IPC or release decision runs here. The source pins identify reviewed bytes and do not authenticate any installed APK.

## Endpoint changes

Both descriptors start with `com.android.internal.gmscompat.`. Transaction codes below are decimal and begin at 1.

| Interface | 1009 | 1011 |
|---|---|---|
| IGms2Gca | 22 methods. Code 1 connectGmsCore, 2 connect, 3 maybeGetBinderDef | 20 methods. Code 1 connect, 2 maybeGetBinderDef, 3 synchronous onPlayStorePendingUserAction |
| IClientOfGmsCore2Gca | 5 methods. Code 1 maybeGetBinderDef, 2 file proxy, 3–5 notifications | 4 methods. Code 1 maybeGetBinderDef, 2–4 one-way notifications |

* **1009.** The [provider](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/src/app/grapheneos/gmscompat/RpcProvider.kt) returns the [main](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/core/java/com/android/internal/gmscompat/IGms2Gca.aidl) or [client](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/core/java/com/android/internal/gmscompat/IClientOfGmsCore2Gca.aidl) handle for provider selectors 0 and 1. These selectors are separate from the transaction codes. The [earlier QPR2 reference](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/core/java/com/android/internal/gmscompat/IGms2Gca.aidl) lacks the final RCS notification. The project's actual donor adds exactly that method, matching the 1009 implementation.
* **1011 main.** [GmsCompatService](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/GmsCompatService.java) returns a singleton. [IGms2Gca](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/IGms2Gca.aidl) code 1 takes package name, process name and an IBinder. [The receiver](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/BinderGms2Gca.kt#L50-L76) links that handle to death and returns GmsCompatConfig. It no longer accepts IGca2Gms or a file proxy on that call. Code 14 now reads getConfig without an argument. Code 17 takes two StringParceledListSlice values instead of string arrays.
* **1011 client.** [GmsClientCompatService](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/GmsClientCompatService.java) constructs the [client Binder](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/BinderClientOfGmsCore2Gca.kt) on creation. [Code 1](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/IClientOfGmsCore2Gca.aidl) still reads String, int, String and synchronously returns nullable BinderDef. The old file proxy code now means showMissingAppNotification.

The [two-service device trial](play-services-trial.md) exercised stopped state, two signer failures and binder death. For an isolated service trial use an explicit component, restrict each call to the intended disposable caller and reject unexpected transactions. Preserve the [main endpoint's internal permission](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/AndroidManifest.xml#L65-L75) in any real integration. The [generated parcel tests](play-services-parcels.md) reproduced a successful reply to the wrong method across generations. Enforce the [process generation](play-process-generation.md) and review caller lifetime before any real connection.

The [Android 16 compiler check](play-services-compile.md) covers both service implementations, their binding helper and the remaining lifecycle dependencies.
