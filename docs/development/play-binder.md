# Sandboxed Play Binder review

Static review of the [pinned companion](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/tree/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/src/app/grapheneos/gmscompat) and the review5 framework under `core/java/com/android/internal/gmscompat`. The table lists production integration requirements. The limited host and test-app results follow it. These are port requirements and review observations, with no claim of a demonstrated vulnerability.

## Caller identity

The [staged provider change](../../scripts/play-merge/rpc.py) removes the donor's WRITE_GSERVICES shortcut for acquiring IGms2Gca. It requires a resolved calling package, matching Binder UID and eligibility via GmsCompat.isEnabledFor(app, false). Eligibility covers several Google packages. It alone cannot establish a Core or Store role. The ordinary IClientOfGmsCore2Gca interface serves apps outside that set.

The [host checks](../../scripts/play-merge/README.md) exercise acquisition with stand-ins. GmsCompatApp.java caches the resulting handles. Validate the calling UID and current package role inside sensitive transactions before changing state, clearing identity or posting asynchronous work. Use the platform's verified package identity. Process names and claimed package strings alone cannot authorize a role. Keep Google packages unprivileged, SELinux enforcing and root unavailable to all test apps.

## Integration gates

Use synthetic data and separate app UIDs on an isolated test build. Exercise the actual generated AIDL interfaces through Binder. Check observable state after draining queued work for one-way calls.

| Area and evidence | Required tests |
| --- | --- |
| RpcProvider.kt and GmsCompatApp.java | Core and Store must connect at startup and reconnect after companion restart. Exercise locked boot and first unlock without a crash loop. An ordinary app must retain the client endpoint. Reject mismatched identities, permission-only callers and disabled packages on the restricted endpoint. Repeat role checks with a retained handle after eligibility changes and with a different UID holding a forwarded handle. |
| BinderGms2Gca.kt connect and connectGmsCore | The former records UID and PID alongside supplied names. The latter stores a non-null proxy before connect. Check package ownership before registration. Only verified Core may call connectGmsCore. Verify that its persistent process publishes the proxy and other Core processes can connect with null. Reject other roles without modifying registrations or the live proxy. |
| BinderClientOfGmsCore2Gca.kt and fileservice/FileProxyService.java | The client getter assumes a non-null proxy. Test absent proxy, Core death, restart and late death of the previous instance. Require controlled unavailability and successful recovery. Test read-only access to a shareable fixture under a supported Core root. Deny private files, non-searchable parents and out-of-root paths. |
| PlayStoreHooks.java and BinderGms2Gca.kt pending actions | Only Store should submit and retrieve pending install confirmations. Verify cancel and confirm with a disposable package. A different eligible package must neither replace nor consume a pending action. Confirm no install proceeds without user consent. |
| Foreground binding and background activity notifications | Check legitimate target and duration against the framework call sites. Reject unsupported targets, excessive durations, mismatched caller labels and unauthorized PendingIntent creators. Verify no stray binding or notification and preserve legitimate delegated actions. |
| PrivSettings.kt and observer methods | These emulate settings in companion preferences. Test allowed single and batch updates, denied namespaces, observer isolation and cleanup on death. Confirm denied writes leave values and callback counts unchanged and real Android settings stay intact. |
| BinderDefs.kt and client notifications | Preserve verifyCallerPkg for recognized definitions and the UID check for Play Integrity notifications. Verify own-package requests, rejection of mismatches, null for unknown interfaces and the existing TTS-only missing-app restriction. Check caller attribution on missing-notification-permission prompts too. |

Keep the port experimental until both permitted flows and denial cases pass. Record only build revisions, fixture roles, expected outcomes and results.

## Host prototype

The [staging script](../../scripts/play-merge/rpc.py) checks the hash of BinderGms2Gca.kt and inserts the [role guard](../../scripts/play-merge/Role.kt.in) before registration, Core proxy publication and both Store pending-action operations. The guard requires a matching Binder UID, package name, a single visible package for that UID and current compatibility eligibility. Registration reserves the Store main and Core persistent labels for their respective packages. This does not authenticate the particular process within a UID. Package visibility may hide shared UID members. Test this explicitly with the companion's actual permissions.

Host Kotlin tests exercised five provider cases, nine transaction identity cases and five process label cases. The guard compiled against framework classes. The test runner uses synthetic identities. The modified companion now passes Kotlin, Java, resource and DEX compilation. The [transaction review](play-rpc-review.md) covers 22 restricted methods and five client methods. An additional 13 accepted or bounded cases and 34 rejections passed in the host runner. Emulated settings and prompt checks have separate runners.

## Android result

The [test-only apps](../../scripts/play-merge/fixture/README.md) passed on the RedMagic running LineageOS 23.2 with API 36. Real IPC, current UID checks, a forwarded handle and changes to synthetic eligibility were exercised. The source of eligibility, interfaces and operations are fixtures. Startup, attribution, visibility of shared UIDs, async callbacks and the complete production transaction matrix still need device coverage.
