# Local DNS exception cleanup on Android 16

**Host experiment only.** The [original replay](local-network.md) found stale DNS exceptions and stale UID blocks. This candidate addresses DNS turnover only. The per-app LAN control remains unavailable. It makes no change to a phone or source checkout.

## Reproduce

Use a JDK with Java source launch support (17+) and point FROZEN at the reviewed LineageOS 23.2 source root.

```sh
python3 -IB scripts/privacy/local-network-fix/test.py "$FROZEN"
```

The test reruns the original 55 checks against the pinned sources. It verifies the baseline harness, its 13 Android inputs and the additional NetworkAgentInfo source. [candidate.py](../../scripts/privacy/local-network-fix/candidate.py) builds an in-memory ConnectivityService variant from those exact inputs. The test checks its full source digest and executes the modified Java methods in the existing synthetic map harness. The temporary class is discarded. There is no installer or live network probe.

## Whole Java module build

[compile.py](../../scripts/privacy/local-network-fix/compile.py) also needs the matching trusted stock lineage_tiro out directory and a private, user-owned scratch directory outside both inputs. Keep the frozen tree and stock outputs read-only. This Linux x86-64 replay uses the tree's prebuilt JDK 21 with a 1536 MiB heap cap per sequential invocation. It creates and removes a private temporary directory.

```sh
python3 -IB scripts/privacy/local-network-fix/compile.py "$FROZEN" "$STOCK_OUT" "$SCRATCH"
```

The check reads a pinned javac variable block from soong/build.lineage_tiro.8.ninja as data. It checks hashes for the ordered 65 source files and 131 classpath entries, the Android module-lib system image, JDK tools and modules, stock jar, source response file and empty annotation source archive. It runs javac directly with annotation processing off. No Soong command runs. A changed build graph or dependency needs a fresh review.

* The stock service-connectivity-pre-jarjar android_common_apex31 compile reproduced all 206 class files byte for byte.
* Replacing only ConnectivityService.java with the same pinned candidate as the behavior replay produced the identical class inventory. All 15 changed files belonged to ConnectivityService or its nested classes. The javap public and protected signatures and descriptors matched.
* Disassembly confirmed two calls to the updated private link method and one to the cleanup helper. Its references resolve at compile time to NetworkAgentInfo.isCreated() and isDestroyed() returning boolean and three BpfNetMaps.removeLocalNetAccess(int, String, InetAddress, int, int) calls returning void. Both compiles printed the existing deprecation and unchecked-operation notes.

## Why DNS needs separate cleanup

In packages/modules/Connectivity/service/src/com/android/server/ConnectivityService.java, calls near 6553 and 10999 update local address policy on teardown and link updates. At 11019–11093 the stock comparison preserves deny prefixes used by the new link. At 11158–11218 DNS cleanup runs only for removed prefixes. Changing from one local resolver to another under the same prefix therefore leaves three exact exceptions for the retired resolver, even after disconnect. Conversely, a resolver moving under a different covering prefix can lose a still-needed exception when the old prefix is removed.

The [candidate helper](../../scripts/privacy/local-network-fix/DnsCleanup.java.in) treats an exception as an interface and resolver address pair. It follows the existing address selection for the main link, direct stacked links and parent DNS list on multicast or broadcast prefixes. The original code still adds exceptions before prefix blocks. After the original prefix removals, the candidate removes only old pairs absent from both the replacement link and other created, undestroyed network agents. The changed agent is skipped because its published link properties may still contain the previous values. Only UDP/53, TCP/53 and TCP/853 entries are removed. The baseline platform guard, public APIs, permission checks and packet rules stay intact.

The 121 candidate checks include the baseline with corrected DNS expectations. [Additional cases](../../scripts/privacy/local-network-fix/Cases.java.in) cover multiple resolvers, retained and withdrawn keys, stacked interfaces sharing an address, overlapping agents on the same named interface, inactive agents, IPv6 prefix changes, disconnect, reuse of the same interface name, unsupported releases and idempotence. The synthetic deletion log checks that unchanged keys were never withdrawn in selected transitions. The DNS tests use numeric literals, fake agents and in-memory maps.

## Remaining boundaries

* The original stale UID case still reproduces. In connectivity/PermissionMonitor.java at 348–365, an ineligible UID returns before map mutation. When enforcing, the app can receive a Nearby permission exemption while its SDK sandbox remains blocked. In frameworks/base/services/core/java/com/android/server/compat/PlatformCompat.java at 230–242, absent packages use the change default and shared packages must all opt in. A false result alone gives insufficient evidence to clear a previous restriction. The replay also models a callback for an ineligible sandbox UID while its parent is eligible. Whether that callback occurs on the phone is unknown.
* A UID fix needs authoritative package membership, parent and sandbox ownership, ordered refresh on eligibility changes, and reconciliation on package removal, replacement and user teardown. PermissionMonitor at 736–740 and 976–980 handles those removals differently. A premature delete could remove another package’s restriction. None of these lifecycle changes are implemented here.
* The helper uses link snapshots by interface name. BpfNetMaps at 914–974 resolves current indices and may skip failed operations. Missing old links, index reuse, incomplete snapshots, BPF failures and stale keys predating the observed transition remain unresolved. The guard preserves matching DNS exceptions for other agents. Shared prefix ownership, including the stock removal of a deny prefix also used by another agent, still needs separate testing.
* Behavior checks execute extracted methods only. The full Java compile does not cover Android lint, jarjar, dex, APEX integration, performance of scanning other agents, resolver attribution, actual packets, LAN isolation or VPN enforcement. Before deployment, run Android module tests and isolated device checks with resolver turnover and interface reuse. No handset deployment is recommended from this result.
