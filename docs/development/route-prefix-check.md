# What the advertised VPN prefixes cover

[Route Check v3](route-coverage.md) and the earlier Settings network row inventory route shapes. Four disjoint /2 unicast prefixes can cover every address while a unicast /0 with a more specific throw can leave a hole. The earlier RedMagic measurement recorded only categories, so we cannot reconstruct either family's coverage from it.

The [offline checker](../../scripts/privacy/route-prefix-check/) computes the union of **longest-match unicast regions** separately over all 32-bit and 128-bit values, including reserved addresses. [Route Check v4](../../modules/route-check/) uses the [SDK adapter](../../scripts/privacy/route-prefix-check/Advertised.java) for its own default network. The [unsigned Settings candidate](../../scripts/privacy/default-network/) applies the same evaluator to the app UID shown in Settings. Only Route Check v4 has been tested live.

| `result.conservative()` | Meaning for one family |
| --- | --- |
| ALL | Every address has an unambiguous unicast winner by type. |
| PARTIAL | Some addresses have unicast winners. Others lack a match or have throw or unreachable winners. |
| NONE | No address has a unicast winner, including when the family is absent. |
| AMBIGUOUS | A surviving tie mixes unicast and exclusion. |
| UNKNOWN | Missing link, unsupported caller, invalid input or exceeded limits. |

A binary prefix tree follows only branches present in the input. Missing branches inherit the nearest ancestor's choice. More specific routes can restore coverage inside an exclusion. Completely shadowed entries contribute nothing. The result retains only aggregate categories, including separate flags for unmatched regions, throw and unreachable winners and ties. For a throw and unreachable tie, both exclude unicast but the first determines the reported winner. The checker returns unknown above 8,192 input routes or 65,536 tree nodes. These are local resource limits.

## Android 16 source audit

Source locations are relative to the frozen LineageOS 23.2 `packages/modules/Connectivity` tree.

* `framework/src/android/net/LinkProperties.java` lines 704–725 and `RouteInfo.java` lines 568–609 replace an existing route with the same destination, gateway and interface when its properties change. Feed the final list to the checker. Equal destinations with distinct gateways can still coexist. Repeated same-type prefixes have no effect.
* `staticlibs/framework/com/android/net/module/util/NetUtils.java` lines 55–78 select the first longest matching route of the same family and return it only for unicast. `firstWins()` models that helper. Use `conservative()` for presentation because input order cannot establish how traffic flows.
* `LinkProperties.java` lines 750–761 and 790–793 distinguish one link from its stacked links. `framework/src/android/net/connectivity/ConnectivityCompatChanges.java` lines 34–42 enable excluded routes by default for target SDK 33 and later. The adapter requires OS and target 33+ and assumes the normal compatibility configuration. A filtered list can conceal exclusions.

To repeat the calculation, pass the observing app's own context and current VPN link to `Advertised.read(context, link, 32)` and again for 128. Pair capabilities and link properties from the same network, clear on loss or replacement and discard stale results. Keep the exact /0 indicator separate. Avoid retaining raw routes. A Settings observation cannot establish Instagram's view.

A throw may send lookup to another table. An unreachable winner and an unmatched address also have different meanings. No category establishes a working gateway, actual packet path, Tailscale exit-node selection, UID policy, LAN isolation or leak protection.

## Reproduce offline

From the repository root with a JDK supporting release 11, run the following. Omit `ANDROID_JAR` for pure Java checks alone.

```sh
ANDROID_JAR=/path/to/sdk/36/public/android.jar bash scripts/privacy/route-prefix-check/test.sh
```

JDK 21 passed 2,038 checks and the public API 36 adapter compilation. The tests include host-length exclusions and re-inclusions, shadowing, duplicate prefixes and conflicting ties. For 2,000 seeded tables limited to /0 through /8, a separate linear scan checks all 256 first-byte regions per table. No network, Android runtime, signing or device is involved.

## RedMagic 9S Pro, Route Check v4

The disposable app launched twice in Owner on LineageOS 23.2. Both foreground visits reported a VPN, unblocked, with no /0 in either family. The two independent active-network samples also identified a VPN. Both times the callback showed specific unicast routes and **PARTIAL** for IPv4 and IPv6. Each return to Home left all three reports inactive. The on-device APK matched the host digest. The app and transfer directory were removed after the second visit.

This confirms that the default link advertised to this UID left gaps in both families during this test. The observations do not say whether packets outside those routes would go directly, fail, or use a different route. The test sent no app probes and changed no VPN, DNS, app policy or root settings. No prefixes, network IDs or endpoint addresses were recorded.
