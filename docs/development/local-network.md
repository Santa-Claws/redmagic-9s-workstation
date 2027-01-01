# Local network restrictions on the frozen Android 16 branch

The [DNS cleanup experiment](local-network-fix.md) retires old resolver exceptions in host tests. The stale UID case remains open and the device has no new LAN switch.

**Status — experimental source replay. Phone enforcement remains untested.** Leave the per-app LAN control unavailable on this branch. An ordinary Owner app cannot set the compatibility override. Denying Nearby devices alone gives no assurance of LAN isolation for Instagram. Keep full network blocking and VPN routing separate from this decision.

## Reproduce offline

From the project root, point `FROZEN` to the reviewed Android source root containing both `frameworks/base` and `packages/modules/Connectivity`. Use Python 3 and a JDK with Java source launch support (17+, tested on 27).

```sh
python3 -IB scripts/privacy/local-network/test.py "$FROZEN"
```

The replay verifies 13 source hashes and runs 55 checks. Review upstream changes before changing any pins. It extracts the real Java prefix constants, containment methods, list comparison, link and DNS updates, permission gate and UID update method into a temporary class. Synthetic links, permission responses, compatibility state, IP masking, UID maps and a longest-prefix lookup for the two generated key shapes replace Android services and kernel maps. No ADB, sockets to test peers, real grants, live interface configuration or kernel program execution. The native packet behavior and platform override validator below are source review only.

All Connectivity paths below start at `packages/modules/Connectivity`. Framework paths start at `frameworks/base`. This review applies to those exact sources. A different Mainline module or a subsequent platform permission model needs a new review.

## What enables the block

* `framework/src/android/net/connectivity/ConnectivityCompatChanges.java` declares `RESTRICT_LOCAL_NETWORK = 365139289L` with `@Disabled` and no `@Overridable`. There is no automatic target-SDK rollout in this declaration.
* Framework `core/res/AndroidManifest.xml` restricts both override permissions to signature or privileged callers. Under `services/core/java/com/android/server/compat`, `PlatformCompat.setOverrides` enforces the permission, updates a package-name override and kills the package. `OverrideValidatorImpl.getOverrideAllowedStateInternal` permits a debuggable build unless forced into release behavior. For this change on a production build, an installed non-debuggable target is rejected even for a caller with the ordinary override permission. A debuggable target can opt in via an authorized caller. Build status and app debuggability on the phone were not measured here.
* `PlatformCompat.isChangeEnabledByUidInternal` ANDs the results for every package sharing the UID. Missing packages use the change default. The override is package scoped across users while the packet map uses full UIDs. There is no independent per-package isolation within a shared UID.
* In `service/src/com/android/server/connectivity/PermissionMonitor.java`, `shouldEnforceLocalNetRestrictions` requires both 25Q2 support and that UID check. `setLocalNetworkPermissions` removes the block on a granted `NEARBY_WIFI_DEVICES` preflight and adds it on other results. For eligible app UIDs it always adds the SDK sandbox UID to the block map when enforcing. A Nearby grant can therefore reopen LAN access for the app. The only usage of `isLnpDeveloperOptInEnabled()` here guards latency reporting after the permission update. A false metrics flag does not settle enforcement.

## Lifecycle and stale state

`BpfNetMaps` clears both maps during supported initialization. The monitor rebuilds permissions when loading installed apps for users, on package addition and on runtime permission changes. There is no compatibility-change listener in this monitor. A package restart alone gives no proof that the UID changed state in the kernel.

The replay observed two conditions that require reconciliation before offering a toggle.

1. Disabling the synthetic compatibility gate after a denied preflight leaves both blocked UIDs in the mock map, even after calling the update method again. It returns immediately when the gate is off. Conversely, enabling without a refresh need not install a block. Package removal clears the UID and SDK entry on supported releases even when other packages share the UID. User removal iterates tracked network permissions and rechecks eligibility before deleting. Test replacement, shared UID changes, UID reuse and disappearing users explicitly. A future implementation must recompute on each transition and verify removal independently of the new eligibility result.
2. Changing the configured DNS server while retaining the same interface and local prefix left the previous three exact allow entries in the model, including after disconnect. `updateLocalNetworkAddresses` removes retained prefixes from its removal list before the old DNS cleanup runs. Test server turnover and interface-index reuse on an isolated test image. Reconcile exception keys independently of prefixes if confirmed.

## What a blocked UID would match

`service/src/com/android/server/ConnectivityService.java` updates the map from LinkProperties and stacked links as interfaces change. `staticlibs/framework/com/android/net/module/util/NetworkStackConstants.java` defines the ranges. The interface index is part of every key. A route in a routing table alone does not populate this map.

| Synthetic input | Matching behavior in the replay |
| --- | --- |
| IPv4 address on a link | A link prefix wholly contained in 10/8, 172.16/12, 192.168/16, 169.254/16 or 100.64/10 adds that entire containing range on that interface. A 192.168.20/24 link covers other 192.168 addresses but leaves 10/8 unmatched there unless independently populated. |
| Tailscale-style tunnel | A 100.100.1.1/32 link populates 100.64/10, potentially blocking other tailnet peers. An IPv6 ULA /128 adds just that address. Actual TUN addressing and the UID handling the inner and outer packets matter. |
| IPv6 | Each nonzero link prefix is used as supplied, including link-local, ULA and global unicast. A /64 matches peers on that prefix. A default /0 adds nothing. |
| Multicast and broadcast | Each added interface gets 224/4, ff00::/8 and 255.255.255.255/32. This includes mDNS multicast. A subnet broadcast can also match the unicast range. |
| Configured DNS inside a matched range | Exact exceptions allow UDP/53, TCP/53 and TCP/853. UDP/853 and TCP/443 have no such exception. An unmatched resolver address encounters no local prefix denial here. |
| Loopback | No IPv4 loopback constant exists. Neither 127.0.0.1 nor ::1 matched the synthetic Wi-Fi link. This mechanism cannot guarantee isolation from localhost services. |

`bpf/progs/netd.c` checks eligible packets after prior owner rules. It consults the blocked UID map, then looks up remote destination on egress or remote source on ingress. IPv4 is mapped into IPv6. A missing prefix allows traffic through this check. Exact DNS allows cannot undo an earlier drop. The code handles IP and IPv6, reads the direct IPv6 next header, and uses a fixed IPv6 transport offset. Extension headers, fragmentation, map capacity, byte order, system DNS attribution, interface lookup failures and actual packet delivery need device tests. `BpfNetMaps` can log and skip entries on errors.

`bpf/progs/netd.h` excludes system app IDs below 10000. Socket attribution can also differ from the initiating app, including overflow UID 65534 normalized to root in the accounting path. Arch processes and Android proxies may use separate UIDs. Do not infer their isolation from a terminal app setting. Verify ordinary app traffic, tunnel peers, the Linux session and phone-local services separately before advertising a LAN restriction or a VPN kill switch.
