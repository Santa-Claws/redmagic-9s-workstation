# Reading the advertised routes in Tiro Route Check

Open [Route Check v3](../../modules/route-check/) and leave the buttons alone. The passive monitor reports the default network for **Route Check's own UID**. It sends no probes. A VPN can show no unicast default even when two complementary routes cover the address space. That ambiguity matters when reading the [previous observations](app-routing.md). The earlier tests did not record enough detail to determine which prefixes were present.

Read the blocked status first. A blocked callback can coexist with advertised routes. Then look at IPv4 and IPv6 separately on Android 13 or later.

| Report | Interpretation |
|---|---|
| unicast default /0 | A forwarding default is advertised. More specific entries may take precedence. |
| both /1 halves | Two forwarding prefixes have complementary first bits. Together they span the family. Exclusions and policy still matter. |
| one /1 | Only one half is advertised as a unicast /1. Duplicate copies count once. |
| specific routes | At least one unicast prefix longer than /1 exists. This includes connected local networks and host routes. |
| no unicast | The callback supplied no forwarding route for that family on this link. |
| throw | A matching throw entry ends the lookup in that table. Another table may be consulted. This does not establish a direct path. |
| unreachable | A selected unreachable entry rejects the destination. It can coexist with more specific forwarding entries. |
| unknown | Link properties are pending or a route cannot be classified. |

Throw and unreachable entries each distinguish /0 from more specific prefixes, including /1. The report inventories what Android supplied. It never resolves ties, computes unions of arbitrary prefixes, interprets stacked links, identifies the physical uplink or predicts the result for a destination. Even a non-VPN default does not establish direct access. This cannot verify a VPN kill switch, LAN isolation, Instagram's policy or Linux session routing.

## Evidence and checks

The frozen LineageOS 23.2 sources under `packages/modules/Connectivity/framework/src/android/net/` define the behavior.

* `RouteInfo.java` lines 89–109 and 426–428 define unicast, unreachable, throw and the exact unicast /0 test.
* `LinkProperties.java` lines 750–761 and 790–793 distinguish the link's advertised routes from the recursive stacked-link view. `connectivity/ConnectivityCompatChanges.java` lines 34–42 enable excluded routes by default for target SDK 33 and later. This app targets 36. On Android 10–12L the new detail reports unsupported after a callback and the screen keeps the original default-route check.

The activity dump retains the original `ROUTE_WATCH` line. The separate `ROUTE_PREFIXES` line contains categories only. On network change the callback resets the categories to unknown and ignores stale updates from other networks. Neither report includes addresses or interface names.

Run the [existing build](../../modules/route-check/build.sh) in a disposable copy of the module to preserve earlier signed APKs. It runs [28 synthetic prefix checks](../../modules/route-check/CoverageTest.java) against the API 36 constants, peer parsing tests and the existing loopback session checks. The offline build passed those tests, APK signature verification and the exact permission check for INTERNET and ACCESS_NETWORK_STATE. No policy or permission changes were made. VPN handover, device layout and actual forwarding remain untested for v3.

## RedMagic measurement on 2027-01-01

On the Android 16 daily build, the v3 APK passed an installed-file hash comparison and two separate foreground visits. Both produced the following complete categorical report.

```text
ROUTE_PREFIXES v4=[unicast specific routes] v6=[unicast specific routes]
ROUTE_WATCH VPN unblocked v4=no v6=no sample=VPN
```

The test UID saw a VPN with specific IPv4 and IPv6 routes. Neither family had a unicast /0 or a /1. The callback and the active-network sample agreed. Both reports read inactive after each return to Home. The test ran without pressing any probe button, changing routing or adding a grant. The trial was removed and package absence was checked. This result cannot be applied to Instagram, a Linux UID or any individual destination.
