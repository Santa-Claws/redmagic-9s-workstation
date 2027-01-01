# Local network UID ownership on Android 16

**Experimental host replay. Keep the LAN switch unavailable.** This continues the [original map replay](local-network.md) alongside the [DNS experiment](local-network-fix.md). No compatibility override, new permission, Android installation, network probe or persistent map write is included. The candidate does not enable restrictions for Instagram.

## Reproduce

Use trusted frozen LineageOS 23.2 inputs, JDK 17+ for the short replay, and a private scratch directory outside the inputs. The combined compiler test uses the matching stock lineage_tiro outputs and prebuilt JDK 21 described in the DNS experiment.

```sh
python3 -IB scripts/privacy/local-uid/test.py "$FROZEN" "$SCRATCH"
python3 -IB scripts/privacy/local-uid/compile.py "$FROZEN" "$STOCK_OUT" "$SCRATCH"
```

The [replay](../../scripts/privacy/local-uid/test.py) checks 15 source pins and the entire candidate source digest. It runs the original and candidate local permission methods, the local-map branches of package and user removal, the app/sandbox eligibility predicate, and the framework UID compat aggregation. Synthetic package lists, user membership, preflight results, compat inputs, map operations and callback order stand in for Android and the kernel. It does not run entire broadcast handlers, permission services or concurrent callbacks.

The stock replay passed 38 checks and the candidate passed 126. These include expected failures of enforcement. The [compile check](../../scripts/privacy/local-uid/compile.py) also built the two changes together against the real 65-source pre-jarjar module. All 206 stock class names remained present. Only 21 class files from PermissionMonitor and ConnectivityService changed. Public and protected descriptors matched the stock jar. Javac printed deprecation and unchecked-operation notes. Android lint, desugaring, APEX integration, platform unit tests and packet tests remain outstanding.

## Lifecycle evidence

Source references below are for the frozen tree under packages/modules/Connectivity/service/src/com/android/server and frameworks/base.

* connectivity/PermissionMonitor.java at 178–215 and 505–532 and connectivity/BroadcastReceiveHelper.java at 131–147 and 210–245 deliver package removal without forwarding EXTRA_REPLACING. ConnectivityService.java at 8623–8647 delegates add and remove to the monitor. PACKAGE_REPLACED only triggers its separate package-change handling. In services/core/java/com/android/server/pm/BroadcastHelper.java at 1108–1159, replacement or archive can set EXTRA_REPLACING. UID_REMOVED depends on mIsAppIdRemoved and may also carry replacement information. None of these broadcasts guarantees the UID is currently vacant.
* PermissionMonitor at 972–980 removes both local blocks before querying remaining packages for a different network permission. The replay observes a lost deny for a retained package, an already reused UID and surviving shared packages. A later add may repair the replacement case, but it cannot prevent the intervening deletion. Removing one shared owner need not generate a new package add.
* In services/core/java/com/android/server/pm/ComputerEngine.java at 2055–2101, getPackagesForUid accounts for installation in the given user and visibility. SDK sandbox queries are redirected to the base SDK sandbox UID. getNameForUid at 4408–4437 can still report an appId when the package survives in another user. Neither is an ownership token. In services/core/java/com/android/server/compat/PlatformCompat.java at 230–242, a missing list gives the default and a shared UID requires every package to opt in. The default here is off. A false UID result alone cannot justify deletion.
* PermissionMonitor at 348–365 and 1471–1485 enforces the Nearby exemption for an eligible app and retains its SDK block. An inactive permission callback returns before clearing stale entries. A compatibility change alone is not a permission callback. In core/java/android/permission/PermissionManager.java at 1174 and 2137–2148, permission changes are delivered on the main looper. Package events use the monitor handler.
* The two user filters observe addition and removal. Stop and start alone are not refresh events. Existing users are enumerated at initialization. In services/core/java/com/android/server/pm/UserManagerService.java at 7363–7413, user removal normally broadcasts before final cleanup. PermissionMonitor at 404–425 and 725–746 iterates mUidToNetworkPerm during removal. An app can have a local block without a corresponding entry in that index, or have lost eligibility before removal. Both produce residual entries in the replay. BpfNetMaps.java at 364–369 clears the map on initialization.

## Narrow candidate

The [transformation](../../scripts/privacy/local-uid/candidate.py) serializes the local permission callback with the existing synchronized package and user handlers. The active preflight logic stays intact. The [owner check](../../scripts/privacy/local-uid/Owner.java.in) only attempts inactive cleanup for an ordinary application in a tracked user with a blocked app or SDK key. It requires one matching owner, matching package name and full UID, no declared shared user, a disabled package change, unchanged ownership on a second read and inactive SDK and app UID checks. It removes only observed blocks. An inactive SDK callback cannot retire its parent's restriction.

In the removal path an occupied, enforcing UID gets a fresh preflight using the same null attribution name as the permission listener. An occupied inactive UID retains its prior state until the next validated install, user enumeration or permission event. This avoids treating an old removal as authority over the next owner. An empty membership result on PACKAGE_REMOVED alone always leaves the pair in place.

### Extra retirement signal

Android protects UID_REMOVED in core/res/AndroidManifest.xml at 63. See core/java/android/content/Intent.java at 3224–3234, pm/DeletePackageHelper.java at 517–524, pm/RemovePackageHelper.java at 410–415 and pm/BroadcastHelper.java at 182–185 and 1103–1158. The per-user deletion path checks data removal. The package-setting deletion path checks appId retirement. Updates and archives may also produce this event. The UID in the delivered extras can be rewritten for each user.

The experimental monitor registers a separate filter on the all-user context with the existing NETWORK_STACK sender requirement. It uses the existing receiver before its legacy-only guard so either package-listener configuration can receive this action. No package data scheme is required. Only full application UIDs previously processed by the active preflight path are tracked, including their SDK counterparts by derivation. An invalid or untracked UID, replacement, archive or untracked user cannot schedule removal.

Each qualifying event posts a one-second delayed recheck on the monitor looper. The delay is an experimental debounce. A fresh token supersedes any earlier one. A local permission refresh or a removal observation with visible owners cancels it. Membership, appId name and both eligibility checks run outside the monitor lock. A service exception, a known name even in another user, a visible owner or active eligibility keeps the pair. Deletion requires the same token and a still-tracked user when the lock is reacquired. A stale or canceled task has no map effect.

### User retirement

The indexed active user-removal branch retains stock behavior and forgets its tracked pairs immediately. A separate one-shot delayed check handles tracked pairs missed by this index or left behind after opt-out. The user must have disappeared from the monitor and its serial lookup must return -1. The lookup runs outside the lock using the context because the helper-backed monitor has no cached UserManager. Only tracked pairs for that full user ID can be retired. User stop alone never triggers this path.

See core/java/android/os/UserManager.java at 4466 and 6755–6762, and pm/UserManagerService.java at 3429–3437 and 7812–7817. System user zero always has a serial. A dying user can still have a serial. The lookup is cached and a partial new user can be invisible, so a missing result cannot independently establish deletion.

The [additional cases](../../scripts/privacy/local-uid/Deferred.java.in) use synthetic callbacks and manually drain the queue. They cover replacement, archive, failed posting, a newer event superseding an older one, observed reuse, an unlocked query interrupted by a callback, an unavailable service, surviving users, serial retention, user re-addition and duplicate removal. The receiver dispatch and timing remain untested on Android.

## Remaining release blockers

* A negative control models a real UID deletion followed by reuse that is invisible to every lookup and has no observed add callback. The candidate deletes the pair. This is a modeled ambiguity, not evidence that it occurs for the real system caller. Package queries, compat caches and kernel writes cannot form an atomic transaction here. A same-name reinstall between checks can also escape detection.
* Missed broadcasts, canceled tasks, a serial still present at recheck or appIds known in another user can retain entries. There is no automatic retry or polling. Tracking covers application pairs seen during this monitor lifetime only. An orphan may survive until verified reuse or initialization. The existing immediate indexed teardown still assumes an ordered user-removal event. A production solution needs authoritative lifecycle sequencing and reconciliation after compat changes.
* The extra synchronized path can contend with other monitor work on the system main thread. Review lock order and measure callback latency before considering deployment. BpfNetMaps at 1019–1058 logs operation failures and can report a read failure as an absent key. This experiment cannot prove successful kernel updates.
* Next validate these cases in the platform PermissionMonitor tests with real callback scheduling, replacement and shared-UID package fixtures, user deletion and re-creation, and explicit BPF failures. A successful host replay provides no evidence of phone LAN isolation or VPN enforcement.
