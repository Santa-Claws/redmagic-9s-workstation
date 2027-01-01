# Dormant Play framework hooks

These are independent host review steps for **disabled** overlay5. Neither step enables Play, changes ART, grants permissions, edits allowlists or installs anything. Keep both APK modules disabled. The second step consumes only the first step's output.

## Why remove library execution

The [upstream framework loader](https://github.com/GrapheneOS/platform_frameworks_base/blob/8ab3a4edc2c7560cc90a8e86878f2424a37a58c1/core/java/com/android/internal/gmscompat/GmsCompatLib.java) obtains an APK context with code included and instantiates [GmsCompatLibImpl](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/tree/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/lib/src) inside eligible app processes. Instrumentation calls the compatibility entry before Application creation. The library runs with the host app's UID. [Upstream ART](https://github.com/GrapheneOS/platform_art/blob/b87474b82e5d4e8cc6314a95ef31cc5d52f3b6f2/runtime/hidden_api.cc#L229-L232) assigns the library's DEX a platform domain using location rules. A signer check alone cannot reproduce this behavior on stock ART. We exclude that exception.

There's a separate issue for the companion's own process. Frozen Soong's `build/soong/java/app.go` and `java/android_manifest.go` pass non-SDK use to `build/soong/scripts/manifest_fixer.py` for platform API builds. Frozen `frameworks/base/core/java/android/content/pm/ApplicationInfo.java` lines 2534–2556 allow hidden API use for platform-signed apps and system or updated-system apps with the non-SDK flag or an exemption. Separate signing alone is insufficient. Such an app's own policy does not carry over into the app hosting its library.

Both disabled module definitions still specify `platform_apis: true`. Before reconsidering activation, require ordinary SDK builds with independent non-platform identities and no exception, inspect final merged manifests and installed flags, and verify enabled hidden API enforcement in every process including Core, Store, the companion and ordinary clients. Remove remaining private calls or individually review a minimal implementation inside the framework retaining the original caller's UID, permissions and normal Android checks. No general-purpose privileged bridge.

## In-memory stages

Load each script by file path with Python's `runpy.run_path`, then call the returned `transform` function with a complete relative-path to bytes dictionary. Each returns a new dictionary. Hashes use sorted SHA-256 manifest lines with paths prefixed by `./`. Reject drift, reordered stages or a second application.

| Stage | SHA-256 of the 343-file manifest |
|---|---|
| Disabled overlay5 input | `a2544c6dd687ef2e28fd16f23f3de9134b169dcad11503c78d1c6040bc6afe39` |
| `hooks.py` output | `5de2416b83e911a2d2d485778db7a8a0aeebde39838452a6e90460c09b2a8219` |
| Optional `foreground.py` output | `dfadbd7d16ec670151415beaf009dd8fe6fb34bed30e0b54b02bfd9326bb3676` |

**Stage one** removes library loading, caching and initialization. Only metadata checks with two independent unset factory pins remain in GmsCompatLib. GmsCompatApp and Settings retain five trust checks. ContextImpl stops replacing service connections. BinderProxy is identical to frozen, including local interface lookup and dump paths. Binder loses the optional Constellation parser dispatch while preserving the separate broker branch. The disabled library source and its interface remain for source review. Play Integrity connection interception and optional RCS parsing are unavailable.

**Stage two** removes separate launch and temporary foreground paths. This stage also addresses changes capable of affecting ordinary apps regardless of compatibility state.

| Pinned caller | Result |
|---|---|
| PendingIntent.send and Activity's intent sender | No automatic background launch opt-in based on creator. PendingIntent fully restored, including the stock exception for missing mutability flags where Android requires them. |
| ContextImpl service start and bind | Service denial propagates on the first attempt. No automatic binding flag changes by package. The disabled library's GmcActivityManager also inherits ordinary proxy behavior. |
| Four ContextImpl broadcast calls, PendingIntent.send, BroadcastOptions and PowerExemptionManager | No conversion of temporary allowlist requests into service bindings. Stock system permission checks apply, including possible rejection of unsupported options. |
| Instrumentation and GmsHooks | No conversion of an aborted background activity launch into a companion notification. |
| GmsCompatApp and BinderGms2Gca | Remove the framework lift helper. Retain both AIDL slots, role and activity validation, with no binding or notification side effects. No caller of TempServiceBinding.create remains in the map. |

This does not remove Android's ordinary foreground services, explicit user launches, or the separate installer confirmation path. Dormant code still includes the companion's own persistent foreground service, alarm adjustments, app-local process importance reporting and unused helper definitions. These stages do not certify the rest of the donor.

**Push impact.** The prior role guard already rejected cross-package lifts. Removing self-retries also eliminates a possible fallback for Core's own failed starts. High-priority FCM, geofencing, activity recognition or location updates may fail or be delayed, especially in idle mode. No push reliability claim follows from source tests. In a future isolated test image compare foreground, background, screen-off, Doze and battery-restricted delivery, with user-tapped notifications, rejected starts, clocked latency and zero unexpected foreground transitions. Separately verify installer confirmation and cancellation. Keep SELinux enforcing.

## Reproduce

From the repository root with the pinned local source directories available, run

```sh
python3 -IB scripts/play-merge/platform-hooks/test.py "$OVERLAY5_TREE" "$FROZEN"
```

The host tests passed for the pinned files. They check exact output scope, determinism, input immutability, 11 rejected inputs for stage one and 13 for stage two, library and RPC caller closure, the disabled module flags, four byte-identical frozen files and both ContextImpl service methods ignoring blank lines. Coverage is source-level within the supplied map. No compilation, APK launch, device or push test is performed by this script.
