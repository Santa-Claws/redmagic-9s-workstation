# Storage scope revocation experiment

**Host prototype only.** The [baseline storage test](play-storage.md) still demonstrates the stale state. Source `"$here/revoke.sh"` after `storage-test.sh` in the merge compile to check the isolated adaptation. It uses the same pinned inputs in a separate temporary directory. The original merge, provider artifacts and ROM stay unchanged.

## Existing invalidation paths

* Lineage `packages/providers/MediaProvider/src/com/android/providers/media/MediaProvider.java` has two UID caches. The AppOps mode listener calls `invalidateLocalCallingIdentityCache`, which removes the FUSE identity. An active operation such as camera use can retain a different identity in `mCachedCallingIdentity`. Dropping the current thread's identity after a call does not evict the active entry. A scope-only edit may produce no AppOps event.
* In the reviewed framework, `GosPackageStatePmHooks.set` filters writes, applies the update across shared-UID packages and calls `PackageManagerService.scheduleWritePackageRestrictions`. That calls `invalidatePackageInfoCache`. The [package-state client](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/core/java/android/content/pm/GosPackageState.java) already queries a property-invalidated cache keyed by package and user. A second indefinite state cache in the donor identity defeats that refresh path.
* App-state delivery is separate. For a trusted editor choosing `setNotifyUidAfterApply(true)`, the reviewed system server sends filtered state through `ProcessList.onGosPackageStateChangedLOSP` and `IApplicationThread`. The app invokes `StorageScopesAppHooks.maybeEnable` at bind and after notification. The original method returns early once enabled. ProcessList skips distinct isolated and SDK sandbox UIDs. Killing a UID is a separate editor option and can interrupt unrelated packages sharing it. This test does neither on Android.

## Temporary changes

| Target | Adaptation |
| --- | --- |
| MediaProvider `LocalCallingIdentity.java` | Read through `GosPackageState.get` for each scope decision, decode the current scopes and remove identity-local storage snapshots. Suppress positive cached legacy storage grants while scoped. Existing negative permission decisions stay denied. |
| MediaProvider `StorageScopesHooks.java` | Build the read or write clause from that decision's scope array. Remove the two reusable SQL strings. |
| Framework `com/android/internal/app/StorageScopesAppHooks.java` | Atomically replace the app permission view on each delivered update. A nullable volatile flag snapshot distinguishes disabled from enabled with zero declarations. |

All three adapted sources compiled against the frozen build artifacts. The JVM fixture runs the adapted hook classes and uses the same accessors and permission predicate in a lean caller. It substitutes a package/user map for completed package-manager updates and preloads legacy permission bits. Two identities stay alive for the same synthetic caller. Checks passed for writable folder A, a replacement read-only folder B, empty enabled state, re-enable and disable, unrelated package and user isolation, and suppression of cached legacy access. A joined worker delivers the replacement app state. This verifies decisions after delivery only.

## Remaining requirements

1. Verify package cache invalidation across real processes and FUSE, binding to the correct user, shared-UID behavior and a trusted editor that delivers updates. Test out-of-order or missed callbacks, concurrent requests and process restarts. The app-side permission view must never be the enforcement boundary.
2. Integrate the provider hooks before claiming any filtering. Test fresh opens, metadata, app-owned items and independent broad permissions. Check both UID caches on permission and package changes. An earlier negative legacy permission can remain cached until identity recreation. Measure the cost of decoding and generating SQL on active media workloads.
3. Test independent selected-media grants, picker and document URIs, persisted grants, and forwarded access separately. Changing a storage scope does not remove those grants. Existing file descriptors, cursors, buffered data and copies can outlive an update. The prototype does not close handles, purge kernel state, alter Android permissions or refresh a Linux bridge.
4. Keep normal platform storage controls for the daily phone until isolated Android tests establish the actual behavior. Do not promise retroactive revocation.
