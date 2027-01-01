# Per-app network policy after uninstall

**Experimental, offline only.** The [earlier callback replay](app-routing-lifecycle.md) injected an immediate reassignment. Android's ordinary allocator on this LineageOS 23.2 tree skips a newly freed ID in the same live map. A fresh map can reuse it. Correct cleanup of the separate network-policy file matters across that boundary.

For Instagram, retain the existing Android controls. Treat a full reinstall as a new access review before launch. The old UID rule does not follow an app to a new UID in this path. Check the installed package, current Owner UID and its settings again, including VPN app exclusions. Never automatically clear restrictions on a different app now holding a remembered number. These tests do not establish a working kill switch or LAN isolation.

## Reproduce on a workstation

Use the frozen source tree, the existing private [Android 16 host input cache](../../scripts/android-lab/) and an empty private directory with mode 0700 outside the source tree.

```sh
python3 -IB scripts/privacy/network-reuse/test.py "$FROZEN" "$HOST_INPUT" "$SCRATCH"
```

The [runner](../../scripts/privacy/network-reuse/test.py) checks ten frozen source digests. It uses the existing [routing fixture](../../scripts/privacy/routing-lifecycle/Replay.java.in) with its proposed release disabled. The [eleven Android 16 host tests](../../scripts/privacy/network-reuse/NetworkReuseTest.java.in) passed. Several passes deliberately reproduce an adverse outcome.

| Simulated sequence | Observed result |
|---|---|
| Ordinary Owner deletion with UID 11001 and neighbor 11002 | The next new allocation was 11003. An older, lower hole could also be skipped. No policy or VPN rule request followed the allocation. |
| Keep data, or remove for one user while another retains data | The package-setting deletion predicate returned false. Explicit registration of an existing ID bypassed the new-allocation floor in a separate control. |
| Delete, successfully save, recreate services and fill the gap | The new owner of 11001 had no inherited mask or VPN request. The old in-memory singleton disappeared with the old service. |
| Delete, miss UID cleanup entirely, or inject an I/O failure just before policy commit | A prior successful save survived. Startup restored the old singleton from the stored UID. Adding the unrelated new owner triggered a VPN rule request and its packed policy excluded Wi-Fi and cellular. |
| Retry with a successful full policy write after the failure | Startup no longer restored the deleted rule. This is a control. The test explicitly supplies the retry. |
| Persist a stale reject-VPN or reject-all mask instead | Reject-VPN removed VPN from the packed transports. Neither mask created the singleton. Reject-all enforcement uses additional paths outside this test. |
| LAN removal, then map initialization | Removal deleted the app and sandbox entries while leaving a neighbor. Initialization cleared the remaining entries. Rebuilding effective denies is a separate operation. |

## Evidence and boundaries

Line references use the pinned Android sources.

* Under `frameworks/base/services/core/java/com/android/server/pm`, `Settings.java` at 1371–1389, 1495–1511 and 1534–1536 distinguishes fresh allocations from explicit registrations and retained shared owners. `RemovePackageHelper.java` at 391–414 and 494–512 checks whether to remove the setting. The test executes the latter predicate and the full `AppIdSettingMap.java` with synthetic identities. Its removal path at 98–117 only raises the allocation floor. At 137–152 new allocations scan from that floor or append. The fresh fixture reconstructs surviving registrations, leaving a single available gap. It does not load packages.xml or guarantee the next install gets that gap.
* `DeletePackageHelper.java` at 480–528 can report removal for one user while the global setting survives. `BroadcastHelper.java` at 1108–1159 distinguishes replacement and archive flags and checks the app-ID removal flag. A broadcast alone cannot prove a number just became available. These callers were inspected, not executed.
* In the sibling `net/NetworkPolicyManagerService.java`, startup reads the policy at 1131 and 2904–2916, restores VPN requirements at 1231 and derives transport bits at 1266–1290. The add path at 1477–1497 does not clear stale policy for an ordinary INTERNET-capable app. The deletion receiver at 1514–1529 separately deletes and writes. At 3048–3061, 3198–3244 and 7070–7077 normal local storage uses numeric UIDs. Backup uses a separate path. The tests use Android AtomicFile through Robolectric, the UID XML fragments and a minimal root element. They select Android's text XML serializer because this host returned null binary XML tag names. They check the stored policy directly before replaying startup. Binary XML, complete service initialization, system crash timing and real disk failure remain untested.
* Under `packages/modules/Connectivity/service/src/com/android/server`, `connectivity/PermissionMonitor.java` at 976–980 removes local entries and `BpfNetMaps.java` at 368 clears the map during initialization on the supported branch. The fixture uses a set and one eligible sandbox. It never runs the kernel. See [LAN ownership](local-uid.md) and [DNS handling](local-network-fix.md) for the distinct shared-owner, permission and resolver risks.

The failure cases assume package deletion persists independently, no later policy write repairs it, and a normal app gets the gap after startup. They show what these methods do under those conditions. They do not measure how often those conditions arise or show a traffic leak. A stale deny can restrict an unrelated app. A new installation lacking the old restriction is a different risk.

Do not ship a blind singleton release or prune unknown UIDs on boot. Neither approach identifies the service that owns the range, and a temporarily absent package may return. Before considering framework changes, test the two persistence boundaries on a disposable image with synthetic apps, observe actual package and policy commits, and compare the live UID, VPN rules and traffic on both sides of a restart. Include shared or retained owners, a second VPN requirement and a successful rewrite control. No phone settings, app installations or source-tree changes are required for this replay.
