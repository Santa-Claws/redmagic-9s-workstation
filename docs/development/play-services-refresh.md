# Android 16 session checks with companion 1011

**Both protected packages remain blocked.** The [offline test](../../scripts/play-merge/services-refresh/test.py) runs the adapted Android 16 Store hook on the host with real `SessionParams` and `GmsCompatConfig` classes. Neither a successful comparison nor a limit equal to the proposed version permits installation.

## Why the hook cannot refresh today

The [Android 16 hook](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/core/java/com/android/internal/gmscompat/PlayStoreHooks.java#L70-L99) requested a refresh before consulting the limits. The [1011 interface](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/IGms2Gca.aidl#L14-L40) omits that request. The [companion](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/BinderGms2Gca.kt#L331-L352) returns its cached config. Its private updater uses an asynchronous callback handled on the main thread. Waiting there can deadlock. The [change listener](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmcConfigChangeListener.java#L22-L37) can replace a cached value. Neither path authenticates freshness for a specific session.

## Reproduce offline

Populate the private prerequisites for [catalog generation](play-catalog-generation.md) and [consumer compilation](play-services-consumers.md). Use the existing joint7 tree, 1011 services inputs, historical catalog and external holder cache. Run from the repository root.

```sh
python3 -IB scripts/play-merge/services-refresh/test.py "$HOME/redmagic-workstation/.build-local/owner-lab"
```

The harness requires both intact historical preflights to block and all 20 catalog mutations to fail. It verifies the signed checkpoint, 19 selected APKs and separate holder 179, then checks the holder and payload hashes again. It executes the [four version selection lines](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/GmsCompatConfigParser.java#L297-L304) against both rows extracted from the archive. The harness supplies tokenization and companion and holder versions. No other parser rules or APK code execute. Changing the original mutable fields after copying leaves the immutable limits intact.

In temporary sources the one-argument hook always supplies an absent authority. Both protected branches throw before any installer RPC. A host-only overload exercises diagnostic comparisons. Core 264032035 exceeds 245099999 and Store 85354840 exceeds 84459999. These are historical session comparisons under local policy. They establish no startup incompatibility.

The replay produced 104 expected refusals across both targets. It uses synthetic local caller and ticket identities, clock readings, holder observations, replies and proposed versions. It checks stale, swapped and repeated tickets, wrong callers, wrong targets, mismatched or missing evidence, failed refreshes, clock regressions, a frozen wall clock and version boundaries. A one-second historical window and 500 ms reply budget are test parameters. The adapter performs no waits. All protected checks leave the user action requirement and existing maximum unchanged. An unrelated package falls through.

## Remaining trust boundary

An app can fabricate process-local state. The opaque tokens only exercise object binding in a host process. The historical archive cannot attest to a live installed holder. Session creation also precedes validation of the incoming APKs. A live decision needs independent system-side caller and installed package verification, authenticated current metadata with persistent rollback protection, committed split and version checks, and ordinary Android source and user consent. The preview has no such refresh authority. No device, package session, Binder call, activation or permission change is involved.
