# Per-app VPN requirements after UID reuse

**Host result — stale requirement reproduced. Device impact unverified.** An unrelated app assigned the old app's numeric UID could face a VPN restriction even when Settings shows the default policy. This is a potential connectivity failure. The replay cannot assess traffic bypass.

Run from the repository root with Python 3, JDK 17+ and the reviewed LineageOS 23.2 source root.

```sh
python3 scripts/privacy/routing-lifecycle/test.py "$ANDROID_BUILD_TOP"
```

The runner checks four full-file SHA-256 pins before compiling selected Java excerpts in a temporary directory. All 13 baseline checks passed, including assertions that **expect** the stale range. A changed source must be reviewed before updating pins. The proposed cleanup runs separately and preserves those baseline assertions.

## What the replay exercises

* `frameworks/base/core/java/android/net/NetworkPolicyManager.java` lines 80–113 supply the policy masks. The master block bit alone does not create a VPN requirement. Adding that bit to an existing requirement preserves it.
* `frameworks/base/services/core/java/com/android/server/net/NetworkPolicyManagerService.java` lines 3419–3450 and 3489–3494 store the policy and notify Connectivity on a VPN requirement transition. The full deletion method at 5661–5687 drops the policy directly. Its caller at 1514–1529 writes the policy file. The asynchronous firewall reset at 6678–6715 contains no corresponding VPN release.
* `packages/modules/Connectivity/service/src/com/android/server/ConnectivityService.java` lines 8448–8456, 8465–8467 and 8481 keep duplicate ranges and update PermissionMonitor. Adjacent `connectivity/PermissionMonitor.java` lines 280–310, 833–842, 940–941, 991 and 1156–1217 count references and request rule updates. Removal withdraws the rule request while the range remains. Reuse requests the rule again. Requiring and then releasing VPN once leaves the original reference.
* Controls cover a different UID, clearing before deletion, a broader independent range, and fresh service objects restoring only saved policy via lines 1231 and 3424–3436 of NetworkPolicyManagerService. The stale range disappears in that last model.

The harness supplies a single FIFO of synthetic Connectivity callbacks, an ordinary single-Owner app, synthetic UID allocation, in-memory policy storage and a recorder for rule requests. It omits Binder, disk I/O, unrelated firewall work, network agents, netd and kernel enforcement. It cannot establish actual UID allocation, callback timing, reboot behavior, live Tailscale routing or packet loss.

For a disposable [routing trial](routing-trial.md) fixture that started unrestricted, stop its traffic and restore its original policy before uninstall. Keep real apps' required VPN protections intact. Before changing the framework, verify the lifecycle on an isolated test image with a confirmed reused UID and an independent overlapping restriction. Any cleanup must release only the deleted app's own reference.

## Candidate replay — unsafe to ship

Only the host adapter in `Replay.java.in` changes. In `uidRemoved`, the candidate examines the old mask under the first UID lock. If that mask required a VPN, it requests removal of one exact singleton before invoking the unchanged deletion method. It never clears a broader range or releases unconditionally. The harness drains the queue outside the lock.

**16 ordered candidate checks passed.** The replay covers a restored requirement with master blocking, reuse, both callback orders for package and UID removal, clearing before deletion, duplicate deletion, and two other sources holding an identical singleton and an intersecting range simultaneously. The singleton still applies after the broader source releases. A queued removal can briefly leave an old rule on reuse. Draining it resolves the overlap. Queued add, remove and add preserve one new requirement.

**Two adversarial cases reproduced protection loss.** Their reachability on this ROM is unverified.

1. An old UID removal delivered after reassignment and a new policy write can erase the new policy and release its active VPN requirement. The numeric UID carries no package generation in this callback.
2. If the original add never reached Connectivity but the policy bit was stored, releasing by bit can consume another source's identical singleton. The setter stores before requesting and catches a runtime failure at lines 3440–3449. This test injects the resulting mismatch. It does not simulate a Binder exception.

The first UID lock serializes setters and deletion but cannot establish generation or successful registration. A delayed second read of the mask or a blind retry could target a later owner. The existing setter calls Connectivity while holding that lock. `packages/modules/Connectivity/framework/src/android/net/ConnectivityManager.java` lines 1590–1636 describe exact, asynchronous ranges. ConnectivityService lines 8437–8442 enqueue a message. A Binder call can still block and dispatch can race the caller. The harness models neither cross-service lock interactions nor actual handler timing. Avoid waiting for completion, calling PackageManager under these locks or acquiring the second policy lock out of order.

Before a real fix, establish removal and reassignment ordering, confirm successful add ownership independently of the persisted mask, and reconcile failures without decrementing any other source. Check startup snapshot ordering, delayed callbacks and duplicate kernel rules on an isolated image. ConnectivityService lines 8458–8467 continue updating local state after a netd error, so Java reference counts alone cannot verify enforcement. The minimal candidate lacks those guarantees.
